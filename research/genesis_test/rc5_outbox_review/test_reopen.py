"""Managed Linux TEST wallet launch, relaunch and offline checkpoint expiry."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
import unittest
from unittest.mock import patch

from cryptogenesis import archive, history, history_renewal, ledger, wallet, wallet_app
from cryptogenesis.submission import transaction_id
from cryptogenesis.wallet_network import WalletNetwork, PROFILE, profile_pin
from qualification.checkpoint_sync import publish, page_name
from check_desktop import Recorder
from desktop import DesktopReview
from test_guard import network, request, signed


def fixture(root):
    net = network(4)
    net.include(signed(net, "actor-0"))
    current = net.ledger
    genesis, chain, backend = current.genesis, current.chain_id, current.crypto
    policy, keys = history_renewal._fixture_policy(chain, 1, ledger.PQ_ONLY_ALGORITHMS, backend)
    pin = history.policy_digest(policy)
    archive.write_archive(root / "history", genesis, [net.seals[0]["native_block"]])
    # Keep both accepted_at times in the past for the native follower.
    until = int(time()) - 10
    now = until - policy["maximum_age_seconds"]
    checkpoint = history.create_statement(root / "history", policy, pin, expected_tip=current.tip,
        issued_at=now, valid_until=until, backend=backend)
    bundle = history.assemble([history._sign(name, key, checkpoint, policy, backend)
            for name, key in list(keys.items())[:policy["witness_threshold"]]])
    profile = dict(schema=PROFILE, chain_id=chain, genesis=genesis, witness_policy=policy,
                   witness_pin=pin, minimum_height=1)
    profile_store = WalletNetwork(root / "network")
    profile_store.configure(profile, profile_pin(profile), Recorder.origin)
    folder = root / "snapshot"
    manifest = publish(current, folder)
    with profile_store.follower() as follower:
        follower.bootstrap(bundle, manifest, lambda key: wallet.read_json(folder / "pages" / page_name(key)),
                           at_unix=now)

    def renew():
        archive.write_archive(root / "renewal", genesis, [s["native_block"] for s in net.seals])
        latest = history.create_statement(root / "renewal", policy, pin, expected_tip=net.ledger.tip,
            issued_at=until + 1, valid_until=until + 1 + policy["maximum_age_seconds"], backend=backend)
        renewed = history.assemble([history._sign(name, key, latest, policy, backend)
                for name, key in list(keys.items())[:policy["witness_threshold"]]])
        with profile_store.follower() as follower:
            follower.renew(renewed, at_unix=until + 1)

    return net, profile_store, until, renew


class ReopenedWallet(unittest.TestCase):
    def launch(self, root, sink, now, inspect):
        argv = ["--data-dir", str(root), "--launch"]
        marker = root / "vault/local-state/launch-session.json"

        @contextmanager
        def window(app, port):
            self.assertEqual(opened.call_count, 0, "second launch started a new server")
            app.network.gateway = sink

            def visit():
                self.assertTrue(marker.exists())
                # Launching again under the real instance lock reopens the same window.
                wallet_app.main(argv)
                self.assertEqual(opened.call_count, 2)
                self.assertEqual(opened.call_args_list[0], opened.call_args_list[1])
                inspect(app)

            class LocalServer:
                origin = "http://127.0.0.1:1"
                token = "x" * 43
                serve_forever = staticmethod(visit)

            yield LocalServer()

        with patch.object(wallet_app, "WalletApplication", DesktopReview), \
             patch.object(wallet_app, "WalletServer", window), \
             patch.object(wallet_app, "open_wallet_window") as opened, \
             patch.object(wallet_app, "time", return_value=now):
            wallet_app.main(argv)
        self.assertFalse(marker.exists())

    def test_managed_reopen(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            net, profile, until, renew = fixture(root)
            item = signed(net, "actor-1")
            identity, chain = transaction_id(item), net.ledger.chain_id
            lookup = {"id": identity, "chain_id": chain}
            sink = Recorder()

            def initial(app):
                self.assertEqual(app.submit(request(item))["delivery"], "unknown")
                self.assertEqual(app.overview({"account": ""})["pending"], [identity])
                self.assertFalse(app.verify(lookup)["removable"])
            self.launch(root, sink, until - 2, initial)

            def reopen(app):
                self.assertEqual(app.overview({"account": ""})["pending"], [identity])
                with self.assertRaises(ValueError):
                    app.submit(request(item))
                with self.assertRaises(ValueError):
                    app.retry({"id": identity})
                with self.assertRaises(ValueError):
                    app.forget(lookup)
            self.launch(root, sink, until - 1, reopen)
            net.include(item)
            with profile.follower() as follower:
                follower.apply(net.seals[-1])

            def expired(app):
                report = app.overview({"account": ""})
                self.assertFalse(report["verified"])
                self.assertEqual(report["pending"], [identity])
                result = app.verify(lookup)
                self.assertEqual(result["certificate"]["height"], 2)
                with self.assertRaisesRegex(ValueError, "refresh"):
                    app.forget(lookup)
                self.assertFalse(result["removable"], "expired checkpoint cannot remove this copy")
            self.launch(root, sink, until, expired)
            renew()

            def renewed(app):
                self.assertTrue(app.overview({"account": ""})["verified"])
                self.assertTrue(app.verify(lookup)["removable"])
                self.assertEqual(app.retry({"id": identity})["delivery"], "verified")
                self.assertEqual(app.submit(request(item))["delivery"], "verified")
                self.assertEqual(app.forget(lookup), {"id": identity})
                self.assertEqual(app.overview({"account": ""})["pending"], [])
                with self.assertRaises(ValueError):
                    app.submit(request(item))
                self.assertFalse(app.verify(lookup)["removable"])
            self.launch(root, sink, until + 2, renewed)
            self.assertEqual((sink.calls, sink.queries), ([identity], []))


if __name__ == "__main__":
    unittest.main(verbosity=2)
