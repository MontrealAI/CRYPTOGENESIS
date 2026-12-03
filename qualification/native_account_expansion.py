"""Certify funded accounts across governed writer migration and two expansions."""

from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing, contextmanager
from copy import deepcopy
from gzip import open as gzip_open
from hashlib import sha256
from pathlib import Path
from subprocess import check_output
from tempfile import TemporaryDirectory
from time import monotonic, time

from cryptogenesis import evolution_archive, evolution_constitution, evolution_registry, evolution_transitions
from cryptogenesis import history, history_renewal, ledger, native_accounts, native_enrollment, sdk, state_pages, wallet
from cryptogenesis.codec import MAX_BYTES, canonical, digest, loads
from qualification import direct_round
from qualification.checkpoint_sync import Follower, page_name, publish, state_head
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import batch_campaign as jobs, native


RECORDS_PER_SHARD = 256
REVIEWED = ("cryptogenesis/native_accounts.py", "cryptogenesis/native_enrollment.py",
            "cryptogenesis/state_pages.py", "cryptogenesis/state_proof.py", "cryptogenesis/ledger.py",
            "cryptogenesis/evolution_registry.py", "cryptogenesis/evolution_archive.py", "cryptogenesis/history.py",
            "qualification/direct_round.py", "qualification/unified_network.py", "qualification/unified_rules.py",
            "qualification/checkpoint_sync.py", "qualification/live_admission.py",
            "qualification/native_account_expansion.py", "sovereign_compute/batch_campaign.py")


def _source(files=REVIEWED):
    root = Path(__file__).resolve().parents[1]
    revision = check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    checked = {}
    for name in files:
        raw = (root / name).read_bytes()
        if raw != check_output(["git", "-C", str(root), "show", f"{revision}:{name}"]):
            raise ValueError(f"certification requires the exact committed source of {name}")
        checked[name] = sha256(raw).hexdigest()
    return revision, checked


def certify(output, *, initial, next_capacity, workers=8, new_keys=None, live=False, backend=None, capture=None,
            prospective_frontier=False, state_waves=None):
    backend, seats, keys, genesis = jobs.material(backend)
    governors = sorted(genesis["governors"])
    opening = len(genesis["accounts"])
    if not opening < initial < next_capacity:
        raise ValueError("select growing account reservations above the opening roster")
    end = next_capacity + native_enrollment.MAX_ENROLLMENTS
    if state_waves is not None:
        if live or capture is not None or new_keys is not None or (initial, next_capacity) != state_waves.targets[:2]:
            raise ValueError("state waves require the canonical fresh local enrollment ceremony")
        end = state_waves.targets[-1]
    seats_per_block = native_enrollment.MAX_ENROLLMENTS
    boundaries = (opening, initial, next_capacity, end)
    registration_blocks = sum((right - left + seats_per_block - 1) // seats_per_block
                              for left, right in zip(boundaries[:-1], boundaries[1:], strict=True))
    if prospective_frontier and capture is None:
        raise ValueError("prospective awards require the populated continuity campaign")
    reviewed = REVIEWED
    if state_waves is not None:
        reviewed += state_waves.reviewed
    if capture is not None:
        from qualification import populated_continuity

        if live:
            raise ValueError("the populated recovery campaign uses a local disposable validator quorum")
        reviewed += populated_continuity.REVIEWED
        if prospective_frontier:
            from qualification import populated_frontier_capture
            reviewed += populated_frontier_capture.REVIEWED
    revision, source = _source(reviewed)
    dependencies = digest("native-account-campaign-dependencies-v1", {"stdlib": True, "crypto": "OpenSSL"})
    review_evidence = digest("native-account-reviewed-inputs-v1", source)
    installed = dict(evolution_registry.BASE)
    if capture is not None:
        installed.update(populated_continuity.STORAGE_SLOT)
    reviewers = {name: wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS) for name in installed}
    genesis[evolution_registry.FIELD] = {
        "constitution": evolution_constitution.pin(), "history": evolution_archive.PROFILE,
        "active": {name: evolution_registry.descriptor(impl, revision, dependencies, review_evidence, review_evidence)
                   for name, impl in installed.items()},
        "reviewers": {name: ledger.make_policy(pair.values()) for name, pair in reviewers.items()},
    }
    genesis["native_compute"] = {"profile": native.PROFILE, "base_fee": 3, "fuel_price": 1}
    if capture is not None:
        populated_continuity.enroll(genesis)
        if prospective_frontier:
            populated_frontier_capture.enroll(genesis)
    genesis["accounts"]["sponsor-0"]["balance"] += (end - opening + 1) * 8
    output.mkdir(mode=0o700)
    (output / "seals").mkdir()
    wallet.write_json(output / "genesis.json", genesis)
    chain = StandardNativeLedger(genesis, backend)
    first = SealingFixture(chain, seats, keys)
    seals, pending, transitions, refusals = [], [], [], []
    peers = None
    started = monotonic()

    def flush():
        if pending:
            target = output / "seals" / f"{len(seals):05d}.jsonl.gz"
            with gzip_open(target, "wb", compresslevel=1) as stream:
                for line in pending:
                    stream.write(line + b"\n")
            seals.append(target.name)
            pending.clear()

    def submit(envelope):
        nonlocal chain
        if peers is not None:
            from qualification.live_admission import submit as admit

            receipt = admit(peers.root / seats[-1], envelope, standard=True, governed=True)
            if not receipt["accepted"]:
                raise ValueError(f"peer refused native enrollment campaign: {receipt}")
            seal = peers.collect(chain.height + 1, seats)
            chain = peers.ledger
        elif evolution_transitions.uses(chain._state, "consensus", evolution_transitions.CONSENSUS_V2):
            body = chain.prepare_block([envelope])
            turn = evolution_transitions.proposer(chain._state, chain.height + 1)
            roster = (turn, *(seat for seat in seats if seat != turn))[:chain.quorum]
            message = chain.finality_message(body)
            votes = {seat: signature for seat, signature in zip(roster, pool.map(
                lambda seat: wallet.sign_message(backend, keys[seat], message), roster), strict=True)}
            seal = {"format": direct_round.FORMAT, "native_block": {"body": body, "certificate": votes}}
            chain = verify_certified(chain, seal)
        else:
            first.include(envelope)
            chain, seal = first.ledger, first.seals.pop()
        record(chain, seal)

    def record(current, seal):
        encoded = canonical(seal)
        pending.append(encoded)
        if state_waves is not None:
            state_waves.observe(current, len(encoded))
        if len(pending) == RECORDS_PER_SHARD:
            flush()
            print(f"certified height {current.height} with {len(current._state['accounts'])} accounts", flush=True)

    def motion(component, successor):
        cfg = chain._state[evolution_registry.FIELD]
        previous = evolution_registry.predecessor(cfg["active"], component)
        body = chain.transaction(evolution_registry.KIND, "governance", {
            "component": component, "previous": digest("evolution-capability-v1", previous),
            "successor": successor, "constitution": genesis[evolution_registry.FIELD]["constitution"],
            "parent": chain.tip, "state_root": chain.state_commitment(), "height": chain.height + 1,
        }, valid_for=1)
        approvals = {seat: wallet.sign_message(backend, keys[seat], ledger.tx_message(body))
                     for seat in governors[:chain.quorum]}
        role = evolution_registry.authority(component)
        review = wallet.sign_message(backend, reviewers[role], ledger.proof_message(body))
        return ledger.envelope(body, approvals=approvals, proof=review)

    def reserve(number):
        terms = {"accounts": number}
        return evolution_registry.descriptor(native_accounts.IMPLEMENTATION, revision, dependencies,
            native_accounts.specification(terms), review_evidence, reservation=terms)

    def reject(label, packet):
        head = state_head(chain)
        try:
            chain.prepare_block([packet])
        except ledger.LedgerError as error:
            refusals.append({"case": label, "reason": str(error)})
            if state_waves is not None:
                state_waves.refused(chain, label, packet, str(error))
        else:
            raise AssertionError("unexpected acceptance of " + label)
        if state_head(chain) != head:
            raise AssertionError("failed proposal changed a certified head")

    def grow(number, *, guards=False):
        prior = sdk.native_supply(chain)
        state = chain.state
        packet = motion(native_accounts.COMPONENT, reserve(number))
        if guards:
            body = packet["body"]
            invalid = wallet.sign_message(backend, reviewers["consensus"], ledger.proof_message(body))
            reject("wrong storage-review key", {**packet, "proof": invalid})
            reject("minority governors", {**packet, "approvals": dict(list(packet["approvals"].items())[:-1])})
        submit(packet)
        after = chain.state
        fields = {"accounts", "compute"}
        if (any(state.get(field) != after.get(field) for field in fields)
                or sdk.native_supply(chain) != prior or chain.account_capacity != number):
            raise AssertionError("governed transition altered native ownership, escrow or supply")
        transitions.append({"height": chain.height, "reserved": number, "account_count": len(after["accounts"]),
                            "state_root": chain.state_commitment()})
        if guards:
            reject("stale migration", packet)
            reject("same reservation", motion(native_accounts.COMPONENT, reserve(number)))

    def job(phase):
        actor, data = jobs.commands(phase, 0, genesis)
        if phase == "job_commission":
            data["expires"] = registration_blocks + 32
        intent = chain.transaction("compute", actor, {"action": phase, "input": data}, valid_for=1)
        submit(ledger.envelope(intent, wallet.sign_message(backend, keys[actor], ledger.tx_message(intent))))

    def make_one(number):
        if new_keys is not None:
            return new_keys(number)
        return wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS)

    def make_batch(numbers, materials):
        batch = [{"account": f"member-{n:07d}", "amount": 5, "policy": ledger.make_policy(keys.values())}
                 for n, keys in zip(numbers, materials, strict=True)]
        body = chain.transaction("sponsor_accounts", "sponsor-0", {"accounts": batch}, valid_for=1)
        intent = native_enrollment.intent_id(body)
        def possess(index):
            name = batch[index]["account"]
            return name, wallet.sign_message(backend, materials[index], native_enrollment.possession_message(intent, name))
        author = pool.submit(wallet.sign_message, backend, keys["sponsor-0"], ledger.tx_message(body))
        proofs = dict(pool.map(possess, range(len(batch))))
        return ledger.envelope(body, author.result(), proof=proofs)

    grow_to = (initial, next_capacity, end)
    with ExitStack() as stack:
        pool = stack.enter_context(ThreadPoolExecutor(max_workers=workers))
        if live:
            from qualification.live_admission_campaign import LiveNetwork

            network_dir = stack.enter_context(TemporaryDirectory(prefix="native-enrollment-peers-"))
            peers = stack.enter_context(LiveNetwork(Path(network_dir) / "peers", chain,
                {seat: keys[seat] for seat in seats}, tls=True, governed=True))
            peers.start(seats)
        job("job_commission")
        submit(motion("consensus", evolution_registry.descriptor(evolution_transitions.CONSENSUS_V2,
            revision, dependencies, evolution_transitions.specification("consensus"), review_evidence)))
        next_id = 1
        for reserved in grow_to:
            grow(reserved, guards=reserved == initial)
            target = reserved - opening
            while next_id <= target:
                numbers = list(range(next_id, min(target + 1, next_id + native_enrollment.MAX_ENROLLMENTS)))
                materials = list(pool.map(make_one, numbers)) if new_keys is None else [make_one(n) for n in numbers]
                packet = make_batch(numbers, materials)
                if next_id == 1:
                    proof = deepcopy(packet["proof"])
                    proof.pop(next(iter(proof)))
                    reject("missing individual owner proof", {**packet, "proof": proof})
                submit(packet)
                next_id += len(numbers)
            if reserved < end or state_waves is not None:
                reject("above signed reservation", make_batch([next_id], [make_one(next_id)]))
        owner = f"member-{end - opening:07d}"
        body = chain.transaction("transfer", owner, {"to": "worker-0", "amount": 2}, valid_for=1)
        submit(ledger.envelope(body, wallet.sign_message(backend, materials[-1], ledger.tx_message(body))))
        if capture is not None:
            chain = populated_continuity.extend(chain, seats, keys, reviewers, revision, output, record, capture,
                                                prospective_frontier=prospective_frontier)
        else:
            for phase in jobs.PHASES[1:]:
                job(phase)
        live_restart = False
        if peers is not None:
            previous = peers.stop(seats[-1])
            peers.start((seats[-1],))
            recovered = peers.status(seats[-1], chain.height)
            live_restart = recovered["tip"] == chain.tip and recovered["pid"] != previous
            if not live_restart:
                raise ValueError("restarted peer did not recover the exact native account head")
    flush()
    head = state_head(chain)
    if prospective_frontier:
        with sharded_history(output, head, backend) as certified:
            populated_frontier_capture.seal_certificates(output, certified, revision)
    wallet.write_json(output / "head.json", head)
    wallet.write_json(output / "balance-proof.json", sdk.balance_proof(chain, owner))
    publish(chain, output / "snapshot")
    result = {"source": revision, "source_files": source, "opening_accounts": opening, "terminal_accounts": end,
              "shards": len(seals), "head": head, "governed_reservations": transitions, "refusals": refusals,
              "terminal_supply": sdk.native_supply(chain), "elapsed_ms": round((monotonic() - started) * 1000),
              "mutual_tls_peers": len(seats) if live else 0, "peer_restart": live_restart,
              "scope": "One host, disposable native validator, governor, reviewer and owner wallets"}
    wallet.write_json(output / "certification.json", result)
    return result


def sealed_blocks(directory, height):
    """Read exactly the framed, bounded certificate shards for a pinned height."""
    shards = (height + RECORDS_PER_SHARD - 1) // RECORDS_PER_SHARD
    for ordinal in range(shards):
        with gzip_open(directory / "seals" / f"{ordinal:05d}.jsonl.gz", "rb") as stream:
            count = min(RECORDS_PER_SHARD, height - ordinal * RECORDS_PER_SHARD)
            for _ in range(count):
                line = stream.readline(MAX_BYTES + 2)
                if not line.endswith(b"\n"):
                    raise ValueError("missing or oversized native certificate")
                yield loads(line[:-1])
            if stream.read(1):
                raise ValueError("extra data in native certificate shard")


@contextmanager
def sharded_history(directory, pinned, backend, *, observe=None, observe_from=1):
    """Authenticate compact native history while bounding rereads to requested proof locations."""
    from qualification.native_history import NativeHistory
    from qualification.populated_process_interruption import read_suffix

    genesis = wallet.read_json(directory / "genesis.json")
    shard_count = (pinned["height"] + RECORDS_PER_SHARD - 1) // RECORDS_PER_SHARD
    expected = {f"{ordinal:05d}.jsonl.gz" for ordinal in range(shard_count)}
    if {entry.name for entry in (directory / "seals").iterdir()} != expected:
        raise ValueError("shard inventory differs from the selected terminal checkpoint")
    blocks = sealed_blocks(directory, pinned["height"])
    # Certificates refer to the short productive suffix. Earlier references remain retrievable.
    recent = {}
    last_index, last_seal = 0, None

    def get_seal(index):
        nonlocal last_index, last_seal
        if index == last_index:
            return last_seal
        if index == last_index + 1:
            value = next(blocks)
            last_index, last_seal = index, value
            if index > pinned["height"] - 32:
                recent[index] = value
            return value
        if index in recent:
            return recent[index]
        return next(read_suffix(directory, index, index))

    with closing(blocks), closing(NativeHistory(genesis, pinned["chain_id"], get_seal,
                                                 backend=backend, retain_blocks=False)) as verified:
        if observe is None:
            verified.advance(pinned["height"], pinned["block_id"])
        else:
            first = ledger._integer(observe_from, 1, pinned["height"], "first observed height")
            if first > 1:
                first_seal = next(read_suffix(directory, first - 1, first - 1))
                verified.advance(first - 1, ledger.block_id(first_seal["native_block"]["body"]))
            for index in range(first, pinned["height"] + 1):
                seal = get_seal(index)
                chain, _ = verified.advance(index, ledger.block_id(seal["native_block"]["body"]))
                observe(chain, seal)
        if next(blocks, None) is not None or state_head(verified.ledger) != pinned:
            raise ValueError("compressed native history differs from the selected terminal checkpoint")
        yield verified


def verify(directory, pinned, *, backend=None, witness_output=None, observe=None, examine_history=None, observe_from=1):
    started = monotonic()
    genesis = wallet.read_json(directory / "genesis.json")
    backend = backend if backend is not None else StandardCrypto()
    chain = StandardNativeLedger(genesis, backend)
    if "financial_authority" in genesis or chain.chain_id != pinned["chain_id"]:
        raise ValueError("the valueless genesis differs from the trusted chain")
    witness_keys = ()
    if witness_output is not None:
        policy, signers = history_renewal._fixture_policy(chain.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, backend)
        policy_pin = history.policy_digest(policy)
        witness_keys = history.validate_policy(policy, policy_pin, backend)
        history._observes_history(witness_keys)(chain, None)
    extra = {}
    if examine_history is None:
        for seal in sealed_blocks(directory, pinned["height"]):
            chain = verify_certified(chain, seal, witness_keys=witness_keys)
            if observe is not None:
                observe(chain, seal)
    else:
        if witness_output is not None:
            raise ValueError("select one witnessed verification path")
        with sharded_history(directory, pinned, backend, observe=observe, observe_from=observe_from) as verified:
            chain = verified.ledger
            extra = examine_history(verified)
    if state_head(chain) != pinned:
        raise ValueError("certificate replay did not reach the pinned state")
    proof = wallet.read_json(directory / "balance-proof.json")
    balance = sdk.verify_balance_proof(proof, chain_id=chain.chain_id, height=chain.height, tip=chain.tip,
                                       state_root=pinned["state_root"], account=proof["account"])
    snapshot = wallet.read_json(directory / "snapshot/manifest.json")
    index = snapshot["index"]
    if snapshot["head"] != pinned or state_pages.root(index) != pinned["state_root"]:
        raise ValueError("snapshot differs from the pinned writer")
    fetch = lambda key: wallet.read_json(directory / "snapshot/pages" / page_name(key))
    restored = state_pages.restore(index, fetch)
    if chain.state_commitment(restored) != pinned["state_root"]:
        raise ValueError("restored state differs from the pinned writer")
    if (restored["compute"]["jobs"]["verification-0"]["status"] != "settled" or balance != "1"
            or restored["accounts"][proof["account"]]["nonce"] != 1):
        raise ValueError("restored holder or monetary obligation differs")
    result = {**extra, "head": pinned, "certified_accounts": len(restored["accounts"]), "wallet_balance": balance,
              "supply": sdk.native_supply(chain), "elapsed_ms": round((monotonic() - started) * 1000)}
    if witness_output is not None:
        issued = int(time())
        statement = {**pinned, "schema": history.STATEMENT, "policy_digest": policy_pin,
                     "policy_version": policy["version"], "issued_at": issued, "valid_until": issued + 600}
        bundle = history.assemble([history._sign(name, keys, statement, policy, backend)
                                   for name, keys in list(signers.items())[:policy["witness_threshold"]]])
        witness_output.mkdir(mode=0o700)
        wallet.write_json(witness_output / "policy.json", policy)
        wallet.write_json(witness_output / "checkpoint.json", bundle)
        destination = witness_output / "follower"
        with Follower(destination, genesis, chain.chain_id, policy, policy_pin, backend=backend) as follower:
            follower.bootstrap(bundle, snapshot, fetch, at_unix=issued)
        with Follower(destination, genesis, chain.chain_id, policy, policy_pin, backend=backend) as reopened:
            if state_head(reopened.ledger) != pinned:
                raise ValueError("keyless follower restart changed the witnessed account head")
        result["witness_policy_pin"] = policy_pin
        result["keyless_follower_restart"] = True
        wallet.write_json(witness_output / "recovery.json", result)
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("certify", "verify"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--initial", type=int, default=state_pages.MAX_ACCOUNTS)
    parser.add_argument("--next-capacity", type=int, default=state_pages.MAX_ACCOUNTS + 1)
    parser.add_argument("--head", type=Path)
    parser.add_argument("--live", action="store_true", help="certify through four disposable mutual TLS peers")
    parser.add_argument("--libcrypto", type=Path, help="use this OpenSSL library for the disposable campaign or replay")
    parser.add_argument("--witness-output", type=Path, help="rehearse a separate-role witnessed follower restore")
    args = parser.parse_args()
    backend = StandardCrypto(memory_library=str(args.libcrypto)) if args.libcrypto else None
    if args.action == "certify":
        result = certify(args.directory, initial=args.initial, next_capacity=args.next_capacity, live=args.live,
                         backend=backend)
    else:
        if args.head is None:
            parser.error("verification requires a separately retained --head")
        result = verify(args.directory, wallet.read_json(args.head), backend=backend, witness_output=args.witness_output)
    print(canonical(result).decode())


if __name__ == "__main__":
    main()
