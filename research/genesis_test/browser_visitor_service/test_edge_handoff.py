"""Composition checks for the measured edge. No sockets, live data or credentials."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


class EdgeHandoff(unittest.TestCase):
    def setUp(self):
        self.order = []
        self.listener = Mock()
        self.listener.getsockname.return_value = ("0.0.0.0", 443)
        self.enabled = Mock(return_value=True)
        self.stop = 1000
        self.clock = Mock(return_value=900)
        self.app = object()
        self.edge = Mock()
        self.edge.application.return_value = self.app
        self.build = Mock(side_effect=self.make_edge)
        self.bridge = Mock(side_effect=self.pair)
        self.verify = Mock(side_effect=lambda *args: self.order.append("verified"))
        self.serve = Mock(side_effect=lambda *args, **kw: self.order.append("http"))
        self.ready = Mock()
        self.ready.set.side_effect = lambda: self.order.append("ready")
        self.account = SimpleNamespace(pw_uid=101, pw_gid=202)
        self.groups = [202]

        # Load the actual service afresh without loading a broker, custodian
        # or socket library from a controller checkout.
        path = Path(__file__).with_name("community_edge_service.py")
        spec = spec_from_file_location("_edge_under_test", path)
        self.service = module_from_spec(spec)
        with patch.dict(sys.modules, {
            "community_broker": SimpleNamespace(Edge=self.build),
            "community_gateway_bridge": SimpleNamespace(gateway=self.bridge),
            "community_https": SimpleNamespace(verified_ipv4_context=self.verify,
                                              serve_pinned_ipv4=self.serve),
        }):
            spec.loader.exec_module(self.service)
        self.service.os = SimpleNamespace(geteuid=lambda: 101, getegid=lambda: 202,
                                          getgroups=lambda: self.groups)
        self.service.pwd = SimpleNamespace(getpwnam=Mock(return_value=self.account))
        self.service.time = SimpleNamespace(time=self.clock)
        self.service.Event = Mock(return_value=self.ready)
        self.publication = self.channel()
        self.inputs = dict(listener=self.listener, source="192.0.2.2",
                           cert="chain.pem", key="leaf.key", run="a"*64,
                           client="b"*64, server="c"*64, stop=self.stop,
                           watch=self.channel(), settlement=self.channel(),
                           publication=self.publication, enabled=self.enabled,
                           root="root", modules="modules", module_pin="d"*64,
                           ip="192.0.2.10", room="e"*64)

    def channel(self):
        return SimpleNamespace(window=SimpleNamespace(stop=self.stop), close=Mock())

    def pair(self, listener, source, cert, key, run, client, server, stop, watch,
             settlement, enabled, ready, serve_public):
        self.assertEqual(self.order, ["verified", "ready"])
        self.assertIs(ready, self.ready)
        self.assertEqual((listener, source, cert, key, run, client, server, stop,
                          watch, settlement, enabled),
                         tuple(self.inputs[k] for k in ("listener", "source", "cert", "key",
                               "run", "client", "server", "stop", "watch", "settlement", "enabled")))
        self.order.append("bridge")
        return serve_public(listener, enabled, stop)

    def make_edge(self, publication, protected):
        self.assertIs(publication, self.publication)
        self.edge.active.side_effect = protected
        self.order.append("broker")
        return self.edge

    def assert_closed(self):
        self.listener.close.assert_called()
        self.publication.close.assert_called_once_with()

    def refused_early(self, error=ValueError):
        with self.assertRaises(error):
            self.service.run(**self.inputs)
        self.ready.set.assert_not_called()
        self.bridge.assert_not_called()
        self.build.assert_not_called()
        self.serve.assert_not_called()
        self.assert_closed()

    def test_exact_bindings_and_order(self):
        self.service.run(**self.inputs)
        self.service.pwd.getpwnam.assert_called_once_with("sovereign-edge")
        self.assertEqual(self.order, ["verified", "ready", "bridge", "broker", "http"])
        self.verify.assert_called_once_with("chain.pem", "leaf.key", "192.0.2.10", "c"*64)
        self.bridge.assert_called_once()
        self.edge.application.assert_called_once()
        args = self.edge.application.call_args.args
        self.assertEqual(args[:-1], ("root", "modules", "d"*64, "192.0.2.10", "e"*64))
        self.assertIsInstance(args[-1], self.service.Budget)
        self.serve.assert_called_once_with(
            self.listener, self.app, self.edge.active, self.stop,
            chain="chain.pem", key="leaf.key", expected_origin="https://192.0.2.10",
            expected_leaf_sha256="c"*64)
        self.assert_closed()

    def test_wrong_edge_account(self):
        self.account.pw_uid = 0
        self.refused_early()
        self.verify.assert_not_called()

    def test_unexpected_group(self):
        self.groups.append(303)
        self.refused_early()
        self.verify.assert_not_called()

    def test_reused_channel(self):
        self.inputs["watch"] = self.inputs["settlement"]
        self.refused_early()
        self.verify.assert_not_called()

    def test_mismatched_publication_deadline(self):
        self.publication.window.stop += 1
        self.refused_early()
        self.verify.assert_not_called()

    def test_wrong_listener_port(self):
        self.listener.getsockname.return_value = ("0.0.0.0", 8443)
        self.refused_early()
        self.verify.assert_not_called()

    def test_expired_before_verification(self):
        self.clock.return_value = self.stop
        self.refused_early()
        self.verify.assert_not_called()

    def test_bad_default_identity_blocks_both_channels(self):
        self.verify.side_effect = ValueError("wrong leaf")
        self.refused_early()
        self.verify.assert_called_once()

    def test_protection_lost_at_preflight(self):
        self.enabled.side_effect = [True, False]
        self.refused_early()
        self.verify.assert_called_once()

    def test_expired_at_preflight(self):
        self.verify.side_effect = lambda *args: setattr(self.clock, "return_value", self.stop)
        self.refused_early()
        self.verify.assert_called_once()

    def test_substituted_listener(self):
        self.bridge.side_effect = lambda *a: a[-1](Mock(), self.enabled, self.stop)
        with self.assertRaises(ValueError):
            self.service.run(**self.inputs)
        self.build.assert_not_called()
        self.serve.assert_not_called()
        self.assert_closed()

    def test_extended_lease(self):
        self.bridge.side_effect = lambda *a: a[-1](self.listener, self.enabled, self.stop+1)
        with self.assertRaises(ValueError):
            self.service.run(**self.inputs)
        self.build.assert_not_called()
        self.serve.assert_not_called()
        self.assert_closed()

    def test_expired_while_creating_app(self):
        self.edge.application.side_effect = lambda *a: setattr(self.clock, "return_value", self.stop)
        with self.assertRaises(ValueError):
            self.service.run(**self.inputs)
        self.serve.assert_not_called()
        self.assert_closed()

    def test_broker_refusal(self):
        self.edge.application.side_effect = ValueError("no verified feed")
        with self.assertRaises(ValueError):
            self.service.run(**self.inputs)
        self.serve.assert_not_called()
        self.assert_closed()

    def test_failed_handoff_has_no_retry(self):
        self.serve.side_effect = ValueError("changed leaf")
        with self.assertRaises(ValueError):
            self.service.run(**self.inputs)
        self.serve.assert_called_once()
        self.bridge.assert_called_once()
        self.assert_closed()

    def test_listener_close_error_does_not_leak_publication(self):
        self.listener.close.side_effect = OSError("close")
        with self.assertRaises(OSError):
            self.service.run(**self.inputs)
        self.publication.close.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
