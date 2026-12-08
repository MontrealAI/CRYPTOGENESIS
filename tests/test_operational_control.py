"""Exercise successive quorum and endpoint replacements alongside native TEST consensus."""

from base64 import b64encode
from contextlib import ExitStack, closing
from dataclasses import asdict
from hashlib import sha256
import json
import os
from pathlib import Path
import select
import shutil
import socket
from socketserver import BaseRequestHandler, ThreadingTCPServer
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep, time
import unittest

from cryptogenesis import ledger, validator_status, wallet
from cryptogenesis.codec import digest, loads
from cryptogenesis.crypto import SIGNATURE_CONTEXT
from cryptogenesis.peer_tls import certificate_pin
from qualification import operational_control as protocol, operational_sync as sync, operational_tasks as tasks
from qualification import operational_store as store
from qualification.component_consensus import ComponentCrypto
from qualification.resilience import SCHEMA as RESILIENCE_SCHEMA
from qualification.component_topology import FORMAT
from qualification.consensus_domain_lab import intent, state
from qualification.consensus_scale_ramp import checkpoint
from qualification.live_admission import submit
from qualification.peer_tls_fixture import OBSERVER
from qualification.remote_component_consensus import RemoteComponentNetwork
from qualification.unified_rules import StandardNativeLedger
from sovereign_compute import batch_campaign as jobs
from tests.test_operational_tasks import config_for


def clock():
    return int(time())


def spawn(stack, command, **kwargs):
    process = subprocess.Popen(command, **kwargs)

    def close():
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=10)

    stack.callback(close)
    return process


def mirror(stack, directory):
    directory.mkdir()
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    process = spawn(stack, [sys.executable, "-m", "http.server", str(port), "--bind", "127.0.0.1",
                            "--directory", str(directory)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    deadline = monotonic() + 10
    while monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=.1):
                return process, f"http://127.0.0.1:{port}/control.jsonl"
        except OSError:
            if process.poll() is not None:
                break
            sleep(.03)
    raise RuntimeError("TEST mirror failed to start")


class Relay(BaseRequestHandler):
    def handle(self):
        with socket.create_connection(self.server.destination, timeout=3) as remote:
            ends = {self.request: remote, remote: self.request}
            while True:
                ready, _, _ = select.select(tuple(ends), [], [], 3)
                if not ready:
                    return
                for sender in ready:
                    data = sender.recv(65536)
                    if not data:
                        return
                    ends[sender].sendall(data)


def forwarder(stack, destination):
    relay = stack.enter_context(ThreadingTCPServer(("127.0.0.1", 0), Relay))
    relay.daemon_threads = True
    relay.destination = destination
    thread = Thread(target=relay.serve_forever, daemon=True, kwargs={"poll_interval": .03})
    thread.start()
    stack.callback(thread.join, 3)
    stack.callback(relay.shutdown)
    return relay


def external_worker(root, statement, keys, env, *, identity, purpose="worker"):
    request = root / "worker-request.json"
    transcript = root / "worker-transcript.bin"
    wallet.write_json(request, statement)
    encoded = subprocess.check_output(["jq", "-cSj", ".", request], env=env, timeout=10)
    transcript.write_bytes(b"SOVEREIGN/operational-control/v1/" + purpose.encode("ascii") + b"\x00" + encoded)
    signatures = {}
    for algorithm, key in keys.items():
        path = root / (algorithm + ".pem")
        path.touch(mode=0o600)
        path.write_bytes(key.private_pem)
        signature = subprocess.check_output(
            ["openssl", "pkeyutl", "-sign", "-rawin", "-inkey", path, "-in", transcript,
             "-pkeyopt", "context-string:" + SIGNATURE_CONTEXT], env=env, timeout=15)
        path.unlink()
        signatures[algorithm] = b64encode(signature).decode("ascii")
    return {identity: signatures}


@unittest.skipUnless(sys.platform == "linux" and shutil.which("jq"), "requires Linux, jq and OpenSSL 3.5+")
class AbsoluteContinuity(unittest.TestCase):
    def test_successive_control_and_origin_replacement_during_live_consensus(self):
        libcrypto = Path(os.getenv("SOVEREIGN_TEST_LIBCRYPTO", "/lib/x86_64-linux-gnu/libcrypto.so.3"))
        if not libcrypto.is_file():
            self.skipTest("provide SOVEREIGN_TEST_LIBCRYPTO for live native TEST peers")
        crypto, seats, keys, genesis = jobs.material(ComponentCrypto(libcrypto))
        genesis.update(validator_capacity=ledger.COMPONENT_TEST_PROFILE,
                       native_asset={"symbol": "TEST", "decimals": 0},
                       native_compute={"profile": jobs.native.PROFILE, "base_fee": 3, "fuel_price": 1})
        initial = StandardNativeLedger(genesis, crypto)
        with TemporaryDirectory() as tmp, ExitStack() as stack, RemoteComponentNetwork(
                Path(tmp) / "peers", initial, {role: keys[role] for role in seats},
                memory_library=libcrypto, governed=True, coalesced_poll=True) as network:
            root = Path(tmp)
            network.start(seats)

            def certify(phase, online):
                envelope = intent(network.ledger, keys, phase)
                self.assertTrue(submit(network.root / online[0], envelope, standard=True)["accepted"])
                seal = network.collect(network.ledger.height + 1, online)
                self.assertEqual(seal["native_block"]["body"]["transactions"], [envelope])

            certify(jobs.PHASES[0], seats)
            funded = state(network.ledger)
            v1, v1keys = config_for(crypto, network.ledger, "original", "replacement")
            config = {"schema": protocol.CONFIG, "task": v1.config, "domain": "native-test", "lease_seconds": 25}
            pin = digest(protocol.CONFIG, config)
            control = protocol.Control(config, pin)
            config_path = root / "config.json"
            wallet.write_json(config_path, config)

            original_root, alternate_root, successor_root = (root / name for name in ("original", "alternate", "successor"))
            original_server, original_url = mirror(stack, original_root)
            alternate_server, alternate_url = mirror(stack, alternate_root)
            successor_server, successor_url = mirror(stack, successor_root)
            first_location, second_location, third_location = (home / "control.jsonl"
                                                                 for home in (original_root, alternate_root, successor_root))
            for name in ("independent-readback", "isolated-home"):
                (root / name).mkdir()
            source = str(Path(__file__).resolve().parents[1])
            env = {"HOME": str(root / "isolated-home"), "PATH": os.defpath, "PYTHONPATH": source}
            successor_env = {**env, "PYTHONPATH": os.getenv("SOVEREIGN_CONTROL_ADAPTER_PATH", source)}

            def signers(prefix, existing=None):
                policies, holders = {}, {}
                group = existing or {f"{prefix}-{number}": wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
                                     for number in range(4)}
                for role, bundle in group.items():
                    path = root / (role + ".db")
                    protocol.initialize_votes(path, control, role, bundle)
                    holders[role] = (path, bundle)
                    policies[role] = {algorithm: key.public_key for algorithm, key in bundle.items()}
                return policies, holders

            _, first = signers("first", {name: v1keys[name] for name in v1.coordinators})
            second_keys, second = signers("successor")
            third_keys, third = signers("third")

            def approvals(view, statement, group, purpose="current", worker=None, archive=None):
                result = {}
                for role, (path, bundle) in tuple(group.items())[:3]:
                    with closing(tasks.database(path, write=True)) as db:
                        result[role] = control.reserve_vote(db, view, statement, worker or {}, purpose, role,
                                                            bundle, now=clock(), archive=archive)
                return result

            def event(view, statement, group, *, incoming=None, worker=None, archive=None):
                return {"statement": statement, "current": approvals(view, statement, group, worker=worker, archive=archive),
                        "worker": worker or {}, "incoming": approvals(view, statement, incoming, "incoming") if incoming else {}}

            def apply(location, view, statement, group, **opts):
                item = event(view, statement, group, **opts)
                successor, appended = sync.commit(control, location, view.head, item, clock())
                self.assertTrue(appended)
                return successor, item

            observer = network.transport.credentials[OBSERVER]
            endpoint = network.transport.endpoints[seats[1]]
            old_route = forwarder(stack, (endpoint.address, endpoint.port))
            new_route = forwarder(stack, (endpoint.address, endpoint.port))
            peers = {role: {key: value for key, value in asdict(peer).items() if key != "alternate_pins"}
                     for role, peer in network.transport.endpoints.items()}
            peers[seats[1]]["port"] = old_route.server_address[1]
            topology = root / "pinned-topology.json"
            wallet.write_json(topology, {"format": FORMAT, "chain_id": initial.chain_id, "peers": peers,
                                         "observer_pins": [certificate_pin(observer.certificate)]})

            def service_catalog(origin, port):
                def record(kind, locator):
                    return {"kind": kind, "domain": control.domain, "locator": locator}
                return {"bootstrap": record("journal", origin),
                        seats[1]: record("validator", {**peers[seats[1]], "port": port}),
                        "verifier": record("capability", tasks.CAPABILITY),
                        "independent-observer": record("observer", "standalone-native-readback"),
                        "governed-worker": record("operator", "scoped-test-verification"),
                        "test-domain": record("domain", initial.chain_id),
                        "offline-distribution": record("mirror", "preinstalled-source-fixture")}

            first_catalog = service_catalog(alternate_url, old_route.server_address[1])
            start = control.initial
            publish = control.proposal(start, "publish", {"catalog": first_catalog, "valid_until": clock() + 600}, clock())
            published, published_event = apply(first_location, start, publish, first)
            conflicting = control.proposal(start, "publish", {"catalog": {}, "valid_until": clock() + 600}, clock())
            role, (vote_path, bundle) = next(iter(first.items()))
            with closing(tasks.database(vote_path, write=True)) as db:
                with self.assertRaisesRegex(ledger.LedgerError, "reserved a different child"):
                    control.reserve_vote(db, start, conflicting, {}, "current", role, bundle, now=clock())
            self.assertFalse(sync.commit(control, first_location, start.head, published_event, clock())[1])
            assigned, _ = apply(first_location, published, control.schedule(published, clock()), first)
            self.assertEqual(assigned.worker, "original")
            self.assertIsNone(control.schedule(assigned, assigned.lease_until - 1))
            self.assertEqual(control.schedule(assigned, assigned.lease_until)["payload"]["worker"], "replacement")
            stale_data = first_location.read_bytes()
            sync.write_bundle(second_location, stale_data)

            # The adapter verifies its authorization in a separate process and
            # retains no private conversation or coordinator database.
            adapter_cli = [sys.executable, "-m", "qualification.operational_sync", "--config", str(config_path),
                           "--pin", pin, "--journal", str(first_location), "--floor", assigned.head, "status"]
            loop = "import os,subprocess,sys; subprocess.run(sys.argv[1:], check=True); os.execv('/bin/sleep',['sleep','60'])"
            adapter = spawn(stack, [sys.executable, "-c", loop, *adapter_cli], env=env, stdout=subprocess.PIPE)
            with adapter.stdout as stdout:
                self.assertEqual(json.loads(stdout.readline())["worker"], "original")
            adapter.terminate()
            adapter.wait(timeout=10)
            self.assertLess(adapter.returncode, 0)
            original_server.terminate()
            original_server.wait(timeout=10)
            first_location.unlink()
            network.stop(seats[0])

            recovered = root / "recovered.jsonl"
            observed, origins = sync.recover(control, recovered, assigned.head, [original_url, alternate_url], clock())
            self.assertEqual((observed.head, origins), (assigned.head, [alternate_url]))
            progressed = []
            for phase in jobs.PHASES[1:]:
                certify(phase, seats[1:])
                progressed.append(checkpoint(network.ledger))
            self.assertEqual(state(network.ledger), {"accounts": funded["accounts"] + funded["escrow"],
                                                     "escrow": 0, "job_status": "settled"})
            while clock() < observed.lease_until:
                sleep(.1)
            reassigned, _ = apply(second_location, observed, control.schedule(observed, clock()), first)
            self.assertEqual(reassigned.worker, "replacement")

            next_catalog = service_catalog(successor_url, new_route.server_address[1])
            rotation = control.proposal(reassigned, "rotate", {"coordinators": second_keys, "workers": ["replacement"],
                                        "catalog": next_catalog, "valid_until": clock() + 600}, clock())
            rotation_entry = event(reassigned, rotation, first, incoming=second)
            with self.assertRaisesRegex(ledger.LedgerError, "incoming signatures lack"):
                sync.commit(control, second_location, observed.head, {**rotation_entry, "incoming": {}}, clock())
            rotated, _ = sync.commit(control, second_location, observed.head, rotation_entry, clock())
            self.assertIsNone(rotated.lease)
            sync.write_bundle(third_location, second_location.read_bytes())
            alternate_server.terminate()
            alternate_server.wait(timeout=10)
            second_location.unlink()
            old_route.shutdown()
            old_route.server_close()

            successor, origins = sync.recover(control, recovered, rotated.head, [original_url, successor_url], clock())
            self.assertEqual((successor.head, successor.epoch, origins), (rotated.head, 1, [successor_url]))
            proposal = control.schedule(successor, clock())
            retired = {name: wallet.sign_message(crypto, bundle, protocol.transcript(proposal, "current"))
                       for name, (_, bundle) in tuple(first.items())[:3]}
            with self.assertRaisesRegex(ledger.LedgerError, "current signatures lack"):
                sync.commit(control, third_location, rotated.head,
                            {"statement": proposal, "current": retired, "incoming": {}, "worker": {}}, clock())
            old_assignment, _ = apply(third_location, successor, proposal, second)
            self.assertEqual((old_assignment.worker, old_assignment.active_workers), ("replacement", ("replacement",)))

            # Enroll a worker whose key pair did not exist when the pinned configuration was written.
            newcomer = "portable-worker"
            newcomer_keys = wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
            newcomer_policy = {name: key.public_key for name, key in newcomer_keys.items()}
            self.assertNotIn(newcomer, v1.config["workers"])
            worker_policy = {newcomer: newcomer_policy}
            proposed_workers = root / "proposed-workers.json"
            wallet.write_json(proposed_workers, worker_policy)
            coordinator_cli = [sys.executable, "-m", "qualification.operational_sync", "--config", str(config_path),
                               "--pin", pin, "--journal", str(third_location), "--floor", old_assignment.head]
            enrollment = json.loads(subprocess.check_output(
                [*coordinator_cli, "propose-workers", "--workers", str(proposed_workers)],
                cwd=root / "independent-readback", env=successor_env, timeout=20))
            role, (vote_path, bundle) = next(iter(second.items()))
            with closing(tasks.database(vote_path, write=True)) as db:
                with self.assertRaisesRegex(ledger.LedgerError, "worker-possession signatures lack"):
                    control.reserve_vote(db, old_assignment, enrollment, {}, "current", role, bundle, now=clock())
            adapter_root = root / "enrollment-adapter"
            adapter_root.mkdir()
            proof = external_worker(adapter_root, enrollment, newcomer_keys, successor_env,
                                    identity=newcomer, purpose="worker-possession")
            enrolled, _ = apply(third_location, old_assignment, enrollment, second, worker=proof)
            self.assertIsNone(enrolled.lease)
            self.assertEqual(enrolled.active_workers, (newcomer,))
            retired_policy = {newcomer: v1.config["workers"]["replacement"]}
            stale_enrollment = control.proposal(enrolled, "replace-workers", {"workers": retired_policy}, clock())
            with self.assertRaisesRegex(ledger.LedgerError, "valid and unused"):
                control.preview(enrolled, stale_enrollment, clock())
            old_backup = root / "old-backup"
            stale_server, stale_url = mirror(stack, old_backup)
            sync.write_bundle(old_backup / "control.jsonl", stale_data)
            with self.assertRaisesRegex(ledger.LedgerError, "no reachable authenticated mirror"):
                sync.recover(control, root / "refused.jsonl", enrolled.head, [original_url, stale_url], clock())
            self.assertFalse((root / "refused.jsonl").exists())

            native = root / "native"
            genesis_file, checkpoint_file = root / "genesis.json", root / "checkpoint.json"
            wallet.write_json(genesis_file, genesis)
            wallet.write_json(checkpoint_file, checkpoint(network.ledger))
            readback = subprocess.check_output(
                [sys.executable, "-m", "qualification.component_operator", "reconstruct",
                 "--genesis", genesis_file, "--chain-id", initial.chain_id,
                 "--topology", topology, "--topology-sha256", sha256(topology.read_bytes()).hexdigest(),
                 "--ca", observer.ca, "--certificate", observer.certificate, "--tls-key", observer.key,
                 "--checkpoint", checkpoint_file, "--output", native, "--control-config", config_path,
                 "--control-pin", pin, "--control-journal", third_location, "--control-floor", enrolled.head],
                cwd=root / "independent-readback", env=successor_env, timeout=40)
            restored = json.loads(readback)
            self.assertEqual(restored["certificate_sources"], {seats[1]: 5})
            self.assertEqual(restored["operational_control_head"], enrolled.head)
            test_result = control.verify_archive(enrolled, native)["result"]
            resumed, _ = apply(third_location, enrolled, control.schedule(enrolled, clock()), second)
            self.assertEqual(resumed.worker, newcomer)
            expired = control.proposal(resumed, "complete", {"lease": old_assignment.lease, "result": test_result}, clock())
            with self.assertRaisesRegex(ledger.LedgerError, "current unexpired lease"):
                control.preview(resumed, expired, clock())
            done = control.proposal(resumed, "complete", {"lease": resumed.lease, "result": test_result}, clock())
            with self.assertRaisesRegex(ledger.LedgerError, "currently assigned worker"):
                control.prove_worker(resumed, done, "replacement", v1keys["replacement"], clock(), archive=native)
            reference_proof = control.prove_worker(resumed, done, newcomer, newcomer_keys, clock(), archive=native)
            self.assertEqual(set(reference_proof), {newcomer})
            worker = external_worker(root, done, newcomer_keys, successor_env, identity=newcomer)
            completed, saved = apply(third_location, resumed, done, second, worker=worker, archive=native)
            self.assertEqual(sync.commit(control, third_location, resumed.head, saved, clock()), (completed, False))
            next_change = control.proposal(completed, "rotate", {"coordinators": third_keys, "workers": [newcomer],
                                          "catalog": next_catalog, "valid_until": clock() + 600}, clock())
            final, _ = apply(third_location, completed, next_change, second, incoming=third)
            self.assertEqual((final.epoch, final.result), (2, test_result))
            copy, origins = sync.recover(control, recovered, final.head, [original_url, successor_url], clock())
            self.assertEqual((copy.head, origins), (final.head, [successor_url]))
            self.assertIsNone(control.schedule(copy, clock()))

            portable = root / "control.recovery"
            older = root / "older.recovery"
            sync.export_recovery(control, recovered, final.head, portable, clock())
            sync.export_recovery(control, old_backup / "control.jsonl", observed.head, older, clock())
            for server in (stale_server, successor_server):
                server.terminate()
                server.wait(timeout=10)
            recovered.unlink()
            config_path.unlink()
            offline = root / "independent-readback" / "offline-control.jsonl"
            cli = [sys.executable, "-m", "qualification.operational_sync", "--bootstrap", str(portable),
                   "--pin", pin, "--journal", str(offline), "--floor", final.head]
            readback = subprocess.check_output([*cli, "restore-recovery"], cwd=offline.parent,
                                               env=successor_env, timeout=20)
            offline_state = json.loads(readback)
            self.assertEqual((offline_state["head"], offline_state["result"], offline_state["eligible_workers"]),
                             (final.head, test_result, [newcomer]))
            offline_data = offline.read_bytes()
            ref_control, data, view, _ = sync.load_recovery(portable, pin, clock())
            self.assertEqual(data, offline_data)
            self.assertEqual(ref_control.verify_archive(view, native)["result"], test_result)
            with self.assertRaisesRegex(ledger.LedgerError, "retained floor"):
                sync.restore_recovery(older, pin, offline, final.head, clock())
            self.assertEqual(sync.restore_recovery(older, pin, offline, observed.head, clock()).head, final.head)
            tampered = root / "tampered.recovery"
            tampered.write_bytes(portable.read_bytes()[:-1])
            with self.assertRaisesRegex(ledger.LedgerError, "journal inventory"):
                sync.load_recovery(tampered, pin, clock())
            self.assertEqual(offline.read_bytes(), offline_data)
            views = {}
            for language, heading in (("en", "Certified completion"), ("fr", "Achèvement certifié")):
                page = subprocess.check_output([*cli, "status", "--format", "html", "--lang", language],
                                               cwd=offline.parent, env=successor_env, text=True, timeout=20)
                self.assertIn(heading, page)
                self.assertIn(final.head, page)
                views[language] = page

            docs = Path(source) / "docs"
            risk_register = docs / "sovereign-resilience-register.json"
            resilience_options = ["--resilience-register", str(risk_register), "--continuity-dependencies",
                                  str(docs / "sovereign-continuity-dependencies.json"), "--resilience-pin",
                                  digest(RESILIENCE_SCHEMA, loads(risk_register.read_bytes()))]
            assessment = json.loads(subprocess.check_output([*cli, "status", *resilience_options],
                                                             cwd=offline.parent, env=env, timeout=20))
            self.assertEqual(assessment["head"], final.head)
            self.assertIsNone(assessment["resilience"]["observations"]["live-health"])
            self.assertIsNone(assessment["resilience"]["operating_mode"])
            for language in ("en", "fr"):
                page = subprocess.check_output([*cli, "status", *resilience_options, "--format", "html",
                                                "--lang", language], cwd=offline.parent, env=env, text=True, timeout=20)
                self.assertIn(final.head, page)
                self.assertIn("SOVEREIGN RESILIENCE Ω", page)
                views[f"resilience-{language}"] = page

            network.start((seats[0],))
            self.assertEqual(network.status(seats[0], 5)["tip"], network.ledger.tip)

            # Migrate the original nine certificates and perform two new assignments.
            sustained = root / "sustained.sqlite"
            self.assertEqual(store.initialize(sustained, ref_control, final.head, legacy=offline), final)

            def append(view, request, **opts):
                item = event(view, request, third, **opts)
                with closing(tasks.database(sustained, write=True)) as db:
                    advanced, appended = store.commit(db, control, view.head, item, clock())
                self.assertTrue(appended)
                return advanced

            initial_checkpoint = control.proposal(final, "checkpoint", {"projection": control.projection(final)}, clock())
            continuing = append(final, initial_checkpoint)
            self.assertEqual(continuing.checkpoint_revision, final.revision + 1)
            backup_root = root / "native-backups"
            runs = []
            task_roles = [(newcomer, newcomer_keys)]
            for index, native_target in enumerate((progressed[0], progressed[-1])):
                if index:
                    identity = "local-continuity"
                    local_keys = wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
                    locals_policy = {identity: {name: key.public_key for name, key in local_keys.items()}}
                    roll = control.proposal(continuing, "replace-workers", {"workers": locals_policy}, clock())
                    worker = control.prove_worker(continuing, roll, identity, local_keys, clock())
                    continuing = append(continuing, roll, worker=worker)
                    task_roles.append((identity, local_keys))
                identity, credential = task_roles[-1]
                target_file = root / f"backup-pin-{index}.json"
                wallet.write_json(target_file, native_target)
                cli = [sys.executable, "-m", "qualification.operational_sync", "--bootstrap", str(portable),
                       "--pin", pin, "--store", str(sustained), "--floor", continuing.head]
                request = json.loads(subprocess.check_output(
                    [*cli, "propose-task", "--checkpoint", target_file], cwd=offline.parent, env=successor_env,
                    timeout=20))
                if not index:
                    candidate = {**native_target, "state_root": v1.config["checkpoint"]["state_root"]}
                    wrong = {**request, "payload": {**request["payload"], "checkpoint": candidate}}
                    with self.assertRaisesRegex(ledger.LedgerError, "exact certified checkpoint"):
                        approvals(continuing, wrong, third, archive=native)
                    with self.assertRaisesRegex(ledger.LedgerError, "public archive"):
                        approvals(continuing, request, third)
                continuing = append(continuing, request, archive=native)
                continuing = append(continuing, control.schedule(continuing, clock()))
                self.assertEqual(continuing.worker, identity)
                self.assertIsNotNone(continuing.lease)
                # The adapter verifies the same certified assignment before invoking the keyless native backup.
                backup = json.loads(subprocess.check_output(
                    [*cli, "execute-backup", "--archive", native, "--output", backup_root],
                    cwd=offline.parent, env=successor_env, timeout=20))
                output = backup_root / backup["archive"]
                complete = control.proposal(continuing, "complete", {"lease": continuing.lease,
                                            "result": backup["result"]}, clock())
                if index:
                    with self.assertRaisesRegex(ledger.LedgerError, "currently assigned worker"):
                        control.prove_worker(continuing, complete, newcomer, newcomer_keys, clock(), archive=output)
                    worker = control.prove_worker(continuing, complete, identity, credential, clock(), archive=output)
                else:
                    worker_dir = root / "backup-worker-adapter"
                    worker_dir.mkdir()
                    worker = external_worker(worker_dir, complete, credential, successor_env, identity=identity)
                continuing = append(continuing, complete, worker=worker, archive=output)
                independent = validator_status.verify(output, target_file, seats[1],
                                                      destination=root / f"recovered-native-{index}")
                self.assertEqual(independent["checkpoint"]["state_root"], native_target["state_root"])
                self.assertEqual(continuing.result, backup["result"])
                runs.append({**backup, "worker": identity, "control_head": continuing.head})

            archive = root / "sustained-archive"
            restored_store = root / "recovered-control.sqlite"
            with closing(tasks.database(sustained)) as db:
                manifest = store.export(db, control, final.head, archive)
            self.assertEqual(manifest["head"], continuing.head)
            sustained.unlink()
            restored_cli = [sys.executable, "-m", "qualification.operational_sync", "--bootstrap", str(archive),
                            "--pin", pin, "--store", str(restored_store), "--floor", continuing.head]
            restored = json.loads(subprocess.check_output([*restored_cli, "restore-store"], cwd=offline.parent,
                                                          env=successor_env, timeout=20))
            self.assertEqual((restored["head"], restored["result"]), (continuing.head, runs[-1]["result"]))
            latest_checkpoint = ref_control.checkpoint(continuing)
            for language in ("en", "fr"):
                page = subprocess.check_output([*restored_cli, "status", *resilience_options, "--format", "html",
                                                "--lang", language], cwd=offline.parent,
                                               env=successor_env, text=True, timeout=20)
                self.assertIn(continuing.head, page)
                self.assertIn(latest_checkpoint["tip"], page)
                self.assertIn("SOVEREIGN RESILIENCE Ω", page)
            restored_config = root / "restored-config.json"
            wallet.write_json(restored_config, ref_control.config)
            route_replay = json.loads(subprocess.check_output(
                [sys.executable, "-m", "qualification.component_operator", "reconstruct",
                 "--genesis", genesis_file, "--chain-id", initial.chain_id,
                 "--topology", topology, "--topology-sha256", sha256(topology.read_bytes()).hexdigest(),
                 "--ca", observer.ca, "--certificate", observer.certificate, "--tls-key", observer.key,
                 "--checkpoint", checkpoint_file, "--output", root / "sustained-route-replay",
                 "--control-config", restored_config, "--control-pin", pin,
                 "--control-store", restored_store, "--control-floor", continuing.head],
                cwd=offline.parent, env=successor_env, timeout=40))
            self.assertEqual(route_replay["operational_control_head"], continuing.head)
            if folder := os.getenv("SOVEREIGN_SUSTAINED_EVIDENCE"):
                out = Path(folder)
                out.mkdir(mode=0o700)
                shutil.copytree(archive, out / "control-archive")
                for backup in runs:
                    shutil.copytree(backup_root / backup["archive"], out / backup["archive"])
                for language in ("en", "fr"):
                    page = subprocess.check_output([*restored_cli, "status", "--format", "html", "--lang", language],
                                                   cwd=offline.parent, env=successor_env, text=True, timeout=20)
                    (out / f"continuity-{language}.html").write_text(page, encoding="utf-8")
                wallet.write_json(out / "receipt.json", {
                    "schema": "sovereign.sustained-operational-control-test.v1", "control_pin": pin,
                    "original_head": final.head, "original_revision": final.revision, "restored": restored,
                    "operator_administrations": 1, "native_economic_state": state(network.ledger),
                    "backup_tasks": runs, "discovered_native_recovery": route_replay,
                    "implementation_signers": ["jq and OpenSSL", "Python and OpenSSL"],
                })

            if folder := os.getenv("SOVEREIGN_CONTROL_EVIDENCE"):
                out = Path(folder)
                out.mkdir(mode=0o700)
                wallet.write_json(out / "control-config.json", ref_control.config)
                shutil.copy2(offline, out / "control.jsonl")
                shutil.copy2(portable, out / "control.recovery")
                for name, page in views.items():
                    stem = name if name.startswith("resilience-") else f"continuity-{name}"
                    (out / f"{stem}.html").write_text(page, encoding="utf-8")
                wallet.write_json(out / "resilience-status.json", assessment)
                proof = out / "native"
                proof.mkdir()
                shutil.copy2(native / "genesis.json", proof / "genesis.json")
                shutil.copy2(checkpoint_file, proof / "checkpoint.json")
                shutil.copytree(native / "seals", proof / "seals")
                wallet.write_json(out / "receipt.json", {
                    "schema": "sovereign.operational-control-ceremony.v1", "control_pin": pin,
                    "first_lease": assigned.lease, "recovered_old_head": observed.head, "replacement_lease": resumed.lease,
                    "final_control_head": final.head, "coordinator_epochs": final.epoch + 1,
                    "native_checkpoint": checkpoint(network.ledger), "native_economic_state": state(network.ledger),
                    "funded_archive_checkpoint": v1.config["checkpoint"], "verified_task_result": test_result,
                    "native_alternate_route_readback": restored,
                    "independent_installation_path_used": successor_env["PYTHONPATH"] != source,
                    "shutdowns": ["original-worker-adapter", "two-mirror-processes", "original-mtls-route", "one-validator"],
                    "one_administrator": True, "physical_hosts": 1, "successor_worker_adapter": "jq and OpenSSL",
                    "worker_enrolled_after_initial_pin": newcomer, "offline_recovery_head": offline_state["head"],
                    "retired_quorum_refused": True, "former_lease_refused": True, "completion_retry_appended": False,
                })


if __name__ == "__main__":
    unittest.main()
