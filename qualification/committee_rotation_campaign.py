"""Exercise native rotating TEST committees using the installed mTLS operator."""

from argparse import ArgumentParser
from contextlib import ExitStack, closing
import json
from pathlib import Path
from secrets import token_hex
from sqlite3 import OperationalError, connect
from subprocess import CompletedProcess, PIPE, Popen, TimeoutExpired, run as run_command
import sys
from tempfile import TemporaryDirectory
from time import monotonic, monotonic_ns, sleep, time_ns

from cryptogenesis import codec, dynamic_roster_policy, dynamic_sov_roster, genesis_ceremony, ledger, wallet
from cryptogenesis import native_committee_handoff as election, validator_registry_governance as registry_governance
from cryptogenesis.ledger import LedgerError
from cryptogenesis.research_storage import sha256
from cryptogenesis.validator_registry import ValidatorRegistry, committee_ordinals, member_commitment

from . import committee_evidence, proof_components, public_retention_profile
from .committee_test_transport import CommitteeTestTransport, leaf_commitment
from .component_consensus import ComponentCrypto
from .component_operator import HEAD_PATH
from .component_directory import FORMAT as PAGED_FORMAT, write_contact_directory
from .component_topology import FORMAT
from .component_transport import ComponentPull, MANIFEST_TYPE, PageCache, SHARED_CACHE_SLOTS, SharedPageCache
from .consensus_scale_ramp import checkpoint, source_identity
from .distributed_peer import leader
from .guardian_genesis import reserve, witnessed_targets
from .live_admission import submit
from .peer_tls_fixture import OBSERVER, lab_transport
from .shared_proof_reservation import SharedProofReservation
from .unified_network import verify_certified
from .unified_rules import StandardNativeLedger
from .validation_transcendence import elapsed_ms, require


SUPPLY = 1000
PAID_SEVEN = "paid-seven-v1"


def smoke_seed(epoch):
    """Public TEST input. Never seed operator credentials or other campaigns."""
    return sha256(f"MontrealAI/CRYPTOGENESIS#184/{PAID_SEVEN}/{epoch}".encode("ascii"))


GOVERNORS = tuple(f"governor-{i}" for i in range(4))
REVIEWERS = tuple(f"reviewer-{i}" for i in range(4))
ENTROPY = tuple(f"entropy-{i}" for i in range(4))


class OperatorPool:
    def __init__(self):
        self.server = Popen([sys.executable, "-I", "-m", "qualification.component_worker_pool"],
                            stdin=PIPE, stdout=PIPE, text=True)

    def request(self, operation, **fields):
        self.server.stdin.write(json.dumps({"operation": operation, **fields}) + "\n")
        self.server.stdin.flush()
        line = self.server.stdout.readline()
        if not line:
            raise LedgerError("the private TEST worker launcher stopped")
        return json.loads(line)

    def close(self):
        try:
            self.server.stdin.close()
        except BrokenPipeError:
            # Preserve the original launcher failure during stack unwinding.
            pass
        finally:
            self.server.wait(timeout=20)
            self.server.stdout.close()


class SharedOperator:
    def __init__(self, pool, arguments, log):
        self.pool = pool
        self.pid = pool.request("start", arguments=arguments, log=str(log))

    def poll(self):
        return self.pool.request("poll", pid=self.pid)

    def terminate(self):
        self.pool.request("signal", pid=self.pid, graceful=True)

    def kill(self):
        self.pool.request("signal", pid=self.pid, graceful=False)

    def wait(self, timeout=None):
        deadline = monotonic() + timeout if timeout is not None else float("inf")
        while monotonic() < deadline:
            status = self.poll()
            if status is not None:
                return status
            sleep(0.02)
        raise TimeoutExpired("independent native TEST operator", timeout)


def payee(role):
    return f"payee-{role}"


def configured_duty_size(operators, requested, duty_epochs):
    """Size post-fault draws independently, keeping at least one parked exit candidate."""
    size = ledger.VALIDATORS + 1 if requested is None else requested
    require(requested is None or duty_epochs is not None, "a committee override requires a duty window")
    require(type(size) is int and ledger.VALIDATORS <= size <= ledger.SOV_DYNAMIC_ROSTER_LIMIT,
            "duty committee size outside the native governed roster range")
    require(size < operators, "a paid exit requires a parked role outside the final committee")
    return size


def draw_size(epoch, duty_size, founding=ledger.VALIDATORS, expanded=ledger.VALIDATORS + 1):
    # The existing fault drills expand by one and contract to the native
    # founding size. Only the post-recovery committee is configurable.
    if epoch == 1:
        return expanded
    return founding if epoch == 2 else duty_size


def final_outage(active, quorum, rotated, proposer):
    """Leave exactly a native quorum so the rotated identity must sign."""
    require(rotated in active and proposer in active and
            quorum == (2 * len(active)) // 3 + 1, "unexpected validator rotation quorum")
    return sorted(set(active) - {rotated, proposer})[:len(active) - quorum]


def fixture(crypto, transport, founding, *, incremental_payees=False, committee_size=5, eligibility_rules=None):
    roles = tuple(transport.endpoints)
    owners = ("alice", "bob", "fees", *(payee(role) for role in roles))
    keys = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
            for name in (*roles, *GOVERNORS, *REVIEWERS, *ENTROPY, *owners)}
    policies = {name: ledger.make_policy(pair.values()) for name, pair in keys.items()}
    evidence = {
        name: {field: codec.digest(f"committee-rehearsal-{field}", name)
               for field in ("eligibility", "custody", "fault_domain")}
        for name in roles
    }
    for name in roles:
        evidence[name]["transport"] = leaf_commitment(transport.endpoints[name].pin)
    operators = {name: codec.digest("committee-rehearsal-operator", name) for name in roles}
    records = {name: registry_governance.member_record(name, policies[name], operators[name],
                                                        evidence[name], payee(name)) for name in roles}
    registry = ValidatorRegistry()
    for role in founding:
        registry = registry.add(records[role])
    roster_policy = {
        "schema": dynamic_roster_policy.SCHEMA, "version": 1, "minimum_active": ledger.VALIDATORS,
        "maximum_active": committee_size,
        "minimum_fault_domains": ledger.VALIDATORS, "minimum_membership_block_gap": 2,
        "eligibility_rules": (codec.digest("committee-rehearsal", "disposable operators")
                              if eligibility_rules is None else eligibility_rules),
    }
    genesis_owners = ("alice", "bob", "fees", *(payee(role) for role in founding)) if incremental_payees else owners
    genesis = ledger.make_genesis(
        {name: {"balance": SUPPLY if name == "alice" else 0, "policy": policies[name]} for name in genesis_owners},
        {name: policies[name] for name in founding}, name="Isolated rotating committee native TEST",
        pq_only=True, native_asset={"symbol": "TEST", "decimals": 0}, validator_replacement=True,
        native_fees={"transfer": 60, "registration": 0, "collector": "fees"},
        governors={name: policies[name] for name in GOVERNORS}, native_rounds=True, sustained_rounds=True,
        validator_economics={"share_bps": 10000, "payees": {name: payee(name) for name in founding}},
        validator_capacity=ledger.COMMITTEE_TEST_PROFILE,
        validator_roster_review={"schema": dynamic_sov_roster.TEST_REVIEW_SCHEMA,
                                 "authorities": {name: policies[name] for name in REVIEWERS}},
        validator_roster_policy={"policy": roster_policy,
                                 dynamic_roster_policy.OPERATORS: {role: evidence[role] for role in founding}},
        validator_committee_handoff={
            "schema": registry_governance.SCHEMA, "registry": registry.summary, "maximum_committee_size": committee_size,
            "minimum_domains": ledger.VALIDATORS, election.REVIEWERS: {name: policies[name] for name in ENTROPY},
            "founding_operators": {name: operators[name] for name in founding},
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


def retain_duties(archive, operators, parent, seal):
    """Export only authenticated application packets from the assigned signers' journals."""
    block = seal["native_block"]
    height = parent.height + 1
    proposal = ledger.block_id(block["body"])
    scheduled = sorted(parent.state["validators"])
    performed, unreadable = {}, []
    for role in scheduled:
        journal = operators / role / f"round-{height}.sqlite3"
        if not journal.is_file():
            continue
        try:
            with closing(connect(journal.absolute().as_uri() + "?mode=ro", uri=True, timeout=1)) as database:
                row = database.execute("SELECT record FROM peer_outbox WHERE name = ?", ("application/None",)).fetchone()
        except OperationalError:
            unreadable.append(role)
            continue
        if row is None:
            continue
        packet = codec.loads(row[0])
        if (packet["validator"], packet["kind"], packet["proposal"]) == (role, "application", proposal):
            parent.validate_vote(block["body"], {"validator": role, "block_id": proposal,
                                                 "signatures": packet["signatures"]})
            performed[role] = packet["signatures"]
    included = sorted(block["certificate"])
    verified = set(included) | performed.keys()
    wallet.write_json(archive / "duties" / f"{height:08d}.json", {
        "height": height, "parent": parent.tip, "proposal": proposal, "scheduled": scheduled,
        "performed_outbox": performed, "included": included, "outbox_unreadable": unreadable,
        "without_matching_application_duty": sorted(set(scheduled) - verified),
    })
    return scheduled, verified, included


def recover_with_cold_cache(peers, parked, plan):
    parent = peers.chain
    provider = min(parent._state["validators"])
    peers.stop(parked)
    history = peers.state / parked
    journal = max(history.glob("round-*.sqlite3"), key=lambda path: int(path.stem.split("-")[1]))
    journal_pin = sha256(journal.read_bytes())
    certificate = history / "seals" / f"{parent.height:08d}" / "manifest.json"
    certificate_pin = sha256(certificate.read_bytes())
    first = peers.collect(plan.intent(parent), "settle funded TEST work while a prior signer is offline")
    second_parent = peers.chain
    second = peers.collect(plan.intent(second_parent), "settle a second payment for cold proof replay")
    peers.stop(provider)
    cache = SharedPageCache(peers.proof_cache)
    for path in cache.root.glob("*.bin"):
        path.unlink()
    def pages(chain, seal):
        return proof_components.prepare({"source": "peer-sync", "seal": seal}, "seal",
                                        proof_components.anchor(chain)).pages

    missing = pages(parent, first)
    damaged = pages(second_parent, second)
    identity, raw = next((key, value) for key, value in damaged.items()
                         if all(cache.slot(key) != cache.slot(other) for other in missing))
    cache.slot(identity).write_bytes(b"\0" * len(raw))
    require(cache.read(identity, len(raw)) is None, "corrupt shared proof page passed validation")
    require(all(not cache.slot(key).exists() for key in missing), "cold fault did not remove the first seal's proof pages")
    start = monotonic()
    peers.start(parked)
    peers.wait(lambda: peers.status(parked).get("tip") == peers.chain.tip, "cold proof recovery with eligible alternate")
    recovery_ms = elapsed_ms(start)
    require(sha256(journal.read_bytes()) == journal_pin and sha256(certificate.read_bytes()) == certificate_pin,
            "cold proof fallback changed the retained signer journal or certified history")
    wallet.write_json(peers.archive / "cold-proof-recovery.json", {
        "returning_role": parked, "unavailable_provider": provider, "retained_journal_sha256": journal_pin,
        "retained_certificate_sha256": certificate_pin, "checkpoint": checkpoint(peers.chain),
        "recovery_ms": recovery_ms, "corrupt_proof_refused": True, "refetched_seals": 2,
    })
    peers.start(provider)
    peers.wait(lambda: peers.status(provider).get("tip") == peers.chain.tip, "restore proof provider")


class Peers:
    def __init__(self, archive, private, chain, keys, transport, library, stack, paged_contacts, batch_pages,
                 bounded_follower_sync=False, operator_context=None, shared_public_proofs=False,
                 capture_duties=False, public_proof_reservation=None, *, feed=None):
        self.feed = feed
        self.chain, self.keys, self.transport = chain, keys, transport
        self.archive, self.private, self.stack = archive, private, stack
        self.roles = tuple(transport.endpoints)
        self.founding = tuple(chain._state["validators"])
        self.batch_pages = batch_pages
        self.bounded_follower_sync = bounded_follower_sync
        self.operator_context = operator_context
        self.track_public_prefix = bool(operator_context and shared_public_proofs and capture_duties
                                        and public_proof_reservation)
        self.retirement_commands = []
        self.capture_duties = capture_duties
        self.plan = None
        self.duty_window = None
        self.duty_scheduled, self.duty_performed, self.duty_included = set(), set(), set()
        self.public_pool = None
        self.proof_cache = None
        self.public_proof_reservation = public_proof_reservation
        if shared_public_proofs:
            self.public_pool = private / "certified-public-pages"
            self.public_pool.mkdir(mode=0o700)
            if public_proof_reservation is not None:
                SharedProofReservation.create(self.public_pool, public_proof_reservation)
            self.proof_cache = private / "refetchable-public-pages"
            self.proof_cache.mkdir(mode=0o700)
        self.state = private / "operators"
        self.peers = {}
        self.receipts = []
        self.refusals = {}
        self.runtime_samples = stack.enter_context((archive / "local-runtime-samples.jsonl").open("ab"))
        self.tls = CommitteeTestTransport(transport.endpoints, transport.allowed_clients)
        cache = SharedPageCache(self.proof_cache) if self.proof_cache is not None else None
        self.observer = ComponentPull(transport.client(OBSERVER), PageCache(private / "observer-pages"),
                                      batch_pages=batch_pages, seal_cache=cache)
        self.library, self.library_sha256 = library, sha256(library.read_bytes())
        self.topology = private / "topology.json"
        endpoints = {role: {field: getattr(endpoint, field) for field in ("address", "port", "name", "pin")}
                     for role, endpoint in transport.endpoints.items()}
        if paged_contacts is None:
            wallet.write_json(self.topology, {
                "format": FORMAT, "chain_id": chain.chain_id, "peers": endpoints,
                "observer_pins": sorted(self.tls.observers),
            })
        else:
            for index in range(paged_contacts - len(endpoints)):
                role = f"offline-contact-{index}"
                endpoints[role] = {"address": "127.0.0.2", "port": 10000 + index, "name": "offline.test",
                                   "pin": sha256(role.encode("ascii"))}
            public = archive / "contacts"
            write_contact_directory(public, chain.chain_id, endpoints.items(), self.tls.observers)
            self.topology = public / "topology.json"
        self.bundle = archive / "genesis-possession.json"
        ports = {role: transport.endpoints[role].port for role in self.founding}
        candidate = {"schema": "cryptogenesis.genesis-candidate.v1", "genesis": chain.genesis,
                     "chain_id": chain.chain_id, "ports": ports}
        wallet.write_json(self.bundle, {
            "chain_id": chain.chain_id, "ports": ports,
            "approvals": [genesis_ceremony.approve(candidate, chain.chain_id, kind, role, keys[role])
                          for kind, role in sorted(genesis_ceremony.consent_roles(chain))],
        })
        for role in self.roles:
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
        command = self._common_command("run", role, options)
        if self.batch_pages:
            command.append("--batch-pages")
        if self.bounded_follower_sync:
            command.append("--bounded-follower-sync")
        if self.public_pool is not None:
            command.extend(("--shared-public-proof-pool", str(self.public_pool)))
            command.extend(("--shared-public-page-cache", str(self.proof_cache)))
        if self.public_proof_reservation is not None:
            command.extend(("--shared-public-proof-reservation", str(self.public_proof_reservation)))
        return command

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
        path = self.private / f"{role}.log"
        command = self.command(role)
        if self.operator_context is not None:
            arguments = command[command.index("qualification.component_operator") + 1:]
            worker = SharedOperator(self.operator_context, arguments, path)
        else:
            with path.open("ab") as log:
                worker = Popen(command, stdout=log, stderr=log)
        self.peers[role] = worker
        self.stack.callback(self.stop, role)

    def stop(self, role):
        worker = self.peers.pop(role, None)
        if isinstance(worker, SharedOperator) and worker.pool.server.poll() is not None:
            # The child is fenced by the kernel when its own parent exits.
            # Do not issue another request on a dead pipe or signal a reused PID.
            return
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
                exit_code = worker.poll()
                if exit_code is not None:
                    diagnostic = (self.private / f"{role}.log").read_text().splitlines()[-1:]
                    raise LedgerError(f"{role} exited with {exit_code} at {reason}: {diagnostic}")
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
            require(self.submit(item)["accepted"], f"live intake refused {label}")
        parent = self.chain
        scope = proof_components.anchor(parent)
        height = scope["height"]
        self.wait(lambda: all(self.status(role).get("height", -1) >= height for role in self.peers), label)
        active = parent._state["validators"]
        role = next(name for name in sorted(active) if name in self.peers)
        record = self.wait(lambda: self.observer.packet(self.transport.endpoints[role], scope, "seal"), label)
        seal = record["seal"]
        advanced = verify_certified(parent, seal)
        if self.plan is not None:
            self.plan.check(advanced)
        require(seal["native_block"]["body"]["transactions"] == [item], f"wrong certified {label} intent")
        statuses = {name: self.status(name) for name in self.peers}
        require(all(row["height"] > height or row["tip"] == advanced.tip for row in statuses.values()),
                f"different tips after {label}")
        prepared = proof_components.prepare({"source": "peer-sync", "seal": seal}, "seal", scope)
        proof_components.publish(self.archive / "seals" / f"{height:08}", prepared)
        if self.track_public_prefix:
            copies = [self.state / role / "seals" / f"{height:08d}" for role in self.peers]
            observed = self.operator_context.request(
                "observe", archive=str(self.archive), provider=str(self.library),
                chain_id=advanced.chain_id, height=height, public_seals=[str(path) for path in copies])
            require(observed == advanced.tip, "independent keyless TEST prefix differs at collection")
        retention_ms = elapsed_ms(beginning)
        self.runtime_samples.write(codec.canonical({
            "observed_at_ms": time_ns() // 1_000_000, "height": height, "tip": advanced.tip,
            "operation": label, "submission_to_retention_ms": retention_ms,
            "runtimes": {name: {key: row[key] for key in ("pid", "height", "tip", "active")}
                         for name, row in statuses.items()},
        }) + b"\n")
        self.runtime_samples.flush()
        if self.duty_window is not None:
            scheduled, performed, included = retain_duties(self.archive, self.state, parent, seal)
            self.duty_scheduled.update(scheduled)
            self.duty_performed.update(performed)
            self.duty_included.update(included)
            self.duty_window["end_height"] = height
            self.duty_window["common_synchronized"] = sorted(set(self.duty_window["common_synchronized"]) & {
                name for name, row in statuses.items() if row["height"] == height and row["tip"] == advanced.tip
            })
        expected = SUPPLY
        if self.feed is not None:
            from cryptogenesis.native_federation import reconciled_local_supply
            expected = reconciled_local_supply(advanced, advanced._state)
        require(sum(row["balance"] for row in advanced._state["accounts"].values()) == expected, "TEST supply changed")
        self.chain = advanced
        self.receipts.append({
            "height": height, "operation": label, "submission_to_retention_ms": retention_ms,
            "election_epoch": advanced._state[election.FIELD]["selection_epoch"],
            "eligible": advanced._state[election.FIELD]["registry"]["count"],
            "outgoing": sorted(active), "resulting": sorted(advanced._state["validators"]),
            "prevote_signers": sorted(seal["prevotes"]["signatures"]), "precommit_signers": sorted(seal["precommits"]["signatures"]),
            "application_signers": sorted(seal["native_block"]["certificate"]), "proof_wire_bytes": prepared.wire_bytes,
            "checkpoint": checkpoint(advanced),
        })
        return seal

    def transfer(self, amount):
        return payment(self.chain, self.keys, amount)

    def retained_proof(self):
        return self.archive / "seals" / f"{self.chain.height:08}"

    def record_refusal(self, label, reason):
        self.refusals[label] = reason
        wallet.write_json(self.archive / "observed-refusals.json", self.refusals, replace=True)

    def retirement_attempt(self, role, proof, use_cursor):
        command = self.command(role, retirement_proof=proof)
        if not use_cursor:
            return run_command(command, capture_output=True, timeout=20)
        log = self.private / f"offline-refusal-{len(self.retirement_commands)}.log"
        arguments = command[command.index("qualification.component_operator") + 1:]
        started = monotonic()
        worker = SharedOperator(self.operator_context, arguments, log)
        try:
            code = worker.wait(timeout=max(0, 20 - (monotonic() - started)))
        except TimeoutExpired:
            worker.kill()
            worker.wait(timeout=5)
            raise
        elapsed = monotonic() - started
        self.retirement_commands.append({"pid": worker.pid, "elapsed_us": int(elapsed * 1_000_000), "exit_code": code})
        wallet.write_json(self.archive / "retirement-commands.json", self.retirement_commands, replace=True)
        require(elapsed <= 20, "whole offline retirement command exceeded twenty seconds")
        return CompletedProcess(command, code, stderr=log.read_bytes())

    def require_refusal(self, label, result, expected):
        diagnostic = result.stderr.decode("utf-8", errors="replace").splitlines()
        reason = diagnostic[-1] if diagnostic else "no refusal diagnostic"
        self.record_refusal(label, {"exit_code": result.returncode, "diagnostic": reason})
        require(result.returncode == 1 and expected in reason, f"{label}: {reason}")


def verify_selection(epoch, certified_epoch, outgoing, selected, observed):
    require(epoch == certified_epoch and set(observed) == set(selected),
            "installed operator state did not realize the selected committee")
    changed = set(outgoing) != set(selected)
    # The first two fault exercises explicitly require cutovers. Later
    # certified draws can repeat the same roster, especially in a small pool.
    require(epoch > 2 or changed, "fault rotation requires a changed committee")
    return changed


def payment(chain, keys, amount):
    body = chain.transaction("transfer", "alice", {"to": "bob", "amount": amount})
    return ledger.envelope(body, wallet.sign_message(chain.crypto, keys["alice"], ledger.tx_message(body)))


class RotationPlan:
    """Project disposable TEST proposals only. A forecast is never a certificate."""

    def __init__(self, directory, parent):
        self.directory = directory
        directory.mkdir(mode=0o700)
        self.tips = [parent.tip]
        self.queued_digest = None

    def intent(self, parent, *, offset=1):
        self.check(parent)
        height = parent.height + offset
        item = wallet.read_json(self.directory / str(height))
        if offset == 1:
            require(ledger.block_id(parent.prepare_block([item])) == self.tips[height],
                    "staged TEST proposal differs from the preflight")
        elif offset != 2 or sha256(codec.canonical(item)) != self.queued_digest:
            raise LedgerError("unexpected queued handoff payment")
        return item

    def check(self, chain):
        require(chain.height < len(self.tips) and self.tips[chain.height] == chain.tip,
                "certified TEST parent differs from the preflight")


def preflight(peers, policies, evidence, records, registry, duty_epochs, committee_size, disjoint, duty_size,
              *, before_rotations=None, forecast_only=False, paid_seven=False):
    """Draw once per epoch. Never redraw, vote, certify or mutate the live ledger here."""
    require(peers.chain.committee_test and peers.chain.height == 0, "expected a fresh disposable TEST fixture")
    if paid_seven:
        require((len(peers.roles), len(peers.founding), committee_size, duty_size, duty_epochs) == (7, 4, 5, 6, 12)
                and not disjoint and before_rotations is None and (forecast_only or peers.track_public_prefix),
                "paid-seven-v1 requires the installed seven-role shared-proof smoke")
    preview = peers.chain.fork(reuse_proposal=False)
    plan = RotationPlan(peers.private / "intents", preview)

    def stage(item):
        peers.tls.check_intent(preview, item)
        proposal = preview.prepare_block([item])
        state, receipt = preview._preview(proposal)
        # The candidate lives only on this throwaway forecast. Do not create a
        # vote, a committee certificate, a durable checkpoint or a signer log.
        preview._state, preview._height, preview._tip = state, receipt["height"], receipt["block_hash"]
        preview._proposal_execution = None
        plan.tips.append(preview.tip)
        if not forecast_only:
            wallet.write_json(plan.directory / str(preview.height), item)

    for role in peers.roles[len(peers.founding):]:
        recipient = payee(role)
        if recipient not in preview._state["accounts"]:
            body = preview.transaction("sponsor_account", "alice", {"account": recipient, "amount": 0,
                                                                        "policy": ledger.make_policy(peers.keys[recipient].values())})
            account = ledger.envelope(body, wallet.sign_message(preview.crypto, peers.keys["alice"], ledger.tx_message(body)),
                                      proof=wallet.sign_message(preview.crypto, peers.keys[recipient], ledger.proof_message(body)))
            stage(account)
        change = {"kind": registry_governance.REGISTER, "role": role, "prior_registry": registry.summary,
                  "proof": registry.prove_role(role), "signing_policy": policies[role], "operator": records[role]["operator"],
                  "operator_evidence": evidence[role], "payee": payee(role)}
        stage(envelope(preview, change, peers.founding, evidence, peers.keys, peers.tls))
        registry = registry.add(records[role])

    if before_rotations is not None:
        stage(before_rotations(preview))
    rotations = []
    cutover_proof = {}
    scheduled = set()
    for selection_epoch in range(1, duty_epochs + 1):
        size = draw_size(selection_epoch, duty_size, len(peers.founding), committee_size)
        outgoing = tuple(sorted(preview._state["validators"]))
        if paid_seven and selection_epoch >= 3:
            stage(payment(preview, peers.keys, 1))
        change = {"kind": election.COMMIT, "selection_epoch": selection_epoch,
                  "seed": smoke_seed(selection_epoch) if paid_seven else token_hex(32), "committee_size": size,
                  "sizing_evidence": codec.digest("committee-rehearsal-size", size)}
        stage(envelope(preview, change, outgoing, evidence, peers.keys, peers.tls))
        chosen = preview._state[election.FIELD]["pending_entropy"]
        excluded = election.exclusions(preview, preview._state, selection_epoch)
        ranks = committee_ordinals(registry.summary, size, chain_id=preview.chain_id, parent=chosen["parent"],
                                   policy=chosen["policy"], epoch=selection_epoch, seed=chosen["seed"],
                                   excluded=excluded, priority=election.outstanding(
                                       preview, preview._state, selection_epoch))
        if excluded:
            cutover_proof["standby_draw"] = {"entropy": chosen, "excluded": list(excluded), "ranks": list(ranks)}
        proofs = [registry.prove(rank) for rank in ranks]
        selected = tuple(proof["member"]["role"] for proof in proofs)
        candidate = {"kind": election.ROTATE, "selection_epoch": selection_epoch, "proofs": proofs,
                     "members": {role: {"policy": policies[role], "payee": payee(role)} for role in selected}}
        item = envelope(preview, candidate, selected, evidence, peers.keys, peers.tls)
        # The 17 TEST offer enters the old committee before the handoff.
        queued = payment(preview, peers.keys, 17) if selection_epoch == 2 else None
        stage(item)
        rotations.append({"epoch": selection_epoch, "height": preview.height,
                          "outgoing": list(outgoing), "incoming": sorted(selected), "tip": preview.tip})
        if selection_epoch >= 3:
            # All window duties belong to the outgoing committee. The final incoming
            # set will not perform a duty until after the declared window.
            scheduled.update(outgoing)
        elif selection_epoch == 1:
            stage(payment(preview, peers.keys, 13))
        else:
            plan.queued_digest = sha256(codec.canonical(queued))
            stage(queued)
            if peers.capture_duties and peers.proof_cache is not None:
                for amount in (11, 7):
                    stage(payment(preview, peers.keys, amount))
    cutover = rotations[1]
    separate = set(cutover["outgoing"]).isdisjoint(cutover["incoming"])
    missing = sorted(set(peers.roles) - scheduled) if peers.capture_duties else []
    if paid_seven:
        require(not missing and [r["height"] for r in rotations] == [8, 11, *range(17, 45, 3)],
                "incomplete paid smoke schedule")
        active = sorted(preview._state["validators"])
        retired, = set(peers.roles) - set(active)
        rewards = {r: preview._state["accounts"][payee(r)]["balance"] for r in peers.roles}
        require(min(rewards.values()) > 0 and sum(rewards.values()) == 840
                and preview._state["accounts"]["alice"]["balance"] == 102,
                "unfunded smoke or unpaid role")
        # Stage the real exit, successor and final payment too. Only public
        # proposal hashes and projected account totals leave the private plan.
        change = {"kind": registry_governance.EXIT, "role": retired, "prior_registry": registry.summary,
                  "proof": registry.prove_role(retired), "signing_policy": policies[retired]}
        stage(envelope(preview, change, active, evidence, peers.keys, peers.tls))
        after_exit = registry.retire(retired, member_commitment(records[retired]))
        role = active[0]
        plan.replacement = wallet.new_keys(preview.crypto, ledger.PQ_ONLY_ALGORITHMS)
        change = {"kind": registry_governance.ROTATE_TEST_KEYS, "role": role, "prior_registry": after_exit.summary,
                  "proof": after_exit.prove_role(role), "signing_policy": ledger.make_policy(plan.replacement.values(), version=2)}
        stage(envelope(preview, change, active, evidence, {**peers.keys, role: plan.replacement}, peers.tls,
                       prior_keys=peers.keys[role]))
        stage(payment(preview, peers.keys, 19))
        balances = {k: v["balance"] for k, v in preview._state["accounts"].items()}
        require(preview.height == 47 and balances == {"alice": 23, "bob": 77, "fees": 0,
                **{payee(r): rewards[r] + (10 if r in active else 0) for r in peers.roles}},
                "paid smoke final forecast disagrees with the fixed fee schedule")
        cutover_proof.update(smoke_schedule=PAID_SEVEN, proposal_tips=plan.tips[1:],
                             rewards_before_exit=rewards, terminal_balances=balances)
    wallet.write_json(peers.archive / "rotation-preflight.json", {
        **cutover_proof,
        "scope": "disposable TEST proposal forecast only, no votes or certificates",
        "chain_id": preview.chain_id, "eligible": sorted(peers.roles), "rotations": rotations,
        "last_epoch": duty_epochs, "disjoint_required": disjoint, "disjoint": separate,
        "missing": missing, "generated_at_ms": time_ns() // 1_000_000,
    })
    require(not disjoint or separate, "preflight found overlapping handoff committees")
    require(any(role not in rotations[-1]["incoming"] and
                preview._state["accounts"][payee(role)]["balance"] > 0 for role in peers.roles),
            "preflight lacks a paid standby for retirement")
    require(not missing, "preflight left eligible TEST operators without duties")
    return (None if forecast_only else plan), registry


def history_row_digest(identifier, data):
    # A stored vote is a complete canonical document. Its length can exceed
    # the wire limit for a single string. Bind every byte without nesting it.
    return sha256(codec.canonical([identifier, sha256(data.encode("ascii"))]))


def restart_parked(peers, retired, provider, *, provider_fault=False):
    """Read-only reboot from durable certified history. Do not sign or change the chain."""
    peers.stop(retired)
    directory = peers.state / retired
    cost_path = directory / "parked-startup.json"
    publication = directory / "parked-published.json"
    progress = directory / "startup-progress.json"
    for path in (cost_path, publication, progress, directory / "status.json"):
        path.unlink(missing_ok=True)

    def journals():
        return {f.name: sha256(f.read_bytes()) for f in directory.glob("round-*.sqlite3*")}

    def history():
        # Include the native votes/index and every retained manifest, not just the head.
        rows = [(str(f.relative_to(directory)), sha256(f.read_bytes()))
                for f in sorted((directory / "seals").glob("*/manifest.json"))]
        with closing(connect((directory / "native/ledger.sqlite3").absolute().as_uri() + "?mode=ro",
                             uri=True, timeout=1)) as db:
            for table in ("blocks", "votes"):
                for height, identifier, data in db.execute(f"SELECT height,id,data FROM {table} ORDER BY height"):
                    rows.append((f"{table}/{height}", history_row_digest(identifier, data)))
        return sha256(json.dumps(rows, separators=(",", ":")).encode())

    before, retained = journals(), history()
    head = directory / "seals" / f"{peers.chain.height:08}" / "manifest.json"
    manifest = sha256(head.read_bytes())
    if provider_fault:
        # Disposable diagnostic only. The existing cold-recovery exercise
        # independently forces actual two-seal retrieval from an alternate.
        peers.stop(provider)
        cache = SharedPageCache(peers.proof_cache)
        page = wallet.read_json(head)["parts"][0]
        key, size = page["id"], page["pairs"] * proof_components.PAIR_BYTES
        cache.slot(key).write_bytes(bytes(size))
        require(provider not in peers.peers and cache.read(key, size) is None, "accepted a stale cache page")
    start = monotonic_ns()
    peers.start(retired)
    pid = peers.peers[retired].pid
    times, receipts = {}, {}

    def ready():
        # Observe each condition independently, including on the timeout path.
        status = peers.status(retired)
        if status.get("tip") == peers.chain.tip:
            times.setdefault("tip_observed_ns", monotonic_ns() - start)
        for name, path in (("receipt", cost_path), ("publication", publication)):
            if name not in receipts and path.exists():
                t = monotonic_ns()
                receipts[name] = wallet.read_json(path)
                times[name + "_read_ns"] = monotonic_ns() - t
                times[name + "_observed_ns"] = monotonic_ns() - start
                require(receipts[name]["pid"] == pid, "stale parked startup receipt")
        return bool(status.get("tip") == peers.chain.tip and len(receipts) == 2)

    try:
        peers.wait(ready, "parked identity restarts read-only")
        total_ns = monotonic_ns() - start
        cost = receipts["receipt"]
        status = peers.status(retired)
        require(total_ns <= 100_000_000_000 and cost["tip"] == peers.chain.tip
                and cost["height"] == peers.chain.height and cost["active"] is False
                and cost["signing_keys_loaded"] is False and cost["wallet_calls"] == 0 and cost["store_reused"] is True
                and cost["indexed_verified"] == cost["discovered_height"] == cost["proof_count"] == peers.chain.height
                and status["active"] is False and status["tip"] == peers.chain.tip
                and status["store_height"] == status["initial_height"] == status["height"] == peers.chain.height,
                "incorrect parked identity, receipt or deadline")
    except Exception:
        wallet.write_json(peers.archive / "parked-failure.json", dict(
            times, role=retired, pid=pid, elapsed_ns=monotonic_ns()-start,
            tip_observed="tip_observed_ns" in times, receipt_observed="receipt" in receipts,
            last_progress=wallet.read_json(progress) if progress.is_file() else None, receipts=receipts))
        raise
    peers.stop(retired)
    require(before and before == journals() and retained == history() and manifest == sha256(head.read_bytes()),
            "parked restart changed a signer journal or certified history")
    wallet.write_json(peers.archive / "parked-restart.json", dict(
        cost, **times, role=retired, start_to_visible_ms=(total_ns+999999)//1000000,
        worker_pid=pid, receipt_write_ns=receipts["publication"]["receipt_write_ns"],
        unchanged_journals=len(before), unchanged_history_sha256=retained,
        journal_set_sha256=sha256(codec.canonical(before)), retained_manifest_sha256=manifest,
        stale_cache_refused=provider_fault, unavailable_provider=provider if provider_fault else None))
    if provider_fault:
        peers.start(provider)
        peers.wait(lambda: peers.status(provider).get("tip") == peers.chain.tip, "restore parked restart provider")


def exercise(peers, policies, evidence, records, registry, duty_epochs, committee_size, disjoint, duty_size,
             *, parked_fault=False, paid_seven=False):
    plan, registry = preflight(peers, policies, evidence, records, registry, duty_epochs, committee_size, disjoint,
                               duty_size, paid_seven=paid_seven)
    peers.plan = plan
    for role in peers.roles:
        peers.start(role)
    peers.wait(lambda: all(peers.status(role) for role in peers.roles), "clean operator startup")
    require({role for role in peers.roles if peers.status(role)["active"]} == set(peers.founding),
            "unregistered operator was active")
    for role in peers.roles[len(peers.founding):]:
        if payee(role) not in peers.chain._state["accounts"]:
            peers.collect(plan.intent(peers.chain), "certify eligible operator payout account")
        peers.collect(plan.intent(peers.chain), "register eligibility")
        require(not peers.status(role)["active"], "eligibility conferred immediate voting")
    require(registry.summary == peers.chain._state[election.FIELD]["registry"], "enrolled registry differs")
    initial_checkpoint = checkpoint(peers.chain)
    retired = None
    for selection_epoch in range(1, duty_epochs + 1):
        if peers.capture_duties and selection_epoch == 3:
            peers.duty_window = {"start_after_height": peers.chain.height, "end_height": peers.chain.height,
                                 "start_utc_ms": time_ns() // 1_000_000, "selection_epoch_limit": duty_epochs,
                                 "common_synchronized": sorted(peers.peers)}
        outgoing = tuple(sorted(peers.chain._state["validators"]))
        if paid_seven and selection_epoch >= 3:
            peers.collect(plan.intent(peers.chain), "settle 1 TEST before smoke entropy commitment")
        peers.collect(plan.intent(peers.chain), "commit entropy")
        item = plan.intent(peers.chain)
        selected = tuple(item["body"]["payload"]["change"]["members"])
        if selection_epoch == 2:
            upcoming_leader = leader(outgoing, 0, peers.chain.height + 1)
            stopped = sorted(set(outgoing) - {upcoming_leader})[:len(outgoing) - peers.chain.quorum + 1]
            for role in stopped:
                peers.stop(role)
            motion_started = monotonic()
            require(peers.submit(item, role=upcoming_leader)["accepted"], "handoff motion was refused")
            pending, payment_started = plan.intent(peers.chain, offset=2), monotonic()
            require(peers.submit(pending, role=upcoming_leader)["accepted"], "pending transfer was refused")
            wallet.write_json(peers.archive / "handoff-intake.json", {
                "source_role": upcoming_leader, "old_committee": sorted(outgoing), "new_committee": sorted(selected),
                "source_role_remains_assigned": upcoming_leader in selected,
                "signed_test_offer": pending,
            })
            for role in stopped:
                peers.start(role)
            peers.collect(item, "rotate committee with a queued payment", already_submitted=motion_started)
        else:
            peers.collect(item, "rotate committee")
        observed = {role for role in peers.roles if peers.status(role)["active"]}
        peers.receipts[-1]["committee_changed"] = verify_selection(
            selection_epoch, peers.chain._state[election.FIELD]["selection_epoch"], outgoing, selected, observed)
        replay = peers.submit(item)
        require(not replay["accepted"], "old committee motion was accepted again")
        peers.record_refusal(f"committee motion replay at selection {selection_epoch}", replay)
        if selection_epoch == 1:
            upcoming_leader = leader(tuple(sorted(selected)), 0, peers.chain.height + 1)
            stopped = sorted(set(selected) - {upcoming_leader})[:len(selected) - peers.chain.quorum + 1]
            for role in stopped:
                peers.stop(role)
            preserved_height = peers.chain.height
            transfer, initial = plan.intent(peers.chain), monotonic()
            require(peers.submit(transfer)["accepted"], "below-quorum ingress refused signed payment")
            sleep(2)
            require(all(peers.status(role)["height"] == preserved_height for role in peers.peers),
                    "below-quorum peer incorrectly certified a block")
            for role in stopped:
                peers.start(role)
            peers.collect(transfer, "resume quorum and settle the queued transfer", already_submitted=initial)
        elif selection_epoch == 2:
            peers.collect(pending, "settle the same payment after cutover", already_submitted=payment_started)
            retired = min(set(outgoing) - set(selected))
            if peers.capture_duties and peers.proof_cache is not None:
                recover_with_cold_cache(peers, retired, plan)
        if peers.duty_window is not None:
            peers.duty_summary = peers.duty_window | {
                "end_utc_ms": time_ns() // 1_000_000, "last_selection_epoch": selection_epoch,
                "scheduled": sorted(peers.duty_scheduled), "performed": sorted(peers.duty_performed),
                "certificate_included": sorted(peers.duty_included),
                "without_verified_duty": sorted(set(peers.roles) - peers.duty_performed),
            }
            wallet.write_json(peers.archive / "duty-coverage.json", peers.duty_summary, replace=True)

    if not paid_seven:
        peers.plan = None
    if peers.capture_duties:
        require(peers.duty_scheduled == peers.duty_performed == set(peers.roles),
                "scheduled and performed duties must cover the whole pool")
        peers.duty_window = None
        # The selected committee may have readmitted the original paid retiree.
        retired = min(role for role in peers.roles if role not in peers.chain.state["validators"]
                      and peers.chain.state["accounts"][payee(role)]["balance"] > 0)

    active = tuple(sorted(peers.chain._state["validators"]))
    tls_client = ComponentPull(peers.transport.client(retired), peers.observer.cache)
    probe = peers.transport.endpoints[active[0]]
    require(tls_client.read(probe, HEAD_PATH, 4096, MANIFEST_TYPE)[0] is not None,
            "unfenced parked role lacks authenticated read access")
    prior_balance = peers.chain._state["accounts"][payee(retired)]["balance"]
    require(prior_balance > 0, "the departing operator has no paid rewards to reconcile")
    change = {"kind": registry_governance.EXIT, "role": retired, "prior_registry": registry.summary,
              "proof": registry.prove_role(retired), "signing_policy": policies[retired]}
    if peers.track_public_prefix:
        restart_parked(peers, retired, active[0], provider_fault=parked_fault)
    else:
        peers.stop(retired)
        peers.start(retired)
        peers.wait(lambda: peers.status(retired).get("tip") == peers.chain.tip, "parked identity restarts read-only")
        require(peers.status(retired)["active"] is False, "restart restored a parked node's voting authority")
        peers.stop(retired)
    use_cursor = peers.track_public_prefix
    peers.track_public_prefix = False  # Freeze the independently verified parent before its exit.
    exit_item = (plan.intent(peers.chain) if paid_seven else
                 envelope(peers.chain, change, active, evidence, peers.keys, peers.tls))
    peers.collect(exit_item, "retire inactive role")
    registry = registry.retire(retired, member_commitment(records[retired]))
    require(registry.summary == peers.chain._state[election.FIELD]["registry"], "exit leaves a different enrolled root")
    require(peers.chain._state["accounts"][payee(retired)]["balance"] == prior_balance,
            "retirement changed the parked operator's earned balance")
    require(tls_client.read(probe, HEAD_PATH, 4096, MANIFEST_TYPE)[0] is None,
            "active peer accepted a permanently retired TLS leaf")
    peers.record_refusal("retired TLS leaf", {"accepted": False, "certified_height": peers.chain.height})
    # A parked offline peer cannot fetch its own exit with the fenced leaf.
    # Deliver the publicly certified cutover into its existing durable store.
    unrelated = peers.archive / "seals" / f"{initial_checkpoint['height']:08}"
    unchanged = peers.retirement_attempt(retired, unrelated, use_cursor)
    peers.require_refusal("unrelated offline retirement proof", unchanged, "different profile, role, or certified parent")
    applied = peers.retirement_attempt(retired, peers.retained_proof(), use_cursor)
    peers.require_refusal("offline retirement imported", applied, "certified retirement")
    attempt = peers.retirement_attempt(retired, None, use_cursor)
    peers.require_refusal("restart after durable retirement", attempt, "certified retirement")
    if use_cursor:
        # Independently replay the complete private store in an ordinary fresh
        # interpreter, with the same startup deadline as other cold peers.
        ordinary = run_command(peers.command(retired), capture_output=True, timeout=100)
        peers.require_refusal("full cold replay after OFFLINE exit", ordinary, "certified retirement")
    role = active[0]
    original = peers.keys[role]
    replacement = plan.replacement if paid_seven else wallet.new_keys(peers.chain.crypto, ledger.PQ_ONLY_ALGORITHMS)
    policy = ledger.make_policy(replacement.values(), version=2)
    wallet.save_wallet(peers.state / role / "wallet-2.json", replacement)
    peers.keys[role] = replacement
    change = {"kind": registry_governance.ROTATE_TEST_KEYS, "role": role, "prior_registry": registry.summary,
              "proof": registry.prove_role(role), "signing_policy": policy}
    item = (plan.intent(peers.chain) if paid_seven else
            envelope(peers.chain, change, active, evidence, peers.keys, peers.tls, prior_keys=original))
    incorrect = {**item, "proof": {**item["proof"], "prior_possession": item["proof"]["possession"]}}
    wrong_keys = peers.submit(incorrect)
    require(not wrong_keys["accepted"], "replacement keys were accepted as their own predecessor")
    peers.record_refusal("replacement credentials as prior possession", wrong_keys)
    peers.collect(item, "rotate an active validator's dual-family keys")
    transfer = plan.intent(peers.chain) if paid_seven else peers.transfer(19)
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
    stopped = final_outage(active, peers.chain.quorum, role, upcoming_leader)
    for other in stopped:
        peers.stop(other)
    seal = peers.collect(transfer, "settle using the new two-family validator policy")
    require(role in seal["native_block"]["certificate"], "the rotated validator did not actually sign the new certificate")
    for other in stopped:
        peers.start(other)
    peers.wait(lambda: all(peers.status(other).get("tip") == peers.chain.tip for other in stopped),
               "resync after certified key rotation")
    return retired, role, prior_balance, initial_checkpoint


def _measure(archive, library, *, operators=7, paged_contacts=None, batch_pages=False, incremental_payees=False,
        bounded_follower_sync=False, share_runtime_code=False, shared_public_proofs=False, duty_epochs=None,
        public_proof_reservation=None, founding_size=ledger.VALIDATORS, committee_size=5, disjoint=False,
        duty_committee_size=None, coverage_first=False, parked_fault=False, paid_seven=False):
    require(type(operators) is int and operators >= 7, "the local campaign needs at least seven operators")
    require(duty_epochs is None or duty_epochs >= 3, "the duty window must follow both fault rotations")
    require(public_proof_reservation is None or shared_public_proofs,
            "a physical proof reservation requires the shared TEST archive")
    if paid_seven:
        require((operators, founding_size, committee_size, duty_committee_size, duty_epochs, paged_contacts)
                == (7, 4, 5, 6, 12, 7) and incremental_payees and bounded_follower_sync and share_runtime_code
                and shared_public_proofs and public_proof_reservation == 335544320
                and not (batch_pages or disjoint or coverage_first or parked_fault),
                "paid-seven-v1 is restricted to the installed smoke")
    roles = tuple(f"seat-{i}" for i in range(operators))
    # Disposable fixture only. The certified network remains governed.
    require(type(founding_size) is int and type(committee_size) is int and
            ledger.VALIDATORS <= founding_size < committee_size <= min(operators - 1, ledger.SOV_DYNAMIC_ROSTER_LIMIT),
            "TEST committee sizes must fit the governed range and leave a standby")
    require(not coverage_first or (disjoint and duty_epochs is not None),
            "single-pool coverage rule requires the disjoint TEST profile and a declared duty window")
    require(not disjoint or founding_size + committee_size <= operators, "disjoint TEST cutover cannot fit")
    require(founding_size in (ledger.VALIDATORS, 7), "select a founding roster supported by the native profile")
    require(not parked_fault or (share_runtime_code and shared_public_proofs and duty_epochs and public_proof_reservation),
            "parked restart fault requires the instrumented TEST install")
    duty_size = configured_duty_size(operators, duty_committee_size, duty_epochs)
    if duty_committee_size is None:
        duty_size = committee_size
    founding = roles[:founding_size]
    if paged_contacts is None and operators > ledger.COMPONENT_TEST_LIMIT:
        paged_contacts = operators
    if paged_contacts is not None:
        require(operators <= paged_contacts <= operators + 55000, "local contact fixture exceeds loopback port range")
    source, tree = source_identity()
    library = library.resolve(strict=True)
    archive.mkdir(mode=0o700)
    started = monotonic()
    with TemporaryDirectory(prefix="committee-test-", dir=archive.parent) as directory, ExitStack() as stack:
        context = None
        if share_runtime_code:
            if sys.platform != "linux":
                raise ValueError("the isolated TEST fork-server trial requires Linux")
            # Reap the server after its children so Linux resource accounting
            # includes their measured CPU in the campaign parent's usage.
            context = OperatorPool()
            stack.callback(context.close)
        private = Path(directory)
        transport = lab_transport(private / "transport", reserve(roles))
        crypto = ComponentCrypto(library)
        genesis, keys, policies, evidence, records, registry = fixture(
            crypto, transport, founding, incremental_payees=incremental_payees,
            committee_size=max(committee_size, duty_size),
            eligibility_rules=election.SINGLE_POOL_COVERAGE if coverage_first else None)
        chain = StandardNativeLedger(genesis, crypto)
        wallet.write_json(archive / "genesis.json", genesis)
        peers = Peers(archive, private, chain, keys, transport, library, stack, paged_contacts, batch_pages,
                      bounded_follower_sync, context, shared_public_proofs, duty_epochs is not None,
                      public_proof_reservation)
        if public_proof_reservation is not None:
            stack.enter_context(public_retention_profile.capture(peers))
        retired, rotated, retained_reward, initial = exercise(
            peers, policies, evidence, records, registry, duty_epochs or 2, committee_size, disjoint, duty_size,
            parked_fault=parked_fault, paid_seven=paid_seven)
        final = checkpoint(peers.chain)
        witness = witnessed_targets(archive, private, crypto, initial, final)
        peers.recover(witness, final)
        require(readback(archive, final).state == peers.chain.state, "offline keyless replay disagrees")
        elapsed = elapsed_ms(started)
    require(source_identity() == (source, tree), "live qualification source changed")
    record = {"source": source, "tree": tree, "scope": committee_evidence.LIVE,
              "peer_instances": operators, "hosts": 1, "administrators": 1, "checkpoint": final,
              "batch_pages": batch_pages, "incremental_payees": incremental_payees,
              "bounded_follower_sync": bounded_follower_sync,
              "shared_runtime_code": share_runtime_code,
              "shared_public_proofs": shared_public_proofs,
              "shared_refetchable_proof_cache_slots": SHARED_CACHE_SLOTS if shared_public_proofs else None,
              "shared_certified_proof_reservation_bytes": public_proof_reservation,
              "duty_coverage": getattr(peers, "duty_summary", None),
              "distinct_certified_application_signers": len({role for block in peers.receipts
                                                            for role in block["application_signers"]}),
              "contact_directory_format": PAGED_FORMAT if paged_contacts is not None else FORMAT,
              "contact_directory_sha256": sha256(peers.topology.read_bytes()) if paged_contacts is not None else None,
              "contact_records": operators if paged_contacts is None else paged_contacts,
              "permanently_exited": retired, "retirement_retained_paid_reward": retained_reward,
              "retired_tls_leaf_fenced": True, "retired_restart_refused": True,
              "rotated_active_role": rotated, "prior_keys_refused_post_rotation": True,
              "keyless_replay": True, "witness_keys": "separate disposable TEST roles under the same administration",
              "entropy_scope": "local OS randomness approved by disposable TEST roles under common administration",
              "test_supply": SUPPLY, "elapsed_ms": elapsed, "blocks": peers.receipts}
    record.update(founding_size=founding_size, fault_committee_size=committee_size, duty_committee_size=duty_size)
    if paid_seven:
        record.update(smoke_schedule=PAID_SEVEN, entropy_scope="preregistered paid-seven-v1 TEST epoch seeds")
    return record


def run(archive, library, *, stdout=None, offline_export_fixture=None, **options):
    if offline_export_fixture is None:
        record = _measure(archive, library, **options)
    else:
        # The regression input is a separate, explicitly marked TEST genesis.
        # Never supply measurements, fill gaps, or write into an old campaign.
        require(not options.get("paid_seven"), "offline input cannot run the installed smoke")
        record = committee_evidence.read(offline_export_fixture, identity=source_identity())
        require(record["scope"] == committee_evidence.FIXTURE and record["checkpoint"]["height"] == 519
                and record["peer_instances"] == options["operators"] == 100 and options["duty_epochs"] == 160,
                "expected the isolated offline h519 regression")
        archive.mkdir(mode=0o700)
    payload = committee_evidence.publish(archive / "report.json", record)
    if stdout is not None:
        if stdout.write(payload) != len(payload):
            raise OSError("short TEST evidence stdout write")
        stdout.flush()
    return record


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--libcrypto", required=True, type=Path)
    parser.add_argument("--operators", type=int, default=7,
                        help="start this many distinct real TEST operator processes on the local executor")
    parser.add_argument("--paged-contacts", type=int,
                        help="include offline contacts to exercise bounded topology reads (no extra validators)")
    parser.add_argument("--batch-pages", action="store_true", help="group missing proof-page reads")
    parser.add_argument("--incremental-payees", action="store_true",
                        help="certify nonfounding TEST payee accounts after Genesis using native sponsorship")
    parser.add_argument("--bounded-follower-sync", action="store_true",
                        help="stagger and bound certificate polling for standby TEST processes")
    parser.add_argument("--share-runtime-code", action="store_true",
                        help="preload public code in a keyless Linux fork server for separate TEST operators")
    parser.add_argument("--share-public-proofs", action="store_true",
                        help="deduplicate immutable certified public proof pages on the local disk")
    parser.add_argument("--founding-size", type=int, default=ledger.VALIDATORS,
                        help="governed initial and second-cutover committee size")
    parser.add_argument("--committee-size", type=int, default=5, help="first fault draw and default duty size")
    parser.add_argument("--duty-committee-size", type=int, help="govern post-recovery committee size separately")
    parser.add_argument("--paid-seven-v1", dest="paid_seven", action="store_true",
                        help="pinned 47-block seven-role reward coverage smoke only")
    parser.add_argument("--parked-fault", action="store_true",
                        help="also test a parked restart with a stale page and provider offline")
    parser.add_argument("--coverage-first", action="store_true",
                        help="enroll the disposable single-pool TEST standby and first-coverage policy")
    parser.add_argument("--require-disjoint", action="store_true", help="refuse overlap before operator startup")
    parser.add_argument("--duty-epochs", type=int,
                        help="declare the final selection epoch allowed for post-recovery duty coverage")
    parser.add_argument("--shared-public-proof-reservation", type=int,
                        help="bound the total unique durable public proof bytes on this TEST host")
    parser.add_argument("--offline-export-fixture", type=Path,
                        help="serialize a marked offline h519 test vector to a new directory, never a live trial")
    args = parser.parse_args()
    run(args.output, args.libcrypto, stdout=sys.stdout.buffer, offline_export_fixture=args.offline_export_fixture,
                 operators=args.operators, paged_contacts=args.paged_contacts,
                 batch_pages=args.batch_pages, incremental_payees=args.incremental_payees,
                 bounded_follower_sync=args.bounded_follower_sync, share_runtime_code=args.share_runtime_code,
                 shared_public_proofs=args.share_public_proofs, duty_epochs=args.duty_epochs,
                 public_proof_reservation=args.shared_public_proof_reservation,
                 founding_size=args.founding_size, committee_size=args.committee_size, disjoint=args.require_disjoint,
                 duty_committee_size=args.duty_committee_size, coverage_first=args.coverage_first,
                 parked_fault=args.parked_fault, paid_seven=args.paid_seven)


if __name__ == "__main__":
    main()
