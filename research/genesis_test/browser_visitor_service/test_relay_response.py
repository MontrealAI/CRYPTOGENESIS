"""HTTP and relay contract tests with synthetic wires only. No signing or sockets."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import Mock, call, patch


CHAIN = "a" * 96 + ":" + "b" * 96
TIP = "c" * 96 + ":" + "d" * 96
GRANT_ID = "e" * 64
SENDER = "wallet-" + "1" * 40
RECIPIENT = "wallet-" + "2" * 40


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def digest(value):
    return sha256(canonical(value)).hexdigest()


def require(ok):
    if not ok:
        raise ValueError("fixture refused")


def load(name):
    spec = spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def snapshot():
    cp = canonical(dict(statement=dict(chain_id=CHAIN, height=5, block_id=TIP,
                                       issued_at=100, valid_until=200)))
    chunk = canonical(dict(height=5, checkpoints=app.raw_cid(cp)))
    entry = dict(height=5, chain=CHAIN, tip=TIP, cid=app.raw_cid(chunk), ids=[])
    feed = canonical(dict(schema="node-native-feed-2", entries=[entry]))
    return feed, {app.raw_cid(raw): raw for raw in (cp, chunk)}


class LocalAdmission:
    """Stand-in for the disposable admission's ID-only API."""


# Load the two real handlers with just the codec, commitments and local
# admission dependency represented by test doubles. No native runtime needed.
with patch.dict(sys.modules, {
    "cryptogenesis.codec": SimpleNamespace(canonical=canonical, loads=json.loads),
    "cryptogenesis.submission": SimpleNamespace(transaction_id=digest),
    "community_h5_policy": SimpleNamespace(check=require, CHAIN=digest(CHAIN), pin=digest),
    "public_visitor_admission": SimpleNamespace(PublicVisitorAdmission=LocalAdmission,
                                               digest=digest, require=require),
}):
    relay = load("community_public_relay")
    app = load("public_visitor_application")


class RelayResponse(TestCase):
    def setUp(self):
        self.enterContext(patch.object(app, "time", return_value=150))
        self.enterContext(patch.dict(sys.modules, {
            "community_public_relay": relay,
            "community_h5_policy": SimpleNamespace(CHAIN=digest(CHAIN), pin=digest),
        }))
        base = dict(protocol=1, chain_id=CHAIN, policy_version=1, valid_until=17)
        self.grant = dict(body=dict(base, kind="sponsor_account", actor="sponsor", nonce=2,
                                    payload=dict(amount=25, fee=14, account=SENDER, policy={})),
                          proof={})
        self.payment = dict(body=dict(base, kind="transfer", actor=SENDER, nonce=0,
                                      payload=dict(amount=7, fee=9, to=RECIPIENT)),
                            proof={}, approvals={}, signatures={})
        self.view = lambda: SimpleNamespace(height=5, tip=TIP)
        self.enabled = Mock(return_value=True)
        self.exchange = Mock()
        # A second lookup is unavailable. This must not obscure the first reply.
        self.budget = Mock(side_effect=lambda kind, size: kind != "status")
        self.relay = relay.VisitorRelay(CHAIN, verified_head=self.view, protected=self.enabled,
                                       exchange=self.exchange, admit_budget=self.budget)
        self.api = self.application(self.relay)

    def application(self, admission, *, local=False):
        assets = {key: b"fixture" for key in app.FRONT}
        profile = dict(chain=CHAIN, room="f" * 64,
                       assets_sha256=digest({k: app.hexsha(v) for k, v in assets.items()}),
                       origin="https://127.0.0.1:8443" if local else "https://fixture.invalid",
                       mode="disposable-visitor-application-v1" if local else "community-00001-public-h5-v1")
        cls = app.PublicVisitorApplication if local else app.CommunityVisitorApplication
        return cls(profile=profile, expected_profile_sha256=digest(profile), assets=assets,
                   admission=admission, snapshot=snapshot, enabled=True)

    def post(self, kind, body):
        return self.api.handle("POST", "/operations/" + kind, body=body, host=self.api.host,
                               origin=self.api.origin, media_type="application/json")

    def test_grant_has_one_exchange_and_one_budget_charge(self):
        answer = canonical(dict(id=GRANT_ID, status="Finalized"))
        self.exchange.return_value = answer
        code, _, raw = self.post("grant", json.dumps(self.grant, indent=2).encode())
        self.assertEqual((code, raw), (200, answer))
        wire = canonical(self.grant)
        self.budget.assert_called_once_with("grant", len(wire))
        self.exchange.assert_called_once_with("grant", wire)

    def test_payment_retains_exact_id_and_unknown_status(self):
        answer = canonical(dict(id=digest(self.payment), status="Unknown"))
        self.exchange.return_value = answer
        wire = canonical(self.payment)
        code, _, raw = self.post("pay", wire)
        self.assertEqual((code, raw), (200, answer))
        self.budget.assert_called_once_with("pay", len(wire))
        self.exchange.assert_called_once_with("pay", wire)

    def test_separate_status_read_and_legacy_id_methods(self):
        grant = dict(id=GRANT_ID, status="Finalized")
        payment = dict(id=digest(self.payment), status="Finalized")
        self.budget.side_effect = None
        self.budget.return_value = True
        self.exchange.side_effect = [canonical(grant), canonical(payment), canonical(grant)]
        self.assertEqual(self.relay.grant(canonical(self.grant)), grant["id"])
        self.assertEqual(self.relay.payment(canonical(self.payment)), payment["id"])
        code, _, raw = self.api.handle("GET", "/operations/status/" + GRANT_ID, host=self.api.host)
        self.assertEqual((code, raw), (200, canonical(grant)))
        self.assertEqual(self.exchange.call_args_list, [
            call("grant", canonical(self.grant)), call("pay", canonical(self.payment)),
            call("status", GRANT_ID.encode())])

    def test_invalid_reply_and_wrong_payment_id_fail_without_retry(self):
        wire = canonical(self.payment)
        valid = dict(id=digest(self.payment), status="Finalized")
        for answer in (canonical(dict(valid, id=GRANT_ID)), canonical(dict(valid, status="Pending")),
                       canonical(dict(valid, other=1)), canonical(valid) + b" ", b"x" * 513):
            with self.subTest(length=len(answer)):
                self.exchange.reset_mock()
                self.exchange.return_value = answer
                code, _, raw = self.post("pay", wire)
                self.assertEqual((code, raw), (409, b""))
                self.exchange.assert_called_once_with("pay", wire)

    def test_lost_response_does_not_trigger_another_call(self):
        self.exchange.side_effect = TimeoutError
        wire = canonical(self.grant)
        self.assertEqual(self.post("grant", wire)[0], 503)
        self.exchange.assert_called_once_with("grant", wire)

    def test_closed_window_at_reply_prevents_success(self):
        def stop(*args):
            self.enabled.return_value = False
            return canonical(dict(id=GRANT_ID, status="Finalized"))
        self.exchange.side_effect = stop
        wire = canonical(self.grant)
        self.assertEqual(self.post("grant", wire)[0], 503)
        self.exchange.assert_called_once_with("grant", wire)

    def test_admission_checks_before_exchange(self):
        wire = canonical(self.grant)
        with patch.object(app, "time", return_value=200):
            self.assertEqual(self.post("grant", wire)[0], 503)
        with self.relay._lock:
            self.assertEqual(self.post("grant", wire)[0], 409)
        self.assertEqual(self.post("pay", canonical(self.payment) + b" ")[0], 409)
        self.grant["body"]["payload"]["amount"] = 26
        self.assertEqual(self.post("grant", canonical(self.grant))[0], 409)
        self.budget.assert_not_called()
        self.budget.side_effect = None
        self.budget.return_value = False
        self.assertEqual(self.post("grant", wire)[0], 409)
        self.exchange.assert_not_called()

    def test_disposable_handler_keeps_original_id_then_status_api(self):
        local = LocalAdmission()
        local.journal = SimpleNamespace(chain_id=CHAIN)
        local.view = self.view
        local.grant = Mock(return_value=GRANT_ID)
        local.payment = Mock(return_value=digest(self.payment))
        local.status = Mock(side_effect=lambda txid: dict(id=txid, status="Unknown"))
        self.api = self.application(local, local=True)
        for kind, item, handler in (("grant", self.grant, local.grant), ("pay", self.payment, local.payment)):
            code, _, raw = self.post(kind, canonical(item))
            self.assertEqual((code, raw), (200, canonical(dict(id=handler.return_value, status="Unknown"))))
            handler.assert_called_once_with(canonical(item))
        self.assertEqual(local.status.call_args_list, [call(GRANT_ID), call(digest(self.payment))])
        self.exchange.assert_not_called()


if __name__ == "__main__":
    main()
