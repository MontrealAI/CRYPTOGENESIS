"""Cross-runner certificate rehearsal using a public GitHub Actions message relay."""

import argparse
from contextlib import closing
import json
import os
from pathlib import Path
from platform import machine
import re
import time
from uuid import UUID

from qualification import artifact_relay, relay_admission
from cryptogenesis import archive, codec, history, wallet
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import Ledger, block_id, envelope, make_genesis, make_policy, tx_message
from cryptogenesis.node import Store

WITNESSES = ("w0", "w1", "w2")
PQ = ("ml-dsa-65", "slh-dsa-sha2-128f")
GENESIS_KEYS = ("ed25519", *PQ)
RETIREMENT = {"family": "elliptic-curve"}
ROUNDS = ("initial", "retirement", "successor")
REGISTER_DOMAIN = b"CRYPTOGENESIS/runner-registration/v3\x00"
RESULT_DOMAIN = b"CRYPTOGENESIS/runner-result/v3\x00"
ADMISSION_TIMEOUT = 75 * 60


def participants(count):
    if count not in (4, 7):
        raise ValueError("ceremony requires four or seven validators")
    validators = tuple(f"v{index}" for index in range(count))
    return validators, validators[: (2 * count) // 3 + 1]


def phase_roles(count):
    validators, voters = participants(count)
    return {
        "register": validators + WITNESSES,
        **{f"proposal-{step}": ("v0",) for step in ROUNDS},
        **{f"vote-{step}": voters for step in ROUNDS},
        "governance": voters,
        "witness": WITNESSES,
        "result": validators + WITNESSES,
    }


def _check_fields(value, expected):
    if type(value) is not dict or set(value) != set(expected):
        raise ValueError("invalid ceremony packet fields")


def readiness_notice(role, session, source, admission_until):
    if not re.fullmatch(r"[0-9a-f]{40}", source):
        raise ValueError("runner readiness requires the exact checked-out commit")
    if type(admission_until) is not int or admission_until <= 0:
        raise ValueError("runner readiness requires the existing unsigned deadline")
    return {"role": role, "session": session, "source": source, "admission_until": admission_until}


def announce_runner(directory, role, session, source, admission_until):
    notice = readiness_notice(role, session, source, admission_until)
    path = directory / "ready" / (role + ".json")
    try:
        wallet.write_json(path, notice)
    except FileExistsError:
        if wallet.read_json(path) != notice:
            raise ValueError("local readiness conflicts with this runner") from None


def verify_ready_notice(role, notice, session, source):
    cutoff = notice.get("admission_until") if type(notice) is dict else None
    if notice != readiness_notice(role, session, source, cutoff):
        raise ValueError(f"runner readiness differs from the expected session, source or role: {role}")
    return cutoff


def verify_ready_cohort(directory, roles, session, source):
    return min(verify_ready_notice(role, wallet.read_json(directory / "ready" / (role + ".json")), session, source)
               for role in roles)


def start_clock(directory, name, seconds, session, source, *, clock=time.monotonic, wall_clock=time.time):
    record = {"session": session, "source": source, "end": int(clock()) + seconds}
    if name == "admission":
        record["utc_end"] = int(wall_clock()) + seconds
    try:
        wallet.write_json(directory / (name + "-clock.json"), record)
    except FileExistsError:
        pass  # A resumed process must use the original clock.
    return remaining_time(directory, name, session, source, clock=clock)


def remaining_time(directory, name, session, source, *, clock=time.monotonic):
    record = wallet.read_json(directory / (name + "-clock.json"))
    fields = {"session", "source", "end", "utc_end"} if name == "admission" else {"session", "source", "end"}
    if (type(record) is not dict or set(record) != fields or
            (name == "admission" and type(record["utc_end"]) is not int) or
            record["session"] != session or record["source"] != source or type(record["end"]) is not int):
        raise ValueError(f"local {name} deadline belongs to another admission")
    remaining = record["end"] - clock()
    if remaining <= 0:
        raise TimeoutError(f"hosted {name} budget expired")
    return remaining


def remaining_protocol_time(directory, session, source, *, clock=time.monotonic):
    return remaining_time(directory, "protocol", session, source, clock=clock)


def admit_runners(directory, phases, session, source, *, clock=time.monotonic, wall_clock=time.time):
    cutoff = verify_ready_cohort(directory, phases["register"], session, source)
    relay_admission.verify_marker(wallet.read_json(directory / "admit" / "v0.json"), session, source,
                                 phases, cutoff, wall_clock=wall_clock)
    remaining_time(directory, "admission", session, source, clock=clock)
    start_clock(directory, "protocol", artifact_relay.PROTOCOL_TIMEOUT, session, source, clock=clock)


class Ceremony:
    def __init__(self, role, directory, exchange, session, validator_count=4, *, hosted_architectures=False):
        self.validators, self.voters = participants(validator_count)
        self.roles = self.validators + WITNESSES
        self.holdout = self.validators[-1]
        self.phase_roles = phase_roles(validator_count)
        if role not in self.roles:
            raise ValueError("unknown ceremony role")
        self.role = role
        self.root = directory
        self.exchange = exchange
        self.session = session
        self.hosted_architectures = hosted_architectures
        self.backend = OpenSSLCrypto()

    def expected_architecture(self, role):
        return "aarch64" if role in (self.holdout, WITNESSES[-1]) else "x86_64"

    def send(self, phase, value):
        if self.role not in self.phase_roles[phase]:
            raise ValueError("role cannot send messages in this phase")
        wallet.write_json(self.exchange / phase / (self.role + ".json"), value)

    def receive(self, phase, role):
        if role not in self.phase_roles[phase]:
            raise ValueError("unrecognized ceremony phase sender")
        return wallet.read_json(self.exchange / phase / (role + ".json"))

    def keys(self, name="signer"):
        return wallet.load_wallet(self.root / (name + ".wallet.json"), self.backend)

    def _signer(self):
        return {name: key for name, key in self.keys().items() if name in PQ}

    def _signature(self, keys, message):
        subset = {name: key for name, key in keys.items() if name in PQ}
        if set(subset) != set(PQ):
            raise ValueError("both current post-quantum keys are required")
        return wallet.sign_message(self.backend, subset, message)

    def register(self, boot_id):
        self.root.mkdir(mode=0o700, parents=True, exist_ok=False)
        algorithms = GENESIS_KEYS if self.role in self.validators else PQ
        keys = wallet.new_keys(self.backend, algorithms)
        wallet.save_wallet(self.root / "signer.wallet.json", keys)
        record = {"schema": 3, "role": self.role, "session": self.session, "guest": str(UUID(boot_id)),
                  "architecture": machine(),
                  "signer": make_policy(keys.values())}
        if self.role in ("v0", "v1"):
            owner = wallet.new_keys(self.backend, GENESIS_KEYS)
            wallet.save_wallet(self.root / "owner.wallet.json", owner)
            record["owner"] = make_policy(owner.values())
        message = REGISTER_DOMAIN + codec.canonical(record)
        self.send("register", {"record": record, "possession": wallet.sign_message(self.backend, keys, message)})

    def public_registrations(self, require_distinct_guests=True):
        records = {}
        for role in self.roles:
            fragment = self.receive("register", role)
            _check_fields(fragment, ("record", "possession"))
            record = fragment["record"]
            fields = {"schema", "session", "role", "guest", "architecture", "signer"}
            if role in ("v0", "v1"):
                fields.add("owner")
            _check_fields(record, fields)
            if (type(record["schema"]) is not int or record["schema"] != 3
                    or record["session"] != self.session or record["role"] != role
                    or str(UUID(record["guest"])) != record["guest"]):
                raise ValueError("registration belongs to another ceremony, role or guest")
            if (self.hosted_architectures and record["architecture"] != self.expected_architecture(role)):
                raise ValueError("reported machine architecture disagrees with the hosted runner assignment")
            policy = record["signer"]
            _check_fields(policy, ("version", "threshold", "keys"))
            algorithms = GENESIS_KEYS if role in self.validators else PQ
            if (type(policy["version"]) is not int or policy["version"] != 1
                    or type(policy["threshold"]) is not int or policy["threshold"] != 2
                    or set(policy["keys"]) != set(algorithms) or set(fragment["possession"]) != set(algorithms)):
                raise ValueError("registry policy or possession bundle differs from the profile")
            message = REGISTER_DOMAIN + codec.canonical(record)
            if not all(self.backend.verify(alg, policy["keys"][alg], fragment["possession"][alg], message)
                       for alg in algorithms):
                raise ValueError("invalid ceremony possession proof")
            records[role] = record
        if require_distinct_guests and len({record["guest"] for record in records.values()}) != len(self.roles):
            raise ValueError("a distinct reported guest boot identifier is required per role")
        return records

    def public_configuration(self, records):
        accounts = {"alice": {"balance": 100, "policy": records["v0"]["owner"]},
                    "bob": {"balance": 0, "policy": records["v1"]["owner"]}}
        for account in accounts.values():
            policy = account["policy"]
            if policy["threshold"] != 2 or set(policy["keys"]) != set(GENESIS_KEYS):
                raise ValueError("account portfolio differs from the profile")
        genesis = make_genesis(accounts, {role: records[role]["signer"] for role in self.validators},
                               name="Valueless cross-host qualification " + self.session, survivor_only_retirement=True)
        ledger = Ledger(genesis)
        if ledger.quorum != len(self.voters):
            raise ValueError("ceremony vote threshold disagrees with the native chain")
        policy = {"schema": history.POLICY, "chain_id": ledger.chain_id, "version": 1, "witness_threshold": 3,
                  "minimum_height": 3, "maximum_age_seconds": 3600, "witnesses": {
                      role: {"keys": records[role]["signer"]["keys"], "threshold": 2} for role in WITNESSES}}
        digest = history.policy_digest(policy)
        witness_keys = history.validate_policy(policy, digest, self.backend)
        history._check_no_role_overlap(ledger.state, witness_keys)
        return ledger, policy

    def configure(self, require_distinct_guests=True):
        records = self.public_registrations(require_distinct_guests)
        if records[self.role]["signer"] != make_policy(self.keys().values()):
            raise ValueError("local signing keys disagree with the registration")
        if records[self.role]["architecture"] != machine():
            raise ValueError("local machine architecture disagrees with the registration")
        if self.role in ("v0", "v1") and records[self.role]["owner"] != make_policy(self.keys("owner").values()):
            raise ValueError("local account keys disagree with the registration")
        ledger, policy = self.public_configuration(records)
        genesis, digest = ledger.genesis, history.policy_digest(policy)
        wallet.write_json(self.root / "genesis.json", genesis)
        wallet.write_json(self.root / "policy.json", policy)
        wallet.write_json(self.root / "pins.json", {"genesis": ledger.chain_id, "witnesses": digest})

    def ledger(self):
        ledger = Ledger(wallet.read_json(self.root / "genesis.json"))
        if ledger.chain_id != wallet.read_json(self.root / "pins.json")["genesis"]:
            raise ValueError("genesis pin differs from ceremony")
        return ledger

    def _proposal(self, round_name):
        packet = self.receive(f"proposal-{round_name}", "v0")
        _check_fields(packet, ("body", "time"))
        if type(packet["time"]) is not int:
            raise ValueError("invalid proposal timestamp")
        return packet

    def _check_round_body(self, ledger, round_name, body):
        tx, = body["transactions"]
        intent = tx["body"]
        if round_name == "retirement":
            expected = ledger.transaction("retire_family", "governance", RETIREMENT)
            if (intent != expected or set(tx["approvals"]) != set(self.voters)
                    or any(set(bundle) != set(PQ) for bundle in tx["approvals"].values())):
                raise ValueError("retirement does not use the prescribed survivor-only quorum")
        else:
            amount = 17 if round_name == "initial" else 11
            if (intent != ledger.transaction("transfer", "alice", {"to": "bob", "amount": amount})
                    or set(tx["signatures"]) != set(PQ)):
                raise ValueError("transfer differs from the reviewed valueless exercise")

    def _replay(self, through):
        return self.replay_relay(self.ledger(), through)

    def replay_relay(self, ledger, through):
        blocks = []
        for round_name in ROUNDS[:through]:
            body = self._proposal(round_name)["body"]
            self._check_round_body(ledger, round_name, body)
            certificate = {}
            for role in self.voters:
                vote = self.receive(f"vote-{round_name}", role)
                if vote["validator"] != role or set(vote["signatures"]) != set(PQ):
                    raise ValueError("certificate has the wrong signer or cryptographic families")
                ledger.validate_vote(body, vote)
                certificate[role] = vote["signatures"]
            block = {"body": body, "certificate": certificate}
            ledger.commit(block)
            blocks.append(block)
        return ledger, blocks

    def approve(self):
        ledger, _ = self._replay(1)
        body = ledger.transaction("retire_family", "governance", RETIREMENT)
        requirements = ledger.governance_requirements(body)
        if requirements["excluded_families"] != ["elliptic-curve"]:
            raise ValueError("native governance does not enforce survivor-only retirement")
        signatures = self._signature(self.keys(), tx_message(body))
        self.send("governance", {"body": body, "signatures": signatures})

    def propose(self, round_name):
        ledger, _ = self._replay(ROUNDS.index(round_name))
        if round_name == "retirement":
            body = ledger.transaction("retire_family", "governance", RETIREMENT)
            approvals = {}
            for role in self.voters:
                approval = self.receive("governance", role)
                if approval["body"] != body or set(approval["signatures"]) != set(PQ):
                    raise ValueError("governance approval differs from the canonical retirement request")
                approvals[role] = approval["signatures"]
            tx = envelope(body, approvals=approvals)
        else:
            amount = 17 if round_name == "initial" else 11
            body = ledger.transaction("transfer", "alice", {"to": "bob", "amount": amount})
            tx = envelope(body, self._signature(self.keys("owner"), tx_message(body)))
        self.send(f"proposal-{round_name}", {"body": ledger.prepare_block([tx]), "time": int(time.time())})

    def vote(self, round_name):
        ledger, _ = self._replay(ROUNDS.index(round_name))
        proposal = self._proposal(round_name)["body"]
        self._check_round_body(ledger, round_name, proposal)
        with closing(Store(self.root / "node", ledger.genesis, validator=self.role, keys=self._signer())) as node:
            if node.status()["tip"] != ledger.tip:
                raise ValueError("local vote store does not match the verified previous certificate")
            self.send(f"vote-{round_name}", node.vote(proposal))

    def finalize(self, round_name):
        if round_name == "retirement" and self.role == self.holdout:
            return
        through = ROUNDS.index(round_name) + 1
        ledger, blocks = self._replay(through)
        expected = ((83, 17), (83, 17), (72, 28))[through - 1]
        if tuple(ledger.state["accounts"][a]["balance"] for a in ("alice", "bob")) != expected:
            raise ValueError("certified balances do not match the agreed exercise")
        expected_retired = [] if through == 1 else ["elliptic-curve"]
        if ledger.state["retired_families"] != expected_retired:
            raise ValueError("recorded retirement differs from the exercise")

        if self.role in self.validators:
            expected_before = through - 1
            if round_name == "successor" and self.role == self.holdout:
                expected_before = 1
            before_tip = self.ledger().tip if expected_before == 0 else block_id(blocks[expected_before - 1]["body"])
            with closing(Store(self.root / "node", ledger.genesis, validator=self.role, keys=self._signer())) as node:
                start = node.status()
                if start["height"] != expected_before or start["tip"] != before_tip:
                    raise ValueError("unexpected height or prefix before certificate installation")
                for block in blocks[expected_before:]:
                    node.commit(block)
                if node.status()["tip"] != ledger.tip:
                    raise ValueError("local node did not install the full certified prefix")
            if round_name == "successor":
                wallet.write_json(self.root / "installation.json",
                                  {"before_height": expected_before, "after_height": ledger.height,
                                   "installed_heights": [item["body"]["height"] for item in blocks[expected_before:]]})

        if round_name != "successor":
            return
        path = self.root / "ledger.jsonl"
        archive.write_archive(path, ledger.genesis, blocks)
        if self.role in WITNESSES:
            policy = wallet.read_json(self.root / "policy.json")
            issued = self._proposal("successor")["time"]
            pin = wallet.read_json(self.root / "pins.json")["witnesses"]
            statement = history.create_statement(path, policy, pin, expected_tip=ledger.tip,
                                                 issued_at=issued, valid_until=issued + 3600)
            history.validate_statement(statement, policy, pin, at_unix=int(time.time()), minimum_height=3)
            self.send("witness", history._sign(self.role, self.keys(), statement, policy, self.backend))

    def verify(self):
        policy = wallet.read_json(self.root / "policy.json")
        pin = wallet.read_json(self.root / "pins.json")["witnesses"]
        bundle = history.assemble([self.receive("witness", role) for role in WITNESSES])
        ledger, anchor = history.verify_history(self.root / "ledger.jsonl", policy, pin, bundle, at_unix=int(time.time()))
        expected, _ = self._replay(len(ROUNDS))
        if ledger.tip != expected.tip or ledger.height != 3:
            raise ValueError("witnessed ledger does not match the certified successor")
        record = {"role": self.role, "architecture": machine(), "session": self.session, "chain_id": ledger.chain_id,
                  "height": ledger.height, "tip": ledger.tip, "state_root": anchor["state_root"],
                  "validator_count": ledger.validator_count, "quorum": ledger.quorum,
                  "voters": list(self.voters), "witnesses": list(WITNESSES), "witness_policy_digest": pin,
                  "retired_families": ledger.state["retired_families"],
                  "balances": {actor: item["balance"] for actor, item in ledger.state["accounts"].items()},
                  "transport": "GitHub Actions CI artifact relay"}
        if self.role in self.validators:
            record["installation"] = wallet.read_json(self.root / "installation.json")
        message = RESULT_DOMAIN + codec.canonical(record)
        self.send("result", {"record": record, "signatures": self._signature(self.keys(), message)})

    def public_summary(self):
        expected = self.receive("result", self.role)["record"]
        participants = {}
        for role in self.roles:
            packet = self.receive("result", role)
            _check_fields(packet, ("record", "signatures"))
            record = packet["record"]
            registration = self.receive("register", role)["record"]
            keys = registration["signer"]["keys"]
            excluded = {"role", "installation", "architecture"}
            if (record["role"] != role or record["architecture"] != registration["architecture"]
                    or set(packet["signatures"]) != set(PQ)
                    or {k: v for k, v in record.items() if k not in excluded}
                    != {k: v for k, v in expected.items() if k not in excluded}):
                raise ValueError("participants did not attest to the same ceremony state")
            message = RESULT_DOMAIN + codec.canonical(record)
            if not all(self.backend.verify(name, keys[name], packet["signatures"][name], message) for name in PQ):
                raise ValueError("invalid signed ceremony result")
            if role in self.validators:
                before = 1 if role == self.holdout else 2
                if record["installation"] != {"before_height": before, "after_height": 3,
                                               "installed_heights": list(range(before + 1, 4))}:
                    raise ValueError("installation receipt does not match the role's expected prefix")
            elif "installation" in record:
                raise ValueError("witness attestation claims validator installation")
            participants[role] = {"guest_reported": registration["guest"], "architecture": record["architecture"],
                                  "installed": record.get("installation")}
        if len({item["guest_reported"] for item in participants.values()}) != len(self.roles):
            raise ValueError("participant proof has repeated reported guest identifiers")
        architectures = sorted({item["architecture"] for item in participants.values()})
        if self.hosted_architectures and architectures != ["aarch64", "x86_64"]:
            raise ValueError("the hosted cohort did not report both required CPU architectures")
        result = {key: value for key, value in expected.items() if key not in {"role", "installation", "architecture"}}
        result.update({"participants": participants, "returning_validator": self.holdout,
                       "reported_architectures": architectures,
                       "scope": "separate CI runner jobs with self-reported guest and CPU architecture IDs; common Actions control plane and artifact relay"})
        return result

    def summarize(self):
        result = self.public_summary()
        wallet.write_json(self.root / "summary.json", result)
        print(json.dumps(result, indent=2, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("ready", "await-ready", "authorize-relay", "await-admission", "register", "configure", "approve", "propose",
                                           "vote", "finalize", "verify", "summarize", "receive-artifacts"))
    parser.add_argument("--phase")
    parser.add_argument("--round", choices=ROUNDS)
    args = parser.parse_args()
    count = int(os.environ.get("CEREMONY_VALIDATORS", "4"))
    session = "-".join((os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_RUN_ATTEMPT"], str(count)))
    admission = Path("runs/runner-admission")
    phases = phase_roles(count)
    roles = phases["register"]
    hosted = os.environ.get("CEREMONY_HOSTED_ARCHITECTURES") == "1"
    if args.action == "ready":
        role = os.environ["CEREMONY_ROLE"]
        if role not in roles:
            parser.error("invalid ceremony role")
        source = os.environ["CEREMONY_HEAD"]
        start_clock(admission, "admission", ADMISSION_TIMEOUT, session, source)
        cutoff = wallet.read_json(admission / "admission-clock.json")["utc_end"]
        announce_runner(admission, role, session, source, cutoff)
        return
    if args.action in ("await-ready", "authorize-relay", "await-admission", "receive-artifacts"):
        relay = (os.environ["GITHUB_REPOSITORY"], int(os.environ["GITHUB_RUN_ID"]),
                 int(os.environ["GITHUB_RUN_ATTEMPT"]), count)
        cooldown_file = admission / f"provider-cooldown-{session}"
        if args.action != "receive-artifacts":
            source = os.environ["CEREMONY_HEAD"]
            token = os.environ["GH_TOKEN"]
            timeout = remaining_time(admission, "admission", session, source)
            if args.action == "await-ready":
                artifact_relay.receive(*relay, "ready", roles, admission / "ready", token,
                                       timeout=timeout, poll_interval=60, cooldown_file=cooldown_file,
                                       ready_cutoff=lambda role, notice: verify_ready_notice(role, notice, session, source))
                verify_ready_cohort(admission, roles, session, source)
                return
            cutoff = verify_ready_cohort(admission, roles, session, source)
            timeout = min(timeout, cutoff - time.time())
            if timeout <= 0:
                raise TimeoutError("earliest cohort member's unsigned admission budget expired")
            if args.action == "authorize-relay":
                if os.environ["CEREMONY_ROLE"] != "v0":
                    parser.error("only the cohort coordinator can issue the unsigned admission marker")
                path = admission / "admit" / "v0.json"
                if path.exists():
                    relay_admission.verify_marker(wallet.read_json(path), session, source, phases, cutoff)
                    return  # An interrupted upload can only reuse the original, still-fresh grant.
                observed = relay_admission.wait_for_capacity(relay[0], relay[1], phases, token, timeout, cooldown_file)
                remaining_time(admission, "admission", session, source)
                value = relay_admission.marker(session, source, phases, cutoff, observed)
                relay_admission.verify_marker(value, session, source, phases, cutoff)
                wallet.write_json(path, value)
            else:
                artifact_relay.receive(*relay, "admit", ("v0",), admission / "admit", token,
                                       timeout=timeout, poll_interval=60, cooldown_file=cooldown_file)
                admit_runners(admission, phases, session, source)
            return
        if args.phase not in phase_roles(count):
            parser.error("--phase must identify a public relay phase")
        timeout = artifact_relay.REGISTRATION_TIMEOUT if args.phase == "register" else artifact_relay.PHASE_TIMEOUT
        if hosted:
            timeout = min(timeout, remaining_protocol_time(admission, session, os.environ["CEREMONY_HEAD"]))
        artifact_relay.receive(*relay, args.phase, phase_roles(count)[args.phase], Path("runs/exchange") / args.phase,
                               os.environ["GH_TOKEN"], timeout=timeout, cooldown_file=cooldown_file)
        return
    if hosted:
        remaining_protocol_time(admission, session, os.environ["CEREMONY_HEAD"])
    ceremony = Ceremony(os.environ["CEREMONY_ROLE"], Path("runs/runner-private"), Path("runs/exchange"), session, count,
                        hosted_architectures=hosted)
    if args.action == "register":
        ceremony.register(Path("/proc/sys/kernel/random/boot_id").read_text().strip())
    elif args.action in ("propose", "vote", "finalize"):
        if args.round is None:
            parser.error("--round is required for this action")
        getattr(ceremony, args.action)(args.round)
    else:
        getattr(ceremony, args.action)()


if __name__ == "__main__":
    main()
