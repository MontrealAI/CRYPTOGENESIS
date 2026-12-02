"""Run the valueless coordinator through genuine OpenSSH on one test host."""

from contextlib import ExitStack
import getpass
import json
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from cryptogenesis import archive, governance, multihost
from cryptogenesis.ledger import make_policy
from cryptogenesis.network import Coordinator, request
from cryptogenesis.node import NodeError
from cryptogenesis.operations import transfer
from cryptogenesis.wallet import load_wallet, new_keys, read_json, save_wallet, write_json


def _free_ports(count):
    with ExitStack() as stack:
        sockets = [stack.enter_context(socket.socket()) for _ in range(count)]
        for connection in sockets:
            connection.bind(("127.0.0.1", 0))
        return [item.getsockname()[1] for item in sockets]


def _keys(path):
    subprocess.run(("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(path)),
                   check=True, capture_output=True)
    return " ".join(path.with_suffix(".pub").read_text(encoding="ascii").split()[:2])


def _wait(poll, process):
    end = time.monotonic() + 10
    while time.monotonic() < end:
        if process.poll() is not None:
            raise RuntimeError("test server exited before becoming available")
        try:
            if poll():
                return
        except (OSError, ValueError):
            pass
        time.sleep(0.1)
    raise RuntimeError("test server did not become available")


def _sshd_health(port):
    with socket.create_connection(("127.0.0.1", port), timeout=1) as connection:
        return connection.recv(128).startswith(b"SSH-")


class SSHDispatchTests(unittest.TestCase):
    def test_incomplete_remote_configuration_never_dispatches_direct_http(self):
        with tempfile.TemporaryDirectory(prefix="cg-ssh-dispatch-") as name:
            root = Path(name)
            controller = object.__new__(Coordinator)
            controller.root = root
            for marker in ("ssh-peers.json", "ceremony.json"):
                with self.subTest(marker=marker):
                    path = root / marker
                    write_json(path, {})
                    try:
                        with patch("cryptogenesis.network.request") as untrusted_direct:
                            with self.assertRaisesRegex(NodeError, "no active authenticated validator SSH session"):
                                controller._request("http://127.0.0.1:8761", "/state")
                            untrusted_direct.assert_not_called()
                    finally:
                        path.unlink()


class SSHDeploymentTest(unittest.TestCase):
    def setUp(self):
        self.sshd = shutil.which("sshd")
        if not all((self.sshd, shutil.which("ssh"), shutil.which("ssh-keygen"))):
            self.skipTest("OpenSSH client, server and keygen are required for the real transport experiment")

    def _network(self, count, root, stack):
        user = getpass.getuser()
        identity = root / "coordinator-key"
        standby_identity = root / "standby-key"
        identities = (_keys(identity), _keys(standby_identity))
        coordinator = root / "coordinator"
        standby = root / "standby"
        role_ports = _free_ports(count * 2)
        roles = [f"validator-{index + 1}" for index in range(count)]
        registrations, controls, peers = [], [], {}
        for index, role in enumerate(roles):
            directory = root / role
            rpc_port = role_ports[index]
            multihost.prepare_validator(directory, role, rpc_port)
            registrations.append(directory / "registration.json")
            controls.append(directory / "control.json")
            peers[role] = {"host": "127.0.0.1", "ssh_port": role_ports[index + count],
                           "rpc_port": rpc_port, "user": user,
                           "host_key": _keys(directory / "ssh-host")}
        ceremony = multihost.assemble(coordinator, registrations, name=f"Valueless loopback {count}", alice_balance=75)
        manifest = root / "peers.json"
        document = {"schema": multihost.PEERS_SCHEMA, "chain_id": ceremony["chain_id"], "peers": peers}
        write_json(manifest, document)
        multihost.configure(coordinator, manifest, controls)
        standby.mkdir(mode=0o700)
        for name in ("genesis.json", "ceremony.json"):
            write_json(standby / name, read_json(coordinator / name))
        multihost.configure(standby, manifest, controls)
        daemons, validators = {}, {}
        for role in roles:
            directory = root / role
            peer = peers[role]
            multihost.install(directory, coordinator / "genesis.json", ceremony["chain_id"])
            config = directory / "sshd_config"
            authorized = directory / "authorized_keys"
            authorized.write_text(
                "".join(f'restrict,port-forwarding,permitopen="127.0.0.1:{peer["rpc_port"]}" {key}\n'
                        for key in identities),
                encoding="ascii",
            )
            config.write_text(
                f"ListenAddress 127.0.0.1\nPort {peer['ssh_port']}\n"
                f"HostKey {directory / 'ssh-host'}\nPidFile {directory / 'sshd.pid'}\n"
                f"AuthorizedKeysFile {authorized}\nAllowUsers {user}\n"
                "UsePAM no\nStrictModes no\nPasswordAuthentication no\n"
                "KbdInteractiveAuthentication no\nPermitRootLogin prohibit-password\n"
                "AllowTcpForwarding local\nMaxSessions 0\n",
                encoding="ascii",
            )
            check = subprocess.run((self.sshd, "-t", "-f", str(config)), capture_output=True, text=True)
            if check.returncode != 0:
                if "privilege separation directory" in check.stderr:
                    self.skipTest("OpenSSH privilege separation directory is unavailable")
                self.fail(f"local SSH server configuration failed: {check.stderr.strip()}")
            daemons[role] = self._start_sshd(config, peer["ssh_port"], stack)
            validator = subprocess.Popen((sys.executable, "-m", "cryptogenesis.multihost", "serve",
                                          "--directory", str(directory)),
                                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            stack.callback(multihost._stop, validator)
            _wait(lambda: request(f"http://127.0.0.1:{peer['rpc_port']}", "/state")["validator"] == role,
                  validator)
            validators[role] = validator
        return coordinator, identity, standby, standby_identity, roles, document, daemons, validators

    def _start_sshd(self, config, port, stack):
        daemon = subprocess.Popen((self.sshd, "-D", "-e", "-f", str(config)),
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        stack.callback(multihost._stop, daemon)
        _wait(lambda: _sshd_health(port), daemon)
        return daemon

    def _qualify(self, count):
        with ExitStack() as stack:
            root = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="cg-ssh-demo-")))
            (coordinator, identity, standby, standby_identity,
             roles, document, daemons, validators) = self._network(count, root, stack)
            controller = Coordinator(coordinator)
            allowed_down = count - controller.quorum
            self.assertEqual(controller.quorum, 3 if count == 4 else 5)
            with (multihost.TunnelNetwork(coordinator, identity),
                  multihost.TunnelNetwork(standby, standby_identity)):
                result = transfer(coordinator, "alice", "bob", 9)
                self.assertTrue(result["delivery_complete"])
                self.assertEqual(len(result["certificate_validators"]), count)
                self.assertFalse((coordinator / "wallets" / f"{roles[0]}.wallet.json").exists())
                for role in roles[:allowed_down]:
                    multihost._stop(daemons[role])
                result = transfer(coordinator, "alice", "bob", 11)
                self.assertEqual(len(result["certificate_validators"]), controller.quorum)
                multihost._stop(daemons[roles[allowed_down]])
                required = "three" if count == 4 else "5"
                with self.assertRaisesRegex(NodeError, f"fewer than {required} valid validator votes"):
                    transfer(coordinator, "alice", "bob", 8)
                self.assertEqual(controller.snapshot()[0].height, 2)
                waiting = self._continue(standby)
                self.assertEqual(waiting.returncode, 2, waiting.stderr)
                self.assertEqual(json.loads(waiting.stdout)["status"], "waiting_for_quorum")

            with self.assertRaisesRegex(NodeError, "no reachable node"):
                # The fixture still has direct TCP listeners. Without a
                # verified session the coordinator must not fall back to them.
                controller.snapshot()

            last_stopped = roles[allowed_down]
            self._start_sshd(root / last_stopped / "sshd_config", document["peers"][last_stopped]["ssh_port"], stack)
            proposal, = (coordinator / "pending").glob("3-*.json")
            retained = read_json(proposal)
            self.assertFalse((standby / "pending").exists())
            self.assertFalse((standby / "wallets").exists())
            with multihost.TunnelNetwork(standby, standby_identity, allow_quorum_start=True) as secondary:
                self.assertEqual(len(secondary.verified_roles), controller.quorum)
                step = self._continue(standby)
                self.assertEqual(step.returncode, 0, step.stderr)
                result = json.loads(step.stdout)
                self.assertEqual(result["status"], "continued")
                self.assertEqual(result["height"], 3)
                self.assertEqual(len(result["committed_nodes"]), controller.quorum)
                self.assertEqual(Coordinator(standby).snapshot()[1][-1]["body"], retained)
                for role in roles[:allowed_down]:
                    self._start_sshd(root / role / "sshd_config", document["peers"][role]["ssh_port"], stack)
                step = self._continue(standby)
                self.assertEqual(step.returncode, 0, step.stderr)
                synced = json.loads(step.stdout)
                self.assertEqual(synced["status"], "idle")
                self.assertEqual(len(synced["synchronized_peers"]), count)
            with multihost.TunnelNetwork(coordinator, identity):
                ledger, _ = controller.snapshot()
                self.assertEqual(ledger.height, 3)
                self.assertEqual(ledger.state["accounts"]["bob"]["balance"], 28)
                self.assertEqual(ledger.state["accounts"]["alice"]["balance"], 47)
                if count == 4:
                    self._retire_and_rotate(root, controller, ledger, roles, validators, document, stack)
                path = root / "verified-chain.jsonl"
                receipt = multihost.snapshot(coordinator, path)
                checked = archive.verify_archive(path, expected_chain_id=receipt["chain_id"],
                                                 expected_tip=receipt["tip"])
                self.assertEqual(checked.height, 6 if count == 4 else 3)

            if count == 4:
                document["peers"][roles[0]]["host_key"] = _keys(root / "unrelated-host-key")
                write_json(coordinator / "ssh-peers.json", document, replace=True)
                with self.assertRaisesRegex(NodeError, "pinned host authentication failed"):
                    with multihost.TunnelNetwork(coordinator, identity):
                        self.fail("a different host identity was accepted")
                self.assertFalse((coordinator / "ssh-session.json").exists())

    def _continue(self, directory):
        return subprocess.run((sys.executable, "-m", "cryptogenesis.continuation", "--directory", str(directory)),
                              capture_output=True, text=True, timeout=90)

    def _retire_and_rotate(self, root, coordinator, ledger, roles, validators, document, stack):
        surviving_algorithms = ("ml-dsa-65", "slh-dsa-sha2-128f")

        def detached(chain, request, request_id, role, source, algorithm, purpose):
            family = source.with_name(f"{source.stem}.{algorithm}.json")
            if not family.exists():
                key = load_wallet(source, chain.crypto)[algorithm]
                save_wallet(family, {algorithm: key})
            return governance.sign_request(chain, request, request_id, family, role,
                                           algorithm, purpose=purpose)

        def authorize(chain, operation, payload, proof_wallet=None):
            request = governance.prepare_request(chain, operation, payload)
            request_id = governance.inspect_request(chain, request)["request_id"]
            signed = [detached(chain, request, request_id, role,
                               root / role / "wallets" / f"{role}.wallet.json", algorithm, "approve")
                      for role in roles[:3] for algorithm in surviving_algorithms]
            if proof_wallet is not None:
                signed.extend(detached(chain, request, request_id, roles[0], proof_wallet, algorithm, "proof")
                              for algorithm in surviving_algorithms)
            return governance.combine_fragments(chain, request, request_id, signed)

        receipt = coordinator.submit(authorize(ledger, "retire_family", {"family": "elliptic-curve"}))
        self.assertTrue(receipt["delivery_complete"])
        ledger, _ = coordinator.snapshot()
        self.assertEqual(ledger.state["retired_families"], ["elliptic-curve"])
        role = roles[0]
        directory = root / role
        old_wallet = directory / "wallets" / f"{role}.wallet.json"
        old_bytes = old_wallet.read_bytes()
        next_wallet = directory / "wallets" / f"{role}.v2.wallet.json"
        keys = new_keys(ledger.crypto, surviving_algorithms)
        save_wallet(next_wallet, keys)
        policy = make_policy(keys.values(), version=2)
        rotation = authorize(ledger, "rotate_validator", {"validator": role, "policy": policy}, next_wallet)
        self.assertTrue(coordinator.submit(rotation)["delivery_complete"])

        # Restart with the durable certified ledger and retained versioned
        # wallet. The role operator never promoted a primary wallet file.
        multihost._stop(validators[role])
        validator = subprocess.Popen((sys.executable, "-m", "cryptogenesis.multihost", "serve",
                                      "--directory", str(directory)),
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        stack.callback(multihost._stop, validator)
        port = document["peers"][role]["rpc_port"]
        _wait(lambda: request(f"http://127.0.0.1:{port}", "/state")["height"] == 5, validator)
        receipt = transfer(coordinator.root, "alice", "bob", 1)
        self.assertTrue(receipt["delivery_complete"])
        self.assertIn(role, receipt["certificate_validators"])
        self.assertEqual(old_wallet.read_bytes(), old_bytes)
        self.assertEqual(coordinator.snapshot()[0].state["validators"][role], policy)

    def test_four_validators_over_pinned_ssh(self):
        self._qualify(4)

    def test_seven_validators_over_pinned_ssh(self):
        self._qualify(7)
