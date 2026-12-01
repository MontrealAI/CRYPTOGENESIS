import base64
from contextlib import contextmanager, closing, ExitStack
import errno
from http.client import HTTPConnection
from pathlib import Path
import os
import secrets
import socket
from socketserver import StreamRequestHandler, UnixStreamServer
from struct import pack, unpack
from tempfile import TemporaryDirectory
from threading import Thread
import time
import unittest
from unittest.mock import patch

from cryptogenesis import archive, codec, crypto, custody, detached_signer, economics, genesis_ceremony, governance
from cryptogenesis import history, history_renewal, ledger, network, submission, wallet
from cryptogenesis.node import NodeError
from qualification.native_signer import SCHEMA, load_devices
from qualification.unified_network import StandardCrypto


class MainnetReviewFixture:
    @classmethod
    def setUpClass(cls):
        cls.backend = crypto.OpenSSLCrypto()
        cls.validators = ("v1", "v2", "v3", "v4")
        cls.governors = ("g1", "g2", "g3", "g4")
        names = ("alice", "bob", "treasury", "new", *cls.validators, *cls.governors)
        cls.keys = {name: wallet.new_keys(cls.backend, ledger.PQ_ONLY_ALGORITHMS) for name in names}

    def chain(self):
        def policy(name):
            return ledger.make_policy(self.keys[name].values())
        genesis = ledger.make_genesis(
            {name: {"balance": 100 if name == "alice" else 0, "policy": policy(name)}
             for name in ("alice", "bob", "treasury")},
            {name: policy(name) for name in self.validators},
            pq_only=True, validator_replacement=True,
            native_fees={"collector": "treasury", "transfer": 2, "registration": 5},
            governors={name: policy(name) for name in self.governors},
        )
        return ledger.Ledger(genesis, crypto=self.backend)

    def sign(self, name, message):
        return wallet.sign_message(self.backend, self.keys[name], message)

    def signed_transfer(self, chain, amount):
        body = chain.transaction("transfer", "alice", {"to": "bob", "amount": amount})
        return ledger.envelope(body, self.sign("alice", ledger.tx_message(body)))

    def certify(self, chain, transactions):
        body = chain.prepare_block(transactions)
        block = {"body": body, "certificate": {name: self.sign(name, ledger.block_message(body))
                                                for name in self.validators[:3]}}
        chain.commit(block)
        return block


class MainnetReviewTest(MainnetReviewFixture, unittest.TestCase):
    def test_signed_fees_and_sponsored_registration_conserve_every_unit(self):
        chain = self.chain()
        wrong = chain.transaction("transfer", "alice", {"to": "bob", "amount": 7, "fee": 1})
        with self.assertRaisesRegex(ledger.LedgerError, "signed fee"):
            chain.prepare_block([ledger.envelope(wrong, self.sign("alice", ledger.tx_message(wrong)))])
        new_policy = ledger.make_policy(self.keys["new"].values())
        unbacked = chain.transaction("register", "new", {"policy": new_policy})
        with self.assertRaisesRegex(ledger.LedgerError, "funded sponsor"):
            chain.prepare_block([ledger.envelope(unbacked, self.sign("new", ledger.tx_message(unbacked)))])
        first = self.certify(chain, [self.signed_transfer(chain, 7)])
        request = custody.prepare_request(chain, "sponsor_account", "alice",
                                          {"account": "new", "policy": new_policy, "amount": 23})
        approval = custody.inspect_request(chain, request)["request_id"]
        fragments = []
        for role, purpose in (("alice", "authorize"), ("new", "proof")):
            for algorithm, key in self.keys[role].items():
                args = (chain, request, approval, "account", algorithm, purpose)
                challenge = detached_signer.exchange(*args)
                signature = self.backend.sign(key, base64.b64decode(challenge["message_base64"]))
                response = detached_signer.exchange(*args, signature=signature)
                receipt = self.backend.sign(key, base64.b64decode(response["message_base64"]))
                fragments.append(detached_signer.exchange(*args, signature=signature, receipt=receipt))
                with self.assertRaisesRegex(ValueError, "receipt"):
                    detached_signer.exchange(*args, signature=signature, receipt=signature)
        with self.assertRaises(ValueError):
            custody.combine_fragments(chain, request, approval, fragments[:-1])
        sponsored = custody.combine_fragments(chain, request, approval, fragments)
        second = self.certify(chain, [sponsored])
        balances = {name: record["balance"] for name, record in chain.state["accounts"].items()}
        self.assertEqual(balances, {"alice": 63, "bob": 7, "treasury": 7, "new": 23})
        self.assertEqual(chain.state["accounts"]["new"]["nonce"], 0)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "archive.jsonl"
            archive.write_archive(path, chain.genesis, [first, second])
            self.assertEqual(custody.load_pinned_history(path, chain.chain_id, chain.tip).state, chain.state)
            figures = economics.report(path, chain_id=chain.chain_id, start_tip=ledger.block_id(first["body"]),
                                      end_tip=chain.tip, costs={"v1": 6})
            self.assertEqual(figures["fees_base_units"], {"transfer": "0", "sponsor_account": "5", "total": "5"})
            self.assertEqual(figures["collector"]["end_base_units"], "7")
            self.assertEqual(figures["declared_operator_costs"]["coverage_delta_base_units"], "-1")
            with self.assertRaisesRegex(ValueError, "outside the verified history"):
                economics.report(path, chain_id=chain.chain_id, start_tip="0" * 96 + ":" + "0" * 96, end_tip=chain.tip)

    def test_detached_governors_cannot_finalize_and_validators_cannot_govern(self):
        chain = self.chain()
        replacement = ledger.make_policy(self.keys["new"].values(), version=2)
        request = governance.prepare_request(chain, "rotate_governor", {"governor": "g1", "policy": replacement})
        inspected = governance.inspect_request(chain, request)
        approval = inspected["request_id"]
        body = request["transaction"]
        proof = self.sign("new", ledger.proof_message(body))
        wrong = {name: self.sign(name, ledger.tx_message(body)) for name in self.validators[:3]}
        with self.assertRaisesRegex(ledger.LedgerError, "unknown governor"):
            chain.prepare_block([ledger.envelope(body, proof=proof, approvals=wrong)])
        fragments = []
        for name, member, purpose in [(g, g, "approve") for g in self.governors[:3]] + [("new", "g1", "proof")]:
            for algorithm, key in self.keys[name].items():
                args = (chain, request, approval, "governance", algorithm, purpose)
                challenge = detached_signer.exchange(*args, member=member)
                signature = self.backend.sign(key, base64.b64decode(challenge["message_base64"]))
                response = detached_signer.exchange(*args, member=member, signature=signature)
                receipt = self.backend.sign(key, base64.b64decode(response["message_base64"]))
                fragments.append(detached_signer.exchange(*args, member=member, signature=signature, receipt=receipt))
        transaction = governance.combine_fragments(chain, request, approval, fragments)
        proposal = chain.prepare_block([transaction])
        with self.assertRaisesRegex(ledger.LedgerError, "unknown validator"):
            chain.commit({"body": proposal, "certificate": {
                name: self.sign(name, ledger.block_message(proposal)) for name in self.governors[:3]}})
        self.certify(chain, [transaction])
        self.assertEqual(chain.state["governors"]["g1"], replacement)
        with self.assertRaisesRegex(ValueError, "former governor"):
            governance.prepare_request(chain, "rotate_governor", {
                "governor": "g1", "policy": ledger.make_policy(self.keys["g1"].values(), version=3)})
        with self.assertRaisesRegex(ValueError, "checkpoint witness key"):
            history._check_no_role_overlap(chain.state, {self.keys["g2"]["ml-dsa-65"].public_key})

    def test_opt_in_ceremony_requires_zero_balance_collector_consent(self):
        chain = self.chain()
        candidate = {"schema": "cryptogenesis.genesis-candidate.v1", "chain_id": chain.chain_id,
                     "genesis": chain.genesis, "ports": dict(zip(self.validators, range(8100, 8104)))}
        roles = [("owner", "alice"), *(("validator", name) for name in self.validators),
                 *(("governor", name) for name in self.governors)]
        approvals = [genesis_ceremony.approve(candidate, chain.chain_id, role, name, self.keys[name])
                     for role, name in roles]
        with TemporaryDirectory() as tmp:
            destination = Path(tmp) / "sealed"
            with self.assertRaisesRegex(ValueError, "fee collector"):
                genesis_ceremony.seal(candidate, chain.chain_id, approvals, destination)
            approvals.append(genesis_ceremony.approve(candidate, chain.chain_id, "owner", "treasury",
                                                       self.keys["treasury"]))
            result = genesis_ceremony.seal(candidate, chain.chain_id, approvals, destination)
            self.assertEqual(result["approved_roles"], 10)
            self.assertEqual(result["supply_base_units"], "100")


class NativeSubmissionTest(MainnetReviewFixture, unittest.TestCase):
    def test_exact_queued_envelope_survives_lost_delivery_and_reopen(self):
        chain = self.chain()
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            native, pin_state, path = root / "native", root / "witnessed", root / "archive.jsonl"
            witness_policy, witness_keys = history_renewal._fixture_policy(
                chain.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, self.backend)
            witness_pin = history.policy_digest(witness_policy)
            wallet.write_json(native / "genesis.json", chain.genesis)
            wallet.write_json(native / "control.json", {"schema": 1, "tokens": {
                role: secrets.token_hex(32) for role in self.validators}})
            for role in self.validators:
                wallet.save_wallet(native / "wallets" / f"{role}.wallet.json", self.keys[role])
            with network.LocalNetwork(native) as processes:
                relay = network.Coordinator(native)
                before, blocks = relay.snapshot()
                relay._coordinate(before.prepare_block([]), before, blocks)
                before, blocks = relay.snapshot()
                archive.write_archive(path, before.genesis, blocks)
                now = int(time.time())
                statement = history.create_statement(path, witness_policy, witness_pin, expected_tip=before.tip,
                                                     issued_at=now, valid_until=now + 100, backend=self.backend)
                bundle = history.assemble([
                    history._sign(name, keys, statement, witness_policy, self.backend)
                    for name, keys in list(witness_keys.items())[:witness_policy["witness_threshold"]]])
                history_renewal.bootstrap(pin_state, path, witness_policy, witness_pin, bundle, at_unix=now)
                pool = submission.TransactionPool(root / "pool", chain.chain_id)
                view = submission.WitnessedView(path, pin_state)
                item = self.signed_transfer(before, 7)
                other = self.signed_transfer(before, 8)
                identity = submission.transaction_id(item)
                with submission.AdmissionServer(0, view, pool) as server:
                    thread = Thread(target=server.serve_forever, daemon=True)
                    thread.start()
                    try:
                        def call(method, endpoint, body=None):
                            with closing(HTTPConnection("127.0.0.1", server.server_port, timeout=10)) as client:
                                client.request(method, endpoint, codec.canonical(body) if body else None,
                                               headers={"Content-Type": "application/json"})
                                response = client.getresponse()
                                return response.status, codec.loads(response.read())
                        route = "/v1/transactions"
                        code, receipt = call("POST", route, item)
                        self.assertEqual((code, receipt["id"], receipt["state"]), (202, identity, "queued"))
                        self.assertEqual(call("POST", route, item), (202, receipt))
                        self.assertEqual(call("POST", route, other)[0], 409)
                        processes.stop_validator("v4")
                        processes.stop_validator("v3")
                        with self.assertRaisesRegex(NodeError, "valid validator votes"):
                            pool.drive(relay, pin_state)
                        processes.start_validator("v3")
                        pool = submission.TransactionPool(root / "pool", chain.chain_id)
                        relay = network.Coordinator(native)
                        delivered = pool.drive(relay, pin_state)
                        self.assertEqual(delivered["state"], "delivery-attempted")
                        self.assertEqual(call("GET", f"{route}/{identity}")[1]["state"], "queued")
                        self.assertEqual(pool.drive(relay, pin_state)["state"], "idle")
                        status = call("GET", f"{route}/{identity}")[1]
                        self.assertEqual((status["state"], status["included_height"]), ("certified", 2))
                        current, _ = relay.snapshot()
                        self.assertEqual(current.state["accounts"]["treasury"]["balance"], 2)
                        self.assertEqual(call("GET", "/v1/accounts/bob")[1]["balance"], "0")
                        self.assertEqual(call("POST", route, self.signed_transfer(before, 9))[0], 503)
                    finally:
                        server.shutdown()
                        thread.join()


class NativeDeviceRouteTests(unittest.TestCase):
    @contextmanager
    def broker(self, endpoint, handler):
        try:
            service = UnixStreamServer(str(endpoint), handler)
        except OSError as error:
            if error.errno not in (errno.EPERM, errno.EACCES, errno.EAFNOSUPPORT):
                raise
        else:
            with service:
                worker = Thread(target=service.serve_forever, daemon=True)
                worker.start()
                try:
                    yield
                finally:
                    service.shutdown()
                    worker.join()
            return

        # Restricted executors may permit local socket pairs without permitting
        # listeners. Retain real stream framing and kernel peer credentials there.
        endpoint.touch(mode=0o600)
        with ExitStack() as managed:
            pairs = [tuple(managed.enter_context(end) for end in socket.socketpair()) for _ in range(3)]

            class Connected:
                def __init__(self, stream):
                    self.stream = stream

                def __getattr__(self, key):
                    return getattr(self.stream, key)

                def connect(self, address):
                    if address != str(endpoint):
                        raise OSError("unexpected attached socket path")

                def __enter__(self):
                    return self

                def __exit__(self, *_):
                    self.stream.close()

            workers = [Thread(target=handler, args=(server, None, None), daemon=True) for _, server in pairs]
            for worker in workers:
                worker.start()
            with (patch("qualification.native_signer.stat.S_ISSOCK", return_value=True),
                  patch("qualification.native_signer.socket.socket", side_effect=[Connected(client) for client, _ in pairs])):
                yield
            for worker in workers:
                worker.join(2)
                self.assertFalse(worker.is_alive())

    def test_enrolled_vault_route_checks_local_identity_and_exact_broker_reply(self):
        backend = StandardCrypto()
        key = backend.generate("ml-dsa-65")
        message = b"CRYPTOGENESIS/finality/v1\x00device-route-test"
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            endpoint = root / "broker.sock"
            request_log = []

            class Broker(StreamRequestHandler):
                def handle(self):
                    prefix = self.rfile.read(4)
                    if not prefix:
                        return
                    size, = unpack("!I", prefix)
                    request = codec.loads(self.rfile.read(size))
                    payload = self.rfile.read(request["message_length"])
                    request_log.append((request, payload))
                    signed = backend.sign(key, payload if len(request_log) == 1 else b"other message")
                    response = codec.canonical({"schema": SCHEMA, "request": request["request"], "signature": signed})
                    self.wfile.write(pack("!I", len(response)) + response)

            policy = {"keys": {key.algorithm: key.public_key}}
            path = root / "signers-1.json"
            route = {"socket": str(endpoint), "public_key": key.public_key, "uid": os.getuid()}
            wallet.write_json(path, {"schema": SCHEMA, "keys": {key.algorithm: route}})
            device = load_devices(path, policy)[key.algorithm]
            with self.broker(endpoint, Broker):
                self.assertTrue(backend.verify(key.algorithm, key.public_key, backend.sign(device, message), message))
                self.assertEqual(request_log[0][1], message)
                with self.assertRaisesRegex(crypto.CryptoError, "exact request"):
                    backend.sign(device, message)
                route["uid"] += 1
                wallet.write_json(path, {"schema": SCHEMA, "keys": {key.algorithm: route}}, replace=True)
                with self.assertRaisesRegex(crypto.CryptoError, "local identity"):
                    backend.sign(load_devices(path, policy)[key.algorithm], message)
