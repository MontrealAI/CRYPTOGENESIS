"""Exercise the public preflight with real PQ registrations and checkpoints."""

import base64
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis import archive, codec, crypto, deployment_preflight as preflight, history, ledger, multihost, wallet


RELEASE = "69782fd780c3f563ba2d951963294c7283908fc3"
AT_UNIX = 120


def domains(name):
    return {kind: f"{kind}-{name}" for kind in preflight.DOMAINS}


def fixture(root, count, backend):
    owner_keys = {name: wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS) for name in ("alice", "bob")}
    registrations, validator_keys, policies, peers = [], {}, {}, {}
    for number in range(1, count + 1):
        name = f"validator-{number}"
        directory = root / name
        port = 8000 + number
        registration = multihost.prepare_validator(directory, name, port, pq_only=True)
        registrations.append(directory / "registration.json")
        validator_keys[name] = wallet.load_wallet(directory / "wallets" / f"{name}.wallet.json", backend)
        policies[name] = registration["policy"]

        # The Ed25519 SubjectPublicKeyInfo ends in its 32-byte public value.
        key = base64.b64decode(backend.generate("ed25519").public_key, validate=True)
        ssh_key = base64.b64encode(b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20" + key[-32:]).decode("ascii")
        peers[name] = {"host": f"{name}.example.test", "ssh_port": 22, "user": "validator",
                       "host_key": f"ssh-ed25519 {ssh_key}", "rpc_port": port}

    genesis = ledger.make_genesis(
        {name: {"balance": 10, "policy": ledger.make_policy(keys.values())} for name, keys in owner_keys.items()},
        policies, pq_only=True, survivor_only_retirement=True,
    )
    chain = ledger.Ledger(genesis, crypto=backend)
    blocks = []
    for amount in (1, 2):
        transfer = chain.transaction("transfer", "alice", {"to": "bob", "amount": amount})
        signatures = wallet.sign_message(backend, owner_keys["alice"], ledger.tx_message(transfer))
        body = chain.prepare_block([ledger.envelope(transfer, signatures)])
        certificate = {name: wallet.sign_message(backend, validator_keys[name], ledger.block_message(body))
                       for name in list(validator_keys)[:chain.quorum]}
        block = {"body": body, "certificate": certificate}
        chain.commit(block)
        blocks.append(block)
    short_archive, full_archive = root / "short.jsonl", root / "full.jsonl"
    archive.write_archive(short_archive, genesis, blocks[:1])
    archive.write_archive(full_archive, genesis, blocks)
    witness_keys = {name: wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS)
                    for name in ("witness-1", "witness-2", "witness-3")}
    policy = {"schema": history.POLICY, "chain_id": chain.chain_id, "version": 1,
              "witness_threshold": 2, "minimum_height": 1, "maximum_age_seconds": 100,
              "witnesses": {name: {"threshold": 2, "keys": {algorithm: key.public_key
                                                          for algorithm, key in keys.items()}}
                            for name, keys in witness_keys.items()}}
    pin = history.policy_digest(policy)
    earlier = history.create_statement(short_archive, policy, pin, expected_tip=ledger.block_id(blocks[0]["body"]),
                                       issued_at=100, valid_until=190, backend=backend)
    terminal = history.create_statement(full_archive, policy, pin, expected_tip=chain.tip,
                                         issued_at=110, valid_until=190, backend=backend)
    checkpoint = history.assemble([history._sign(name, witness_keys[name], terminal, policy, backend)
                                   for name in ("witness-1", "witness-2")])
    peer_document = {"schema": multihost.PEERS_SCHEMA, "chain_id": chain.chain_id, "peers": peers}
    plan = {"schema": preflight.PLAN, "chain_id": chain.chain_id, "witness_policy_digest": pin,
            "release_commit": RELEASE, "ssh_peers_digest": preflight.peers_digest(peer_document),
            "validators": {role: domains(role) for role in validator_keys},
            "witnesses": {role: domains(role) for role in witness_keys},
            "pin_distributors": {role: domains(role) for role in ("pin-1", "pin-2")}}
    return {"plan": plan, "peers": peer_document, "registrations": registrations,
            "archive": full_archive, "policy": policy, "checkpoint": checkpoint,
            "previous": history.retained_anchor(earlier), "expected_plan": preflight.plan_digest(plan),
            "expected_chain_id": chain.chain_id, "expected_policy": pin, "expected_release": RELEASE,
            "at_unix": AT_UNIX, "minimum_height": 2}


class DeploymentPreflightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        work = TemporaryDirectory(prefix="crg-sovereign-preflight-")
        cls.addClassCleanup(work.cleanup)
        cls.root = Path(work.name)
        backend = crypto.OpenSSLCrypto()
        cls.cases = {count: fixture(cls.root / str(count), count, backend) for count in (4, 7)}

    def test_public_pins_real_possession_proofs_and_witnessed_replay(self):
        for count, quorum in ((4, 3), (7, 5)):
            with self.subTest(count=count):
                result = preflight.verify(**self.cases[count])
                self.assertEqual(result["verdict"], "PARTIALLY VERIFIED")
                self.assertEqual(result["validator_registrations_verified"], count)
                self.assertEqual(result["checkpoint_witness_signatures_verified"], 2)
                self.assertEqual(result["witnessed_checkpoint"]["height"], 2)
                self.assertTrue(result["archive_replayed"])
                model = result["declared_single_domain_availability"]
                self.assertEqual(model["minimum_available"]["validators"], quorum)
                self.assertEqual(len(model["outages"]), (count + 3 + 2) * len(preflight.DOMAINS))
                self.assertEqual(model["blocking_domains"], [])

    def test_common_plane_is_detected_despite_valid_ssh_pins(self):
        case = deepcopy(self.cases[4])
        plan = case["plan"]
        for group, roles in (("validators", ("validator-1", "validator-2")),
                             ("witnesses", ("witness-1", "witness-2")),
                             ("pin_distributors", ("pin-1", "pin-2"))):
            for role in roles:
                plan[group][role]["hosting"] = "common-plane"
        # Use the same ID in another dependency dimension and count each role once.
        plan["validators"]["validator-1"]["custody"] = "common-plane"
        case["expected_plan"] = preflight.plan_digest(plan)
        result = preflight.verify(**case)
        self.assertEqual(result["verdict"], "BLOCKED")
        self.assertTrue(result["archive_replayed"])
        model = result["declared_single_domain_availability"]
        self.assertEqual(model["blocking_domains"], ["common-plane"])
        failure = next(item for item in model["outages"] if item["domain"] == "common-plane")
        self.assertEqual(failure["remaining"], {"validators": 2, "witnesses": 1, "pin_distributors": 0})
        self.assertEqual(failure["deficits"], ["pin_distributors", "validators", "witnesses"])

    def test_external_pins_and_ssh_endpoint_binding_fail_closed(self):
        case = self.cases[4]
        with self.assertRaisesRegex(ValueError, "independently retained digest"):
            preflight.verify(**(case | {"expected_plan": codec.digest("other", {})}))
        with self.assertRaisesRegex(ValueError, "reviewed Git release commit"):
            preflight.verify(**(case | {"expected_release": "main"}))
        altered = deepcopy(case)
        peer = altered["peers"]["peers"]["validator-2"]
        peer["host"] = "VALIDATOR-1.EXAMPLE.TEST."
        with self.assertRaisesRegex(ValueError, "pinned deployment plan"):
            preflight.verify(**altered)
        altered["plan"]["ssh_peers_digest"] = preflight.peers_digest(altered["peers"])
        altered["expected_plan"] = preflight.plan_digest(altered["plan"])
        with self.assertRaisesRegex(ValueError, "distinct SSH endpoint"):
            preflight.verify(**altered)

    def test_valid_signed_registration_for_the_wrong_active_policy_is_rejected(self):
        case = self.cases[4]
        root = self.root / "replacement"
        multihost.prepare_validator(root, "validator-1", 8001, pq_only=True)
        mismatched = [root / "registration.json", *case["registrations"][1:]]
        with self.assertRaisesRegex(ValueError, "active certified validator policies"):
            preflight.verify(**(case | {"registrations": mismatched}))

    def test_expired_checkpoint_and_conflicting_retained_ancestry_are_rejected(self):
        case = self.cases[4]
        with self.assertRaisesRegex(ValueError, "expired"):
            preflight.verify(**(case | {"at_unix": 190}))
        conflicting = case["previous"] | {"state_root": codec.digest("unrelated-root", {})}
        with self.assertRaisesRegex(ValueError, "replayed history does not match"):
            preflight.verify(**(case | {"previous": conflicting}))

    def test_cli_emits_receipt_and_domain_failure_status(self):
        case = deepcopy(self.cases[4])
        root = self.root / "cli"
        # Pin-distributor identities are declared separately from witness identities.
        case["plan"]["pin_distributors"].pop("pin-2")
        case["expected_plan"] = preflight.plan_digest(case["plan"])
        arguments = ["verify"]
        for key, option in (("plan", "plan"), ("peers", "peers"), ("policy", "policy"),
                            ("checkpoint", "checkpoint"), ("previous", "previous-anchor")):
            path = root / f"{option}.json"
            wallet.write_json(path, case[key])
            arguments.extend([f"--{option}", str(path)])
        output = root / "receipt.json"
        arguments.extend(["--output", str(output)])
        for key in ("archive", "expected_plan", "expected_chain_id", "expected_policy", "expected_release",
                    "at_unix", "minimum_height"):
            arguments.extend([f"--{key.replace('_', '-')}", str(case[key])])
        for path in case["registrations"]:
            arguments.extend(["--registration", str(path)])
        with redirect_stdout(StringIO()) as stdout, redirect_stderr(StringIO()) as stderr:
            self.assertEqual(preflight.main(arguments), 2, stderr.getvalue())
        report = json.loads(stdout.getvalue())
        self.assertEqual(report, wallet.read_json(output))
        self.assertEqual(report["verification_time_source"], "explicit")
        self.assertEqual(report["verdict"], "BLOCKED")


if __name__ == "__main__":
    unittest.main()
