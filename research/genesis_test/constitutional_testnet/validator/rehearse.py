"""Installed RC9 loopback rehearsal and offline historical verification. Disposable TEST only."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from hashlib import sha256
from importlib.metadata import version
from io import BytesIO
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event
import time
from zipfile import ZipFile

WHEEL = "785925266c7e47f359e506531ecd0d9a6faed6cf8995e5cb2e149cbc4dd3ceaa"
HELPERS = {
    "rc7_validator/node.py": "02ca127c7dfad98ce74a96a44ea2175fc1a8f856e42bf2063268195add364f4a",
    "rc7_validator/rehearsal.py": "7dfc282cba016bce07a450f7d03ed85c0717316953f3202f195af95ba7300ec3",
    "constitutional_testnet/authority_drill.py": "ae1750f44082207aef74c8a3eabf9f15351e19526ad8e7677ec378f2a9890a6f",
    "constitutional_testnet/constitution-parity-register.json": "def740e24e9a6b931e27adee577171ef89b075af8cf63b48bf9889b5e370fe81",
}
PUBLIC = ("genesis", "policy", "checkpoint", "anchor", "1", "2", "3", "4", "consents", "renewal")


def require(ok, label):
    if not ok:
        raise ValueError("HOLD · " + label)


def install(root, source, wheel):
    raw = wheel.read_bytes()
    require(sha256(raw).hexdigest() == WHEEL, "wrong RC9 wheel")
    inventory = {}

    def write(name, data):
        path = root / name
        require(path.resolve() == path and path.is_relative_to(root), "bad wheel path")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
        inventory[name] = sha256(data).hexdigest()

    with ZipFile(BytesIO(raw)) as package:
        for name in package.namelist():
            write("runtime/" + name, package.read(name))
    for name, pin in HELPERS.items():
        data = (source / "research/genesis_test" / name).read_bytes()
        require(sha256(data).hexdigest() == pin, "wrong " + name)
        write(Path(name).name, data)
    (root / "inventory.json").write_text(json.dumps(inventory, sort_keys=True))
    sys.path.insert(0, str(root))
    import node
    node.integrity()
    import cryptogenesis
    from qualification import live_peer, native_history, device_broker
    require(all(Path(m.__file__).is_relative_to(node.RUNTIME) for m in (cryptogenesis, live_peer, native_history, device_broker))
            and version("cryptogenesis-omega-constitutional-test") == "8.8.8rc9", "installed modules")
    return node


def sample_h1(r, root, done):
    """Retain two public witness bundles without modifying the renewal loop."""
    first = None
    while not done.wait(.1):
        if not (root / "checkpoint.json").exists():
            continue
        bundle = r.wallet.read_json(root / "checkpoint.json")
        statement = bundle["statement"]
        if statement["height"] == 1:
            if first is None:
                first = bundle
            elif statement["issued_at"] > first["statement"]["issued_at"]:
                return [first, bundle]
    raise ValueError("HOLD · missing same-height witness evidence")


def produce(public, r, node):
    with TemporaryDirectory(dir="/tmp", prefix="omega-") as tmp, ExitStack() as stack:
        fleet = r.Fleet(Path(tmp), stack)
        done = Event()
        pool = stack.enter_context(ThreadPoolExecutor(1))
        stack.callback(done.set)
        sample = pool.submit(sample_h1, r, fleet.root, done)
        receipt = r.play(fleet)
        done.set()
        renewal = sample.result()
        fleet.witness.stop.set()
        fleet.watch.result()
        bundle = r.wallet.read_json(fleet.root / "checkpoint.json")
        anchor, _ = r.history.authenticate(fleet.witness.policy, fleet.witness.pin, bundle,
                                          at_unix=int(time.time()), minimum_height=4)
        r.wallet_readback(fleet, bundle, receipt)
        binding = dict(chain=fleet.chain.chain_id, policy=fleet.witness.pin,
                       payment=receipt, height=4, anchor=anchor)
        result = dict(genesis=fleet.chain.genesis, checkpoint=bundle, policy=fleet.witness.policy,
                      anchor=binding, renewal=renewal,
                      consents=r.wallet.read_json(fleet.root / r.SEATS[0] / "consents.json"))
        result.update({str(i): seal for i, seal in enumerate(fleet.seals, 1)})
        require(set(result) == set(PUBLIC), "unexpected history")
        for name, value in result.items():
            r.wallet.write_json(public / (name + ".json"), value)
        pin = node.digest(public / "anchor.json")
        node.observer(public, pin)
        r.refuse(lambda: node.observer(public, "0"*64), "foreign pins")
        return pin, fleet.witness.count


def check_balances(chain, height):
    """Independent cumulative arithmetic for these two transfers and one replacement only."""
    whole = {"frontier-reserve": 500_000_000, "network-security": 200_000_000,
             "ecosystem": 150_000_000, "treasury": 97_800_000, "founder": 52_200_000}
    require(chain.genesis["native_asset"] == {"symbol": "TEST", "decimals": 9} and
            chain.genesis["validator_economics"]["share_bps"] == 3333, "asset and fee schedule")
    expected = {role: units * 10**9 for role, units in whole.items()}
    moved = (0, 7, 7, 7, 18)[height]
    fees = (0, 9, 9, 9, 18)[height]
    expected["founder"] -= moved + fees
    expected["ecosystem"] += moved
    # On this ordered roster the fourth payout account is retained after
    # replacement. Across both fees, every fourth whole atom returns to
    # the same payout account. The fractional remainder is never an atom.
    payout, fraction = divmod(fees * 3333, 10000)
    expected["fees"] = fees - payout
    state = chain.state
    seats = ["seat-0", "seat-1", "seat-2", "seat-3" if height < 3 else "seat-4"]
    targets = ["payee-" + str(i) for i in range(4)]
    require(state["validator_payees"] == dict(zip(seats, targets, strict=True)), "payout destinations")
    expected.update({target: len(range(i, payout, 4)) for i, target in enumerate(targets)})
    actual = {n: row["balance"] for n, row in state["accounts"].items()}
    require(actual == expected and all(type(x) is int and x >= 0 for x in actual.values())
            and sum(actual.values()) == 10**18 and state["fee_fraction"] == fraction
            and state["reward_cursor"] == payout % 4, "per-height account reconciliation")
    return dict(height=height, balances=actual, transferred_atoms=moved, fee_atoms=fees,
                collector_atoms=expected["fees"], seat_atoms=payout, carry_per_10000=fraction,
                issuance_atoms=sum(actual.values()) - 10**18)


def retired_on_restore(r, read, final, first, last):
    """Check public H1 and H4 eligibility in empty throwaway journals. Never sign."""
    from contextlib import closing

    def denied(action, reason):
        try:
            action()
        except r.ledger.LedgerError as exc:
            require(str(exc) == reason, "unexpected journal refusal")
        else:
            raise ValueError("HOLD · unexpected availability")

    def observe(guard, history, checkpoint):
        seen = guard.observe_certified_head(history, checkpoint["height"], checkpoint["block_id"],
                                            checkpoint=checkpoint)
        require(seen.state_commitment() == checkpoint["state_root"], "journal state")
        return seen

    def history():
        return closing(r.NativeHistory(final.genesis, final.chain_id, lambda h: read(str(h))))

    require((first["height"], last["height"]) == (1, 4), "wrong journal checkpoints")
    lost = "device has no active signing seat at this certified parent"
    stale = "device history is below its durable certified head or vote parent"
    stopped = "local device signing is held pending authorized recovery"
    checks = []
    with TemporaryDirectory(dir="/tmp", prefix="public-check-") as work, history() as early, history() as late:
        for seat, outgoing in ((r.SEATS[3], True), (r.EXTRA, False)):
            roster = final.genesis["validators"] if outgoing else final.state["validators"]
            for alg in sorted(r.ledger.PQ_ONLY_ALGORITHMS):
                public = roster[seat]["keys"][alg]
                args = Path(work) / seat / alg, final.chain_id, seat, alg, public
                with r.device_broker.SignerJournal(*args, initialize=True) as guard:
                    before = observe(guard, early, first)
                    if outgoing:
                        guard.require_seat(before)
                    else:
                        denied(lambda: guard.require_seat(before), lost)
                    after = observe(guard, late, last)
                    if outgoing:
                        denied(lambda: guard.require_seat(after), lost)
                        guard.hold("operator-hold")
                    else:
                        guard.require_seat(after)
                        guard.require_available()
                # Reopen the same journal with a fresh H1-only reader. Neither
                # endpoint may retreat to the old, once authenticated parent.
                with history() as fresh, r.device_broker.SignerJournal(*args) as guard:
                    denied(lambda: observe(guard, fresh, first), stale)
                    require(guard._certified_head() == (4, final.tip), "lost H4 after stale read")
                    if outgoing:
                        denied(lambda: guard.require_seat(final), lost)
                        denied(guard.require_available, stopped)
                    else:
                        guard.require_seat(final)
                        guard.require_available()
                    require(guard._last_vote() is None, "unexpected vote")
                checks.append(dict(seat=seat, algorithm=alg, eligible_h1=outgoing,
                                   eligible_h4=not outgoing, stale_head_refused=True,
                                   retained_hold=outgoing))
    return dict(public_checks=checks, original_journal_transferred=False, signing=False,
                independent_custody=False, live_authority=False, votes=0)


def replay(public, pin, r, node):
    require(public.resolve(strict=True) == public and {p.name for p in public.iterdir()} ==
            {name + ".json" for name in PUBLIC} and
            all(p.is_file() and not p.is_symlink() for p in public.iterdir()), "public TEST inputs")
    require(node.digest(public / "anchor.json") == pin, "untrusted backup")
    with TemporaryDirectory(dir="/tmp", prefix="cold-") as tmp:
        cold = json.loads(subprocess.check_output([*r.COMMAND, "observer", public, pin,
                                                   "--restore", Path(tmp) / "new-reader"], timeout=90))
    require(cold["restored"] and cold["height"] == 4 and not cold["signing"], "cold reader")
    def read(name):
        return r.wallet.read_json(public / (name + ".json"))
    genesis, policy, binding, consents = map(read, ("genesis", "policy", "anchor", "consents"))
    chain = r.StandardNativeLedger(genesis, r.StandardCrypto())
    require(chain.chain_id == binding["chain"] and genesis["constitutional_test"] == r.constitutional_test.instrument()
            and set(chain.state["validators"]) == set(r.SEATS) and chain.quorum == 3, "initial seats")
    r.genesis_ceremony.verify_native_consents(chain, consents)
    require(len(consents["approvals"]) == len(r.genesis_ceremony.consent_roles(chain)), "role count")
    r.history.require_dual_family_witnesses(policy)
    require(len(policy["witnesses"]) == 3 and policy["witness_threshold"] == 2, "witness quorum")
    initial = chain.state["accounts"]
    accounting = [check_balances(chain, 0)]
    blocks = []
    for height in range(1, 5):
        seal = read(str(height))
        chain = r.verify_certified(chain, seal)
        accounting.append(check_balances(chain, height))
        blocks.append(seal["native_block"])
        if height == 1:
            previous = None
            ticks = []
            for bundle in read("renewal"):
                at = bundle["statement"]["issued_at"]
                previous, _ = r.history.authenticate(policy, binding["policy"], bundle, at_unix=at,
                                                      minimum_height=1, previous=previous)
                require(previous["height"] == 1 and previous["block_id"] == chain.tip
                        and previous["state_root"] == chain.state_commitment(), "H1 renewal")
                ticks.append(at)
            require(len(ticks) == 2 and ticks[0] < ticks[1], "same-height witness renewal")
    require(chain.tip == cold["tip"] and chain.state_commitment() == binding["anchor"]["state_root"]
            and set(chain.state["validators"]) == {*r.SEATS[:3], r.EXTRA}
            and r.SEATS[3] in chain.state["retired_validators"], "terminal state")
    require(all(len(block["body"]["transactions"]) == 1 and len(block["certificate"]) == 3
                for block in blocks), "one action per block and three-seat quorum")
    items = [block["body"]["transactions"][0] for block in blocks]
    require([item["body"]["kind"] for item in items] ==
            ["transfer", r.founder_authority.KIND, "replace_validator", "transfer"]
            and set(items[2]["approvals"]) == set(r.GOV[:3])
            and set(blocks[3]["certificate"]) == {r.SEATS[0], r.SEATS[2], r.EXTRA}, "handover")
    payments = {}
    for h, amount in ((1, 7), (4, 11)):
        item = items[h-1]
        txid = r.wallet_sdk.transaction_id(item)
        receipt = r.wallet_sdk.certify(blocks, txid)
        require(receipt and receipt["height"] == h and item["body"]["actor"] == "founder"
                and item["body"]["payload"] == {"to": "ecosystem", "amount": amount, "fee": 9}, "payment")
        payments[h] = dict(id=txid, atoms=amount, fee_atoms=9, block=receipt["block_id"])
    require(payments[1]["id"] == cold["first_payment"], "wrong first receipt")
    final = chain.state["accounts"]
    require(final["ecosystem"]["balance"] - initial["ecosystem"]["balance"] == 18
            and initial["founder"]["balance"] - final["founder"]["balance"] == 36
            and all(sum(a["balance"] for a in accounts.values()) == 10**18 for accounts in (initial, final)),
            "transfers, fees and conservation")
    bundle = read("checkpoint")
    last, _ = r.history.authenticate(policy, binding["policy"], bundle, previous=previous,
                                      at_unix=bundle["statement"]["issued_at"], minimum_height=4)
    require(last == binding["anchor"], "terminal witness history")
    eligibility = retired_on_restore(r, read, chain, previous, last)
    return dict(chain_id=chain.chain_id, anchor_sha256=pin, wheel_sha256=WHEEL, cold=cold,
                eligibility=eligibility, accounting=accounting,
                approved_roles=len(consents["approvals"]), payments=payments, h1_issued_at=ticks,
                algorithm_families=sorted(r.ledger.PQ_ONLY_ALGORITHMS),
                certificates=[sorted(b["certificate"]) for b in blocks],
                governors=sorted(items[2]["approvals"]), supply_atoms=10**18, authority="NONE")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("wheel", type=Path)
    parser.add_argument("proof", type=Path)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--run-disposable-test", action="store_true")
    action.add_argument("--verify", metavar="ANCHOR_SHA256")
    args = parser.parse_args()
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and not sys.flags.optimize
            and sys.implementation.name == "cpython", "run CPython 3.12 -ISB")
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    require(args.proof.is_absolute() and args.proof.resolve() == args.proof, "absolute unlinked path")
    with TemporaryDirectory(dir="/tmp", prefix="rc9-") as work:
        base = Path(work)
        os.environ.clear()
        os.environ.update(PATH=os.defpath, HOME=work, LANG="C.UTF-8", TMPDIR="/tmp")
        node = install(base / "installed", args.source, args.wheel)
        import rehearsal as r
        if args.run_disposable_test:
            require(not os.path.lexists(args.proof), "fresh proof directory required")
            with TemporaryDirectory(dir=args.proof.parent) as output:
                public = Path(output) / "history"
                public.mkdir()
                pin, count = produce(public, r, node)
                report = replay(public, pin, r, node)
                report["fixture"] = dict(scope="single Linux host, loopback only, ephemeral TEST roles",
                    operator="disposable-constitutional-rc7", installed="8.8.8rc9", witness_checkpoints=count,
                    supervisor_restarts=1, interrupted_intake_recovered=True, minority_held=True,
                    pinned_mTLS=True, original_receipt_verified=True, original_journals_reused=True,
                    encrypted_broker_restore=True, retired_seat_stopped=True, independent_custody=False,
                    ipfs="UNTESTED", live_hours=0)
                (Path(output) / "result.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
                args.proof.mkdir()
                public.rename(args.proof / "history")
                (Path(output) / "result.json").rename(args.proof / "result.json")
        else:
            report = replay(args.proof / "history", args.verify, r, node)
        print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
