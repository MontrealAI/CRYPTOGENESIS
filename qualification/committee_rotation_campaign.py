"""Exercise native rotating TEST committees using the installed mTLS operator."""

from argparse import ArgumentParser
from contextlib import ExitStack
from pathlib import Path
from secrets import token_hex
from subprocess import Popen, TimeoutExpired, run as run_command
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from cryptogenesis import codec, dynamic_roster_policy, dynamic_sov_roster, genesis_ceremony, ledger, wallet
from cryptogenesis import native_committee_handoff as election, validator_registry_governance as registry_governance
from cryptogenesis.ledger import LedgerError
from cryptogenesis.research_storage import sha256
from cryptogenesis.validator_registry import ValidatorRegistry, committee_ordinals, member_commitment

from . import proof_components
from .committee_test_transport import CommitteeTestTransport, leaf_commitment
from .component_consensus import ComponentCrypto
from .component_operator import HEAD_PATH
from .component_topology import FORMAT
from .component_transport import ComponentPull, MANIFEST_TYPE, PageCache
from .consensus_scale_ramp import checkpoint, source_identity
from .distributed_peer import leader
from .guardian_genesis import reserve, witnessed_targets
from .live_admission import submit
from .peer_tls_fixture import OBSERVER, lab_transport
from .unified_network import verify_certified
from .unified_rules import StandardNativeLedger
from .validation_transcendence import elapsed_ms, require


SUPPLY = 1000
SEATS = tuple(f"seat-{i}" for i in range(7))
FOUNDING = SEATS[:4]
GOVERNORS = tuple(f"governor-{i}" for i in range(4))
REVIEWERS = tuple(f"reviewer-{i}" for i in range(4))
ENTROPY = tuple(f"entropy-{i}" for i in range(4))
def payee(role):
    return f"payee-{role}"


PAYEES = {role: payee(role) for role in SEATS}


def fixture(crypto, transport, *, seats=SEATS):
    owners = ("alice", "bob", "fees", *(payee(role) for role in seats))
    keys = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
            for name in (*seats, *GOVERNORS, *REVIEWERS, *ENTROPY, *owners)}
    policies = {name: ledger.make_policy(pair.values()) for name, pair in keys.items()}
    evidence = {
        name: {field: codec.digest(f"committee-rehearsal-{field}", name)
               for field in ("eligibility", "custody", "fault_domain")}
        for name in seats
    }
    for name in seats:
        evidence[name]["transport"] = leaf_commitment(transport.endpoints[name].pin)
    operators = {name: codec.digest("committee-rehearsal-operator", name) for name in seats}
    records = {name: registry_governance.member_record(name, policies[name], operators[name],
                                                        evidence[name], payee(name)) for name in seats}
    registry = ValidatorRegistry()
    for role in FOUNDING:
        registry = registry.add(records[role])
    roster_policy = {
        "schema": dynamic_roster_policy.SCHEMA, "version": 1, "minimum_active": 4, "maximum_active": 5,
        "minimum_fault_domains": 4, "minimum_membership_block_gap": 2,
        "eligibility_rules": codec.digest("committee-rehearsal", "disposable operators"),
    }
    genesis = ledger.make_genesis(
        {name: {"balance": SUPPLY if name == "alice" else 0, "policy": policies[name]} for name in owners},
        {name: policies[name] for name in FOUNDING}, name="Isolated rotating committee native TEST",
        pq_only=True, native_asset={"symbol": "TEST", "decimals": 0}, validator_replacement=True,
        native_fees={"transfer": 60, "registration": 0, "collector": "fees"},
        governors={name: policies[name] for name in GOVERNORS}, native_rounds=True, sustained_rounds=True,
        validator_economics={"share_bps": 10000, "payees": {name: PAYEES[name] for name in FOUNDING}},
        validator_capacity=ledger.COMMITTEE_TEST_PROFILE,
        validator_roster_review={"schema": dynamic_sov_roster.TEST_REVIEW_SCHEMA,
                                 "authorities": {name: policies[name] for name in REVIEWERS}},
        validator_roster_policy={"policy": roster_policy,
                                 dynamic_roster_policy.OPERATORS: {role: evidence[role] for role in FOUNDING}},
        validator_committee_handoff={
            "schema": registry_governance.SCHEMA, "registry": registry.summary, "maximum_committee_size": 5,
            "minimum_domains": 4, election.REVIEWERS: {name: policies[name] for name in ENTROPY},
            "founding_operators": {name: operators[name] for name in FOUNDING},
        },
    )
    return genesis, keys, policies, evidence, records, registry


def envelope(chain, change, selected, evidence, keys, transport, *, prior_keys=None):
    members = tuple(selected)
    payload = {"change": change, "review_evidence": codec.digest("committee-rehearsal-review", change),
               "topology_sha256": transport.topology_sha256(chain.chain_id, members),
               dynamic_roster_policy.OPERATORS: {role: evidence[role] for role in members}}
    body = chain.transaction(ledger.SOV_DYNAMIC_ROSTER_OPERATION, "governance", payload, valid_for=1)
    signing = lambda role, message: wallet.sign_message(chain.crypto, keys[role], message)
    approvals = {name: signing(name, ledger.tx_message(body)) for name in GOVERNORS[:3]}
    proof = {"parent": chain.tip, "handoff": {}, "review": {}, "possession": {}, "payee": {}}
    for name in REVIEWERS[:3]:
        proof["review"][name] = signing(name, dynamic_sov_roster.message(chain, body, "review"))
    handoff = sorted(members)[:2 * len(members) // 3 + 1]
    kind = change["kind"]
    if kind in registry_governance.OPERATIONS:
        role = change["role"]
        proof["possession"] = signing(role, dynamic_sov_roster.message(chain, body, "possession"))
        proof["payee"] = signing(payee(role), dynamic_sov_roster.message(chain, body, "payee"))
    else:
        proof["handoff"] = {role: signing(role, dynamic_sov_roster.message(chain, body, "handoff"))
                            for role in handoff}
    if kind == election.COMMIT:
        proof[election.ENTROPY] = {name: signing(name, election.entropy_message(chain, body))
                                   for name in ENTROPY[:3]}
    elif kind == election.ROTATE:
        incoming = set(members) - chain._state["validators"].keys()
        proof["possession"] = {role: signing(role, dynamic_sov_roster.message(chain, body, "possession"))
                              for role in sorted(incoming.difference(handoff))}
        proof["payee"] = {role: signing(payee(role), dynamic_sov_roster.message(chain, body, "payee"))
                         for role in sorted(incoming)}
    elif kind == registry_governance.ROTATE_TEST_KEYS:
        proof["possession"] = signing(change["role"], dynamic_sov_roster.message(chain, body, "possession"))
        proof["prior_possession"] = wallet.sign_message(
            chain.crypto, prior_keys, dynamic_sov_roster.message(chain, body, "prior_possession"))
    return ledger.envelope(body, proof=proof, approvals=approvals)


def readback(archive, expected, *, federation_history=None):
    """Replay standalone public proof components without an operator store or signer."""
    chain = StandardNativeLedger(wallet.read_json(archive / "genesis.json"))
    if federation_history is not None:
        federation_history.bind(chain)
    require(chain.committee_test and chain.chain_id == expected["chain_id"], "unexpected TEST proof history")
    for height in range(1, expected["height"] + 1):
        parent = proof_components.anchor(chain)
        record = proof_components.load(archive / "seals" / f"{height:08}", "seal", parent)
        chain = verify_certified(chain, record["seal"])
    require(checkpoint(chain) == expected, "replayed TEST history differs from its retained checkpoint")
    return chain


class Peers:
    def __init__(self, archive, private, chain, keys, transport, library, stack, *, seats=SEATS, feed=None):
        self.chain, self.keys, self.transport = chain, keys, transport
        self.archive, self.private, self.stack = archive, private, stack
        self.feed = feed
        self.state = private / "operators"
        self.peers = {}
        self.receipts = []
        self.refusals = {}
        self.tls = CommitteeTestTransport(transport.endpoints, transport.allowed_clients)
        self.observer = ComponentPull(transport.client(OBSERVER), PageCache(private / "observer-pages"))
        self.library, self.library_sha256 = library, sha256(library.read_bytes())
        self.topology = private / "topology.json"
        wallet.write_json(self.topology, {
            "format": FORMAT, "chain_id": chain.chain_id,
            "peers": {role: {field: getattr(endpoint, field) for field in ("address", "port", "name", "pin")}
                      for role, endpoint in transport.endpoints.items()},
            "observer_pins": sorted(self.tls.observers),
        })
        self.bundle = archive / "genesis-possession.json"
        ports = {role: transport.endpoints[role].port for role in FOUNDING}
        candidate = {"schema": "cryptogenesis.genesis-candidate.v1", "genesis": chain.genesis,
                     "chain_id": chain.chain_id, "ports": ports}
        wallet.write_json(self.bundle, {
            "chain_id": chain.chain_id, "ports": ports,
            "approvals": [genesis_ceremony.approve(candidate, chain.chain_id, kind, role, keys[role])
                          for kind, role in sorted(genesis_ceremony.consent_roles(chain))],
        })
        for role in seats:
            wallet.save_wallet(self.state / role / "wallet-1.json", keys[role])

    def _common_command(self, mode, role, options):
        credentials = self.transport.credentials[role]
        common = {"genesis": self.archive / "genesis.json", "chain-id": self.chain.chain_id,
                  "topology": self.topology, "topology-sha256": sha256(self.topology.read_bytes()),
                  "ca": credentials.ca, "certificate": credentials.certificate, "tls-key": credentials.key}
        if self.feed is not None:
            common["federation-feed"] = self.feed
        command = [sys.executable, *(["-I"] if sys.flags.isolated else []), "-m", "qualification.component_operator", mode]
        for key, value in (common | options).items():
            command.extend((f"--{key}", str(value)))
        return command

    def command(self, role, *, retirement_proof=None):
        options = {
                   "genesis-possession": self.bundle, "identity": role, "state": self.state, "listen": "127.0.0.1",
                   "libcrypto": self.library, "libcrypto-sha256": self.library_sha256}
        if retirement_proof is not None:
            options["retirement-proof"] = retirement_proof
        return self._common_command("run", role, options)

    def recover(self, witness, checkpoint_pin):
        policy, pin, prior, terminal, _ = witness
        recovery = self.private / "cold-reconstruction"
        command = self._common_command("reconstruct", OBSERVER, {
            "checkpoint": terminal, "witness-policy": policy, "witness-pin": pin,
            "previous-checkpoint": prior, "output": recovery,
        })
        result = run_command(command, capture_output=True, timeout=120)
        require(result.returncode == 0, result.stderr.decode("utf-8", errors="replace"))
        receipt = wallet.read_json(recovery / "reconstruction.json")
        require(receipt["native_signer"] is False and receipt["checkpoint"] == checkpoint_pin
                and receipt["witness_anchor"]["block_id"] == checkpoint_pin["tip"],
                "authenticated keyless recovery differs from the retained TEST checkpoint")
        wallet.write_json(self.archive / "keyless-reconstruction.json", receipt)

    def start(self, role):
        with (self.private / f"{role}.log").open("ab") as log:
            worker = Popen(self.command(role), stdout=log, stderr=log)
        self.peers[role] = worker
        self.stack.callback(self.stop, role)

    def stop(self, role):
        worker = self.peers.pop(role, None)
        if worker is not None and worker.poll() is None:
            worker.terminate()
            try:
                worker.wait(timeout=5)
            except TimeoutExpired:
                worker.kill()
                worker.wait(timeout=5)

    def status(self, role):
        path = self.state / role / "status.json"
        value = wallet.read_json(path) if path.is_file() else {}
        if value.get("pid") == self.peers[role].pid:
            return value
        return {}

    def wait(self, predicate, reason):
        now = monotonic()
        while monotonic() - now < 100:
            for role, worker in self.peers.items():
                if worker.poll() is not None:
                    diagnostic = (self.private / f"{role}.log").read_text().splitlines()[-1:]
                    raise LedgerError(f"{role} exited at {reason}: {diagnostic}")
            result = predicate()
            if result:
                return result
            sleep(.07)
        raise LedgerError(f"TEST operators did not complete {reason}")

    def submit(self, item, *, role=None):
        if role is None:
            role = next(role for role in sorted(self.chain._state["validators"]) if role in self.peers)
        return submit(self.state / role, item, standard=True, committee_test=True)

    def collect(self, item, label, *, already_submitted=None):
        beginning = monotonic() if already_submitted is None else already_submitted
        if already_submitted is None:
            response = self.submit(item)
            require(response["accepted"], f"live intake refused {label}: {response.get('reason', 'no diagnostic')}")
        parent = self.chain
        scope = proof_components.anchor(parent)
        height = scope["height"]
        self.wait(lambda: all(self.status(role).get("height", -1) >= height for role in self.peers), label)
        active = parent._state["validators"]
        role = next(name for name in sorted(active) if name in self.peers)
        record = self.wait(lambda: self.observer.packet(self.transport.endpoints[role], scope, "seal"), label)
        seal = record["seal"]
        advanced = verify_certified(parent, seal)
        require(seal["native_block"]["body"]["transactions"] == [item], f"wrong certified {label} intent")
        statuses = [self.status(peer) for peer in self.peers]
        require(all(row["height"] > height or row["tip"] == advanced.tip for row in statuses),
                f"different tips after {label}")
        prepared = proof_components.prepare({"source": "peer-sync", "seal": seal}, "seal", scope)
        proof_components.publish(self.archive / "seals" / f"{height:08}", prepared)
        if self.feed is None:
            require(sum(row["balance"] for row in advanced._state["accounts"].values()) == SUPPLY, "TEST supply changed")
        self.chain = advanced
        self.receipts.append({
            "height": height, "operation": label, "submission_to_retention_ms": elapsed_ms(beginning),
            "election_epoch": advanced._state[election.FIELD]["selection_epoch"],
            "eligible": advanced._state[election.FIELD]["registry"]["count"],
            "outgoing": sorted(active), "resulting": sorted(advanced._state["validators"]),
            "prevote_signers": sorted(seal["prevotes"]["signatures"]), "precommit_signers": sorted(seal["precommits"]["signatures"]),
            "application_signers": sorted(seal["native_block"]["certificate"]), "proof_wire_bytes": prepared.wire_bytes,
            "checkpoint": checkpoint(advanced),
        })
        return seal

    def transfer(self, amount):
        body = self.chain.transaction("transfer", "alice", {"to": "bob", "amount": amount})
        return ledger.envelope(body, wallet.sign_message(self.chain.crypto, self.keys["alice"], ledger.tx_message(body)))

    def retained_proof(self):
        return self.archive / "seals" / f"{self.chain.height:08}"

    def record_refusal(self, label, reason):
        self.refusals[label] = reason
        wallet.write_json(self.archive / "observed-refusals.json", self.refusals, replace=True)

    def require_refusal(self, label, result, expected):
        diagnostic = result.stderr.decode("utf-8", errors="replace").splitlines()
        reason = diagnostic[-1] if diagnostic else "no refusal diagnostic"
        self.record_refusal(label, {"exit_code": result.returncode, "diagnostic": reason})
        require(result.returncode == 1 and expected in reason, f"{label}: {reason}")


def exercise(peers, policies, evidence, records, registry):
    for role in SEATS:
        peers.start(role)
    peers.wait(lambda: all(peers.status(role) for role in SEATS), "clean operator startup")
    require({role for role in SEATS if peers.status(role)["active"]} == set(FOUNDING),
            "unregistered operator was active")
    for role in SEATS[len(FOUNDING):]:
        change = {"kind": registry_governance.REGISTER, "role": role, "prior_registry": registry.summary,
                  "proof": registry.prove_role(role), "signing_policy": policies[role], "operator": records[role]["operator"],
                  "operator_evidence": evidence[role], "payee": PAYEES[role]}
        peers.collect(envelope(peers.chain, change, FOUNDING, evidence, peers.keys, peers.tls), "register eligibility")
        registry = registry.add(records[role])
        require(not peers.status(role)["active"], "eligibility conferred immediate voting")

    initial_checkpoint = checkpoint(peers.chain)
    retired = None
    for selection_epoch, size in ((1, 5), (2, 4)):
        outgoing = tuple(sorted(peers.chain._state["validators"]))
        change = {"kind": election.COMMIT, "selection_epoch": selection_epoch,
                  "seed": token_hex(32), "committee_size": size,
                  "sizing_evidence": codec.digest("committee-rehearsal-size", size)}
        peers.collect(envelope(peers.chain, change, outgoing, evidence, peers.keys, peers.tls), "commit entropy")
        chosen = peers.chain._state[election.FIELD]["pending_entropy"]
        ranks = committee_ordinals(registry.summary, size, chain_id=peers.chain.chain_id, parent=chosen["parent"],
                                   policy=chosen["policy"], epoch=selection_epoch, seed=chosen["seed"])
        proofs = [registry.prove(rank) for rank in ranks]
        selected = tuple(proof["member"]["role"] for proof in proofs)
        candidate = {"kind": election.ROTATE, "selection_epoch": selection_epoch, "proofs": proofs,
                     "members": {role: {"policy": policies[role], "payee": PAYEES[role]} for role in selected}}
        item = envelope(peers.chain, candidate, selected, evidence, peers.keys, peers.tls)
        if selection_epoch == 1:
            peers.collect(item, "rotate committee")
        else:
            upcoming_leader = leader(outgoing, 0, peers.chain.height + 1)
            stopped = sorted(set(outgoing) - {upcoming_leader})[:2]
            for role in stopped:
                peers.stop(role)
            motion_started = monotonic()
            require(peers.submit(item, role=upcoming_leader)["accepted"], "handoff motion was refused")
            pending, payment_started = peers.transfer(17), monotonic()
            require(peers.submit(pending, role=upcoming_leader)["accepted"], "pending transfer was refused")
            for role in stopped:
                peers.start(role)
            peers.collect(item, "rotate committee with a queued payment", already_submitted=motion_started)
        require({role for role in SEATS if peers.status(role)["active"]} == set(selected) and set(selected) != set(outgoing),
                "installed operator state did not realize the selected committee")
        replay = peers.submit(item)
        require(not replay["accepted"], "old committee motion was accepted again")
        peers.record_refusal(f"committee motion replay at selection {selection_epoch}", replay)
        if selection_epoch == 1:
            upcoming_leader = leader(tuple(sorted(selected)), 0, peers.chain.height + 1)
            stopped = sorted(set(selected) - {upcoming_leader})[:2]
            for role in stopped:
                peers.stop(role)
            preserved_height = peers.chain.height
            transfer, initial = peers.transfer(13), monotonic()
            require(peers.submit(transfer)["accepted"], "below-quorum ingress refused signed payment")
            sleep(2)
            require(all(peers.status(role)["height"] == preserved_height for role in peers.peers),
                    "below-quorum peer incorrectly certified a block")
            for role in stopped:
                peers.start(role)
            peers.collect(transfer, "resume quorum and settle the queued transfer", already_submitted=initial)
        else:
            peers.collect(pending, "settle the same payment after cutover", already_submitted=payment_started)
            retired = min(set(outgoing) - set(selected))

    active = tuple(sorted(peers.chain._state["validators"]))
    tls_client = ComponentPull(peers.transport.client(retired), peers.observer.cache)
    probe = peers.transport.endpoints[active[0]]
    require(tls_client.read(probe, HEAD_PATH, 4096, MANIFEST_TYPE)[0] is not None,
            "unfenced parked role lacks authenticated read access")
    prior_balance = peers.chain._state["accounts"][PAYEES[retired]]["balance"]
    require(prior_balance > 0, "the departing operator has no paid rewards to reconcile")
    change = {"kind": registry_governance.EXIT, "role": retired, "prior_registry": registry.summary,
              "proof": registry.prove_role(retired), "signing_policy": policies[retired]}
    peers.stop(retired)
    peers.start(retired)
    peers.wait(lambda: peers.status(retired).get("tip") == peers.chain.tip, "parked identity restarts read-only")
    require(peers.status(retired)["active"] is False, "restart restored a parked node's voting authority")
    peers.stop(retired)
    peers.collect(envelope(peers.chain, change, active, evidence, peers.keys, peers.tls), "retire inactive role")
    registry = registry.retire(retired, member_commitment(records[retired]))
    require(registry.summary == peers.chain._state[election.FIELD]["registry"], "exit leaves a different enrolled root")
    require(peers.chain._state["accounts"][PAYEES[retired]]["balance"] == prior_balance,
            "retirement changed the parked operator's earned balance")
    require(tls_client.read(probe, HEAD_PATH, 4096, MANIFEST_TYPE)[0] is None,
            "active peer accepted a permanently retired TLS leaf")
    peers.record_refusal("retired TLS leaf", {"accepted": False, "certified_height": peers.chain.height})
    # A parked offline peer cannot fetch its own exit with the fenced leaf.
    # Deliver the publicly certified cutover into its existing durable store.
    unchanged = run_command(peers.command(retired, retirement_proof=peers.archive / "seals" / "00000009"),
                            capture_output=True, timeout=20)
    peers.require_refusal("unrelated offline retirement proof", unchanged, "different profile, role, or certified parent")
    applied = run_command(peers.command(retired, retirement_proof=peers.retained_proof()),
                          capture_output=True, timeout=20)
    peers.require_refusal("offline retirement imported", applied, "certified retirement")
    attempt = run_command(peers.command(retired), capture_output=True, timeout=20)
    peers.require_refusal("restart after durable retirement", attempt, "certified retirement")
    role = active[0]
    original = peers.keys[role]
    replacement = wallet.new_keys(peers.chain.crypto, ledger.PQ_ONLY_ALGORITHMS)
    policy = ledger.make_policy(replacement.values(), version=2)
    wallet.save_wallet(peers.state / role / "wallet-2.json", replacement)
    peers.keys[role] = replacement
    change = {"kind": registry_governance.ROTATE_TEST_KEYS, "role": role, "prior_registry": registry.summary,
              "proof": registry.prove_role(role), "signing_policy": policy}
    item = envelope(peers.chain, change, active, evidence, peers.keys, peers.tls, prior_keys=original)
    incorrect = {**item, "proof": {**item["proof"], "prior_possession": item["proof"]["possession"]}}
    wrong_keys = peers.submit(incorrect)
    require(not wrong_keys["accepted"], "replacement keys were accepted as their own predecessor")
    peers.record_refusal("replacement credentials as prior possession", wrong_keys)
    peers.collect(item, "rotate an active validator's dual-family keys")
    transfer = peers.transfer(19)
    next_block = peers.chain.prepare_block([transfer])
    native_vote = {"validator": role, "block_id": ledger.block_id(next_block), "signatures": wallet.sign_message(
        peers.chain.crypto, original, peers.chain.finality_message(next_block))}
    try:
        peers.chain.validate_vote(next_block, native_vote)
    except LedgerError as error:
        peers.record_refusal("formerly certified credentials after cutover", {"accepted": False, "reason": str(error)})
    else:
        raise LedgerError("formerly active credentials validated for a post-cutover vote")
    upcoming_leader = leader(active, 0, peers.chain.height + 1)
    stopped = min(set(active) - {role, upcoming_leader})
    peers.stop(stopped)
    seal = peers.collect(transfer, "settle using the new two-family validator policy")
    require(role in seal["native_block"]["certificate"], "the rotated validator did not actually sign the new certificate")
    peers.start(stopped)
    peers.wait(lambda: peers.status(stopped).get("tip") == peers.chain.tip, "resync after certified key rotation")
    return retired, role, prior_balance, initial_checkpoint


def run(archive, library):
    source, tree = source_identity()
    library = library.resolve(strict=True)
    archive.mkdir(mode=0o700)
    started = monotonic()
    with TemporaryDirectory(prefix="committee-test-", dir=archive.parent) as directory, ExitStack() as stack:
        private = Path(directory)
        transport = lab_transport(private / "transport", reserve(SEATS))
        crypto = ComponentCrypto(library)
        genesis, keys, policies, evidence, records, registry = fixture(crypto, transport)
        chain = StandardNativeLedger(genesis, crypto)
        wallet.write_json(archive / "genesis.json", genesis)
        peers = Peers(archive, private, chain, keys, transport, library, stack)
        retired, rotated, retained_reward, initial = exercise(peers, policies, evidence, records, registry)
        final = checkpoint(peers.chain)
        witness = witnessed_targets(archive, private, crypto, initial, final)
        peers.recover(witness, final)
        require(readback(archive, final).state == peers.chain.state, "offline keyless replay disagrees")
        elapsed = elapsed_ms(started)
    require(source_identity() == (source, tree), "live qualification source changed")
    record = {"source": source, "tree": tree, "scope": "valueless local TEST on one host and administrator",
              "peer_instances": len(SEATS), "hosts": 1, "administrators": 1, "checkpoint": final,
              "permanently_exited": retired, "retirement_retained_paid_reward": retained_reward,
              "retired_tls_leaf_fenced": True, "retired_restart_refused": True,
              "rotated_active_role": rotated, "prior_keys_refused_post_rotation": True,
              "keyless_replay": True, "witness_keys": "separate disposable TEST roles under the same administration",
              "entropy_scope": "local OS randomness approved by disposable TEST roles under common administration",
              "test_supply": SUPPLY, "elapsed_ms": elapsed, "blocks": peers.receipts}
    wallet.write_json(archive / "report.json", record)
    return record


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--libcrypto", required=True, type=Path)
    args = parser.parse_args()
    print(codec.canonical(run(args.output, args.libcrypto)).decode("ascii"))


if __name__ == "__main__":
    main()
