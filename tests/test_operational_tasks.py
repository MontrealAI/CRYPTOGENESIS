"""Exercise governed worker replacement while real native TEST processes settle a Job."""

import base64
from contextlib import closing
from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import time
import unittest

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import digest
from cryptogenesis.crypto import SIGNATURE_CONTEXT
from cryptogenesis.peer_tls import certificate_pin
from qualification import component_operator, operational_tasks as tasks
from qualification.component_consensus import ComponentCrypto
from qualification.component_topology import FORMAT
from qualification.consensus_domain_lab import intent, state
from qualification.consensus_scale_ramp import checkpoint
from qualification.live_admission import submit
from qualification.peer_tls_fixture import OBSERVER
from qualification.remote_component_consensus import RemoteComponentNetwork
from qualification.unified_rules import StandardNativeLedger
from sovereign_compute import batch_campaign as jobs


def statement(task, head, action, payload):
    return {"schema": tasks.EVENT, "task_pin": task.pin, "previous": head,
            "issued_at": int(time()), "action": action, "payload": payload}


def approvals(task, selected, request):
    return {role: wallet.sign_message(task.crypto, keys, tasks.message(request))
            for role, keys in selected.items()}


def config_for(crypto, chain, *workers):
    coordinators = tuple(f"coordinator-{i}" for i in range(4))
    keys = {name: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for name in (*coordinators, *workers)}

    def policies(names):
        return {name: {algorithm: key.public_key for algorithm, key in keys[name].items()} for name in names}

    config = {"schema": tasks.CONFIG, "task": "funded-test-checkpoint", "capability": tasks.CAPABILITY,
              "checkpoint": checkpoint(chain), "coordinators": policies(coordinators), "workers": policies(workers)}
    return tasks.Task(config, digest(tasks.CONFIG, config)), keys


def alternate_event(root, request, keys, env):
    """Assemble and sign with jq and OpenSSL, independently of the Python task adapter."""
    request_file = root / "request.json"
    wallet.write_json(request_file, request)
    wire = subprocess.check_output(["jq", "-cSj", ".", request_file], env=env, timeout=10)
    transcript = root / "transcript.bin"
    transcript.write_bytes(b"SOVEREIGN/operational-task-event/v1\x00" + wire)
    signatures = {}
    for algorithm, key in keys.items():
        private = root / (algorithm + ".pem")
        private.touch(mode=0o600)
        private.write_bytes(key.private_pem)
        raw = subprocess.check_output(
            ["openssl", "pkeyutl", "-sign", "-rawin", "-inkey", private, "-in", transcript,
             "-pkeyopt", "context-string:" + SIGNATURE_CONTEXT], env=env, timeout=15)
        private.unlink()
        signatures[algorithm] = base64.b64encode(raw).decode("ascii")
    return {"statement": request, "approvals": {"replacement": signatures}}


@unittest.skipUnless(shutil.which("jq") and os.name == "posix", "requires POSIX, jq and OpenSSL 3.5+")
class OperationalContinuity(unittest.TestCase):
    def test_live_job_and_governed_recovery(self):
        libcrypto = Path(os.getenv("SOVEREIGN_TEST_LIBCRYPTO", "/lib/x86_64-linux-gnu/libcrypto.so.3"))
        if not libcrypto.is_file():
            self.skipTest("provide SOVEREIGN_TEST_LIBCRYPTO for live component peers")
        crypto, seats, keys, genesis = jobs.material(ComponentCrypto(libcrypto))
        genesis.update(validator_capacity=ledger.COMPONENT_TEST_PROFILE,
                       native_asset={"symbol": "TEST", "decimals": 0},
                       native_compute={"profile": jobs.native.PROFILE, "base_fee": 3, "fuel_price": 1})
        initial = StandardNativeLedger(genesis, crypto)
        with TemporaryDirectory() as tmp, RemoteComponentNetwork(
                Path(tmp) / "peers", initial, {role: keys[role] for role in seats},
                memory_library=libcrypto, governed=True, coalesced_poll=True) as network:
            root = Path(tmp)
            network.start(seats)
            heights = []

            def certify(phase, online):
                envelope = intent(network.ledger, keys, phase)
                self.assertTrue(submit(network.root / online[0], envelope, standard=True)["accepted"])
                height = network.ledger.height + 1
                seal = network.collect(height, online)
                self.assertEqual(seal["native_block"]["body"]["transactions"], [envelope])
                heights.append(height)

            certify(jobs.PHASES[0], seats)
            funded = state(network.ledger)
            self.assertGreater(funded["escrow"], 0)
            task, task_keys = config_for(crypto, network.ledger, "original", "replacement")
            coordinators = {name: task_keys[name] for name in list(task.coordinators)[:3]}

            # Run both worker implementations with a fresh HOME and no inherited
            # provider credentials. The successor has only its own task keys.
            portable = root / "portable"
            portable.mkdir()
            env = {"HOME": str(portable), "PATH": os.defpath,
                   "PYTHONPATH": str(Path(__file__).resolve().parents[1])}
            config = portable / "config.json"
            wallet.write_json(config, task.config)
            cli = [sys.executable, "-m", "qualification.operational_tasks", "--config", str(config),
                   "--config-pin", task.pin]
            journal = root / "primary.db"
            tasks.initialize(journal)
            assign = statement(task, task.pin, "assign", {"worker": "original", "expires_at": int(time()) + 120})
            with closing(tasks.database(journal, write=True)) as db:
                with self.assertRaisesRegex(ledger.LedgerError, "threshold"):
                    tasks.submit(db, task, task.pin,
                                 {"statement": assign, "approvals": approvals(task, {}, assign)}, None)
                assigned, _ = tasks.submit(db, task, task.pin,
                                          {"statement": assign, "approvals": approvals(task, coordinators, assign)}, None)
            pulse = statement(task, assigned.head, "heartbeat", {"lease": assigned.lease})
            original_event = portable / "heartbeat.json"
            wallet.write_json(original_event, {"statement": pulse,
                              "approvals": approvals(task, {"original": task_keys["original"]}, pulse)})
            command = cli + ["submit", "--journal", str(journal), "--floor", assigned.head,
                             "--event", str(original_event)]
            adapter = "import os, subprocess, sys; subprocess.run(sys.argv[1:], check=True); os.execv('/bin/sleep', ['sleep', '60'])"
            with subprocess.Popen([sys.executable, "-c", adapter, *command], stdout=subprocess.PIPE,
                                  cwd=portable, env=env) as original:
                try:
                    heartbeat = json.loads(original.stdout.readline())
                    self.assertEqual(heartbeat["worker"], "original")
                finally:
                    original.terminate()
                    original.wait(timeout=10)
            self.assertLess(original.returncode, 0)

            successor_journal = portable / "recovered.db"
            backup = json.loads(subprocess.check_output(
                cli + ["snapshot", "--journal", str(journal), "--floor", heartbeat["head"],
                       "--output", str(successor_journal)], cwd=portable, env=env, timeout=20))
            self.assertEqual(backup, heartbeat)
            journal.unlink()
            restored = json.loads(subprocess.check_output(
                cli + ["status", "--journal", str(successor_journal), "--floor", heartbeat["head"]],
                cwd=portable, env=env, timeout=20))
            self.assertEqual(restored, heartbeat)
            with closing(tasks.database(successor_journal, write=True)) as db:
                reassign = statement(task, restored["head"], "assign",
                                     {"worker": "replacement", "expires_at": int(time()) + 180})
                replacement, _ = tasks.submit(db, task, restored["head"],
                                             {"statement": reassign, "approvals": approvals(task, coordinators, reassign)},
                                             None)
                retired = statement(task, replacement.head, "heartbeat", {"lease": assigned.lease})
                with self.assertRaisesRegex(ledger.LedgerError, "current unexpired lease"):
                    tasks.submit(db, task, replacement.head, {"statement": retired,
                                 "approvals": approvals(task, {"original": task_keys["original"]}, retired)}, None)
                self.assertEqual(tasks.replay(db, task, replacement.head), replacement)

            primary = seats[0]
            network.stop(primary)
            online = seats[1:]
            for phase in jobs.PHASES[1:]:
                certify(phase, online)
            settled = state(network.ledger)
            self.assertEqual(settled, {"accounts": funded["accounts"] + funded["escrow"], "escrow": 0,
                                       "job_status": "settled"})

            topology_file = portable / "alternate-topology.json"
            observer = network.transport.credentials[OBSERVER]
            peers = {role: {k: v for k, v in asdict(endpoint).items() if k != "alternate_pins"}
                     for role, endpoint in network.transport.endpoints.items()}
            topology_body = {"format": FORMAT, "chain_id": initial.chain_id, "peers": peers,
                             "observer_pins": [certificate_pin(observer.certificate)]}
            wallet.write_json(topology_file, topology_body)
            topo_pin = sha256(topology_file.read_bytes()).hexdigest()
            first_copy = portable / "removed-topology.json"
            wrong_copy = portable / "wrong-topology.json"
            wallet.write_json(wrong_copy, {**topology_body, "observer_pins": []})
            with self.assertRaisesRegex(ledger.LedgerError, "no available topology"):
                component_operator.bootstrap_topology([first_copy, wrong_copy], topo_pin, initial.chain_id)
            genesis_file = portable / "genesis.json"
            wallet.write_json(genesis_file, genesis)

            def reconstruct(name, pinned):
                pin = portable / (name + "-pin.json")
                output = portable / name
                wallet.write_json(pin, pinned)
                command = [sys.executable, "-m", "qualification.component_operator", "reconstruct",
                           "--genesis", genesis_file, "--chain-id", initial.chain_id,
                           "--topology", first_copy, "--topology", wrong_copy, "--topology", topology_file,
                           "--topology-sha256", topo_pin, "--ca", observer.ca, "--certificate", observer.certificate,
                           "--tls-key", observer.key, "--checkpoint", pin, "--output", output]
                completed = subprocess.run(command, cwd=portable, env=env, capture_output=True, timeout=45)
                return output, completed

            archive, recovered = reconstruct("funded", task.config["checkpoint"])
            self.assertEqual(recovered.returncode, 0, recovered.stderr.decode())
            source = json.loads(recovered.stdout)
            self.assertEqual(sum(source["certificate_sources"].values()), 1)
            self.assertNotIn(primary, source["certificate_sources"])
            final, recovered = reconstruct("settled", checkpoint(network.ledger))
            self.assertEqual(recovered.returncode, 0, recovered.stderr.decode())
            terminal = json.loads(recovered.stdout)
            self.assertEqual(sum(terminal["certificate_sources"].values()), 5)
            self.assertNotIn(primary, terminal["certificate_sources"])
            self.assertTrue((final / "native").is_dir())
            invalid, refused = reconstruct("bad-checkpoint", {**checkpoint(network.ledger), "state_root": initial.tip})
            self.assertNotEqual(refused.returncode, 0)
            self.assertIn(b"differs from the trusted checkpoint", refused.stderr)
            self.assertFalse(invalid.exists())
            self.assertFalse(list(portable.glob("native-bootstrap-*")))

            result = json.loads(subprocess.check_output(cli + ["verify", "--archive", str(archive)],
                                                       cwd=portable, env=env, timeout=25))
            completion = statement(task, replacement.head, "complete",
                                   {"lease": replacement.lease, "result": result["result"]})
            submission = portable / "completion.json"
            wallet.write_json(submission, alternate_event(portable, completion, task_keys["replacement"], env))
            with closing(tasks.database(successor_journal, write=True)) as db:
                with self.assertRaisesRegex(ledger.LedgerError, "readable native archive"):
                    tasks.submit(db, task, replacement.head, wallet.read_json(submission), None)
            complete = json.loads(subprocess.check_output(
                cli + ["submit", "--journal", str(successor_journal), "--floor", replacement.head,
                       "--event", str(submission), "--archive", str(archive)], cwd=portable, env=env, timeout=30))
            self.assertEqual((complete["status"], complete["worker"], complete["result"]),
                             ("complete", "replacement", result["result"]))
            with closing(tasks.database(successor_journal)) as db:
                with self.assertRaisesRegex(ledger.LedgerError, "independently retained head"):
                    tasks.replay(db, task, "0" * 64)

            network.start((primary,))
            restarted = network.status(primary, 5)
            self.assertEqual(restarted["tip"], terminal["checkpoint"]["tip"])

            if receipt := os.getenv("SOVEREIGN_CONTINUITY_RECEIPT"):
                wallet.write_json(Path(receipt), {
                    "schema": "sovereign.operational-continuity-test.v1", "native_test_heights": heights,
                    "task_verified": result, "restored_assignment_head": heartbeat["head"],
                    "successor_completion_head": complete["head"], "terminal": terminal,
                    "escrow_at_interrupt": funded["escrow"], "terminal_economic_state": settled,
                    "original_worker_terminated": True, "original_peer_unavailable_during_recovery": True,
                    "original_journal_removed": True, "separate_worker_adapter": "jq and OpenSSL",
                    "old_lease_refused": True, "bad_checkpoint_left_no_store": True,
                    "restarted_peer_matched_terminal_tip": True, "physical_hosts": 1, "administrative_domains": 1,
                })


if __name__ == "__main__":
    unittest.main()
