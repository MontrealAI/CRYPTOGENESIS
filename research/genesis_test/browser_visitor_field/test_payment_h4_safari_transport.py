import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock
from cryptogenesis.codec import canonical
from cryptogenesis.submission import transaction_id
from payment_h4_safari_transport import read_slot, safari_receiver


class SafariTransport(TestCase):
    def setUp(self):
        from test_payment_h4_observed_sideband import TestObservedSideband
        self.f = TestObservedSideband()
        self.f.setUp()
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.slot = Path(tmp.name) / "payment.wire.json"
        self.fd = os.open(tmp.name, os.O_RDONLY | os.O_DIRECTORY)
        self.addCleanup(os.close, self.fd)
        self.slot.write_bytes(canonical(self.f.tx))

    def test_slot(self):
        with self.assertRaises(ValueError):
            read_slot(self.fd, 180, lambda: 180)
        self.slot.write_bytes(b"x"*131073)
        with self.assertRaises(ValueError):
            read_slot(self.fd, 180, lambda: 155)
        target = self.slot.rename(self.slot.with_suffix(".other"))
        self.slot.symlink_to(target)
        with self.assertRaises(OSError):
            read_slot(self.fd, 180, lambda: 155)

    def test_handoff(self):
        f = self.f
        origin = "https://example.test"
        for change in ({}, {"challenge":"a"*64}, {"payment_id":"b"*64},
                       {"origin":"https://other.test"}, {"scope":"c"*64}):
            def owner(challenge, stop):
                return dict(challenge=challenge, origin=origin, scope=f.scope_pin,
                            run=f.scope["run"], observed_at=155,
                            payment_id=transaction_id(f.tx)) | change
            receive = safari_receiver(f.funded, f.scope, f.scope_pin, origin, 150,
                                      Mock(), lambda end: read_slot(self.fd,end,lambda:155),
                                      owner, lambda:155)
            if change:
                with self.assertRaises(ValueError):
                    receive()
            else:
                self.assertEqual(receive()["wire"],canonical(f.tx))
            with self.assertRaises(ValueError):
                receive()
