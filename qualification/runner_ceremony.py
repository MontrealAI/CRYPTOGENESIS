"""Disposable cross-runner ceremony. Only public messages cross the CI relay."""

import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import time
from urllib.request import Request, urlopen
from uuid import UUID

from cryptogenesis import archive, codec, history, wallet
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import Ledger, envelope, make_genesis, make_policy, tx_message
from cryptogenesis.node import Store

VALIDATORS = ("v0", "v1", "v2", "v3")
WITNESSES = ("w0", "w1", "w2")
ROLES = VALIDATORS + WITNESSES
VOTERS = VALIDATORS[:3]
PQ = ("ml-dsa-65", "slh-dsa-sha2-128f")
PHASE = {"register": ROLES, "proposal": ("v0",), "vote": VOTERS, "witness": WITNESSES}
REGISTER_DOMAIN = b"CRYPTOGENESIS/runner-registration/v1\x00"


class Ceremony:
    def __init__(self, role, directory, exchange, session):
        self.role = role
        self.root = directory
        self.exchange = exchange
        self.session = session
        self.backend = OpenSSLCrypto()

    def send(self, phase, value):
        wallet.write_json(self.exchange / phase / (self.role + ".json"), value)

    def receive(self, phase, role):
        return wallet.read_json(self.exchange / phase / (role + ".json"))

    def keys(self, name="signer"):
        return wallet.load_wallet(self.root / (name + ".wallet.json"), self.backend)

    def register(self, boot_id):
        self.root.mkdir(mode=0o700, parents=True, exist_ok=False)
        keys = wallet.new_keys(self.backend, PQ)
        wallet.save_wallet(self.root / "signer.wallet.json", keys)
        record = {"schema": 1, "role": self.role, "session": self.session, "guest": str(UUID(boot_id)),
                  "signer": make_policy(keys.values())}
        if self.role in ("v0", "v1"):
            owner = wallet.new_keys(self.backend, PQ)
            wallet.save_wallet(self.root / "owner.wallet.json", owner)
            record["owner"] = make_policy(owner.values())
        message = REGISTER_DOMAIN + codec.canonical(record)
        self.send("register", {"record": record, "possession": wallet.sign_message(self.backend, keys, message)})

    def configure(self, require_distinct_guests=True):
        records = {}
        for role in ROLES:
            fragment = self.receive("register", role)
            record = fragment["record"]
            if record["session"] != self.session or record["role"] != role:
                raise ValueError("registration belongs to another ceremony or role")
            policy = record["signer"]
            if policy["threshold"] != 2 or set(policy["keys"]) != set(PQ) or set(fragment["possession"]) != set(PQ):
                raise ValueError("both post-quantum credentials are required")
            message = REGISTER_DOMAIN + codec.canonical(record)
            if not all(self.backend.verify(alg, policy["keys"][alg], fragment["possession"][alg], message) for alg in PQ):
                raise ValueError("invalid ceremony possession proof")
            records[role] = record
        if require_distinct_guests and len({r["guest"] for r in records.values()}) != len(ROLES):
            raise ValueError("the ceremony requires a distinct guest boot identifier per role")
        own = make_policy(self.keys().values())
        if records[self.role]["signer"] != own:
            raise ValueError("local signing keys disagree with the registration")
        accounts = {"alice": {"balance": 100, "policy": records["v0"]["owner"]},
                    "bob": {"balance": 0, "policy": records["v1"]["owner"]}}
        genesis = make_genesis(accounts, {role: records[role]["signer"] for role in VALIDATORS},
                               name="Valueless cross-host qualification " + self.session, survivor_only_retirement=True)
        ledger = Ledger(genesis)
        policy = {"schema": history.POLICY, "chain_id": ledger.chain_id, "version": 1, "witness_threshold": 3,
                  "minimum_height": 1, "maximum_age_seconds": 3600, "witnesses": {
                      role: {"keys": records[role]["signer"]["keys"], "threshold": 2} for role in WITNESSES}}
        digest = history.policy_digest(policy)
        witness_keys = history.validate_policy(policy, digest, self.backend)
        history._check_no_role_overlap(ledger.state, witness_keys)
        wallet.write_json(self.root / "genesis.json", genesis)
        wallet.write_json(self.root / "policy.json", policy)
        wallet.write_json(self.root / "pins.json", {"genesis": ledger.chain_id, "witnesses": digest})

    def ledger(self):
        ledger = Ledger(wallet.read_json(self.root / "genesis.json"))
        if ledger.chain_id != wallet.read_json(self.root / "pins.json")["genesis"]:
            raise ValueError("genesis pin differs from ceremony")
        return ledger

    def propose(self):
        ledger = self.ledger()
        body = ledger.transaction("transfer", "alice", {"to": "bob", "amount": 17})
        tx = envelope(body, wallet.sign_message(self.backend, self.keys("owner"), tx_message(body)))
        self.send("proposal", {"body": ledger.prepare_block([tx]), "time": int(time.time())})

    def vote(self):
        proposal = self.receive("proposal", "v0")["body"]
        with closing(Store(self.root / "node", self.ledger().genesis, validator=self.role, keys=self.keys())) as node:
            self.send("vote", node.vote(proposal))

    def finalize(self):
        ledger = self.ledger()
        packet = self.receive("proposal", "v0")
        body = packet["body"]
        certificate = {}
        for role in VOTERS:
            vote = self.receive("vote", role)
            if vote["validator"] != role:
                raise ValueError("vote has the wrong signer")
            ledger.validate_vote(body, vote)
            certificate[role] = vote["signatures"]
        block = {"body": body, "certificate": certificate}
        ledger.commit(block)
        if [ledger.state["accounts"][a]["balance"] for a in ("alice", "bob")] != [83, 17]:
            raise ValueError("certified balances do not match the agreed exercise")
        if self.role in VALIDATORS:
            with closing(Store(self.root / "node", ledger.genesis, validator=self.role, keys=self.keys())) as node:
                node.commit(block)
                if node.status()["tip"] != ledger.tip:
                    raise ValueError("local node did not install the certified transfer")
        path = self.root / "ledger.jsonl"
        archive.write_archive(path, ledger.genesis, [block])
        if self.role in WITNESSES:
            policy = wallet.read_json(self.root / "policy.json")
            issued = packet["time"]
            statement = history.create_statement(path, policy, wallet.read_json(self.root / "pins.json")["witnesses"],
                                                 expected_tip=ledger.tip, issued_at=issued, valid_until=issued + 3600)
            history.validate_statement(statement, policy, history.policy_digest(policy), at_unix=int(time.time()), minimum_height=1)
            self.send("witness", history._sign(self.role, self.keys(), statement, policy, self.backend))

    def verify(self):
        policy = wallet.read_json(self.root / "policy.json")
        pin = wallet.read_json(self.root / "pins.json")["witnesses"]
        bundle = history.assemble([self.receive("witness", role) for role in WITNESSES])
        ledger, anchor = history.verify_history(self.root / "ledger.jsonl", policy, pin, bundle, at_unix=int(time.time()))
        self.send("result", {"role": self.role, "session": self.session, "chain_id": ledger.chain_id,
                             "height": ledger.height, "tip": ledger.tip, "state_root": anchor["state_root"],
                             "voters": list(VOTERS), "witnesses": list(WITNESSES), "witness_policy_digest": pin})


def wait_for_artifacts(phase):
    # The read-only job token is sent only to GitHub's fixed API origin.
    repo = os.environ["GITHUB_REPOSITORY"]
    run = int(os.environ["GITHUB_RUN_ID"])
    attempt = int(os.environ["GITHUB_RUN_ATTEMPT"])
    url = f"https://api.github.com/repos/{repo}/actions/runs/{run}/artifacts?per_page=100"
    expected = {f"sv-{attempt}-{phase}-{role}" for role in PHASE[phase]}
    deadline = time.monotonic() + 600
    while time.monotonic() < deadline:
        request = Request(url, headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"],
                                       "Accept": "application/vnd.github+json"})
        with urlopen(request, timeout=15) as response:
            data = json.load(response)
        available = {item["name"] for item in data["artifacts"] if not item["expired"]}
        if expected <= available:
            return
        time.sleep(8)
    raise TimeoutError(f"relay did not receive {phase}: {sorted(expected - available)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("register", "configure", "propose", "vote", "finalize", "verify", "wait"))
    parser.add_argument("--phase", choices=PHASE)
    args = parser.parse_args()
    if args.action == "wait":
        wait_for_artifacts(args.phase)
        return
    role = os.environ["CEREMONY_ROLE"]
    if role not in ROLES:
        raise ValueError("unknown ceremony role")
    session = os.environ["GITHUB_RUN_ID"] + "-" + os.environ["GITHUB_RUN_ATTEMPT"]
    ceremony = Ceremony(role, Path("runs/runner-private"), Path("runs/exchange"), session)
    if args.action == "register":
        ceremony.register(Path("/proc/sys/kernel/random/boot_id").read_text().strip())
    else:
        getattr(ceremony, args.action)()


if __name__ == "__main__":
    main()
