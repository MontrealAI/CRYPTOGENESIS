"""Linux setgid inheritance in a private wallet directory. Offline TEST only."""
import os
from pathlib import Path
from stat import S_IMODE, S_ISGID
from tempfile import TemporaryDirectory
import unittest

from cryptogenesis.submission import transaction_id
from cryptogenesis.wallet_app import WalletApplication, desktop_instance
from test_guard import application, network, request, signed, Sink


class ReceiptSink(Sink):
    def __init__(self):
        super().__init__()
        self.queries = []

    def receipt(self, identity):
        self.queries.append(identity)
        return {"state": "reported"}


@unittest.skipUnless(os.name == "posix", "POSIX private outbox")
class InheritedGroup(unittest.TestCase):
    def test_private_group_inheritance(self):
        net = network(4)
        item = signed(net, "actor-0")
        identity = transaction_id(item)
        chain = net.ledger.chain_id
        with TemporaryDirectory() as folder:
            root = Path(folder)
            root.chmod(0o2700)
            with desktop_instance(root):
                native = application(root, net, Sink(), WalletApplication)
                native.routes["track"]({"account": "actor-0"})
                parent = native.local._network(chain)
                if not parent.stat().st_mode & S_ISGID:
                    self.skipTest("directory group inheritance unavailable")
                self.assertEqual(S_IMODE(parent.stat().st_mode), 0o2700)
                self.assertEqual(native.routes["submit"](request(item))["delivery"], "unknown")
            sink = ReceiptSink()
            with desktop_instance(root):
                review = application(root, net, sink)
                self.assertEqual(review.inspect_original(identity).location, "pending")
                self.assertEqual(review.routes["track"]({"account": "actor-1"}), {"name": "actor-1"})
                with self.assertRaises(ValueError):
                    review.routes["retry"]({"id": identity})
                self.assertEqual((sink.calls, sink.queries), ([], []))
                self.assertEqual(review.routes["verify"]({"id": identity}),
                                 {"certificate": None, "gateway_report": None})
                self.assertEqual((sink.calls, sink.queries), ([], []))
                with self.assertRaises(ValueError):
                    review.routes["forget"]({"id": identity})
                net.include(item)
                self.assertIsNotNone(review.routes["verify"]({"id": identity})["certificate"])
                self.assertEqual(review.routes["retry"]({"id": identity})["delivery"], "verified")
                self.assertEqual(review.routes["forget"]({"id": identity}), {"id": identity})
                self.assertEqual((sink.calls, sink.queries), ([], []))
                self.assertEqual(S_IMODE(parent.stat().st_mode), 0o2700)


if __name__ == "__main__":
    unittest.main(verbosity=2)
