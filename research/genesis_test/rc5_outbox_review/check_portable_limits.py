"""Boundary and interruption checks for the installed loopback TEST companion.

Use 256 distinct synthetic account labels at the native 128-entry limit.
These are reservation records, not signed payments or independent operators.
"""
from base64 import b64encode
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from cryptogenesis.codec import canonical, MAX_INT, MAX_STRING
from cryptogenesis.wallet_app import CheckpointWalletHistory, desktop_instance
from cryptogenesis.wallet_sdk import Vault
from qualification.wallet_journey import PASSPHRASE
from sovereign_rc5_recovery_test.portable import PortableWallet, Record, STATE, decode, encode, union
from test_reopen import fixture

PASSWORD = b64encode(PASSPHRASE.encode()).decode()


def record(i):
    slots = frozenset(((f"sender-{i}".ljust(64, "x"), MAX_INT), (f"sponsor-{i}".ljust(64, "y"), MAX_INT)))
    return Record(f"{i:064x}", slots, "imported")


class ReservationLimits(unittest.TestCase):
    def test_merge(self):
        rows = {r.identity: r for r in map(record, range(128))}
        self.assertEqual(decode(encode(rows)), rows)
        self.assertEqual(union(rows, rows), rows)
        self.assertEqual(len({s for r in rows.values() for s, _ in r.slots}), 256)
        extra = record(128)
        with self.assertRaises(ValueError):
            union(rows, {extra.identity: extra})
        with self.assertRaises(ValueError):
            decode(encode({**rows, extra.identity: extra}))
        first = record(0)
        for slot in first.slots:
            other = Record(extra.identity, frozenset([slot]), "imported")
            with self.assertRaises(ValueError):
                union({first.identity: first}, {other.identity: other})
            with self.assertRaises(ValueError):
                decode(encode({first.identity: first, other.identity: other}))
        with self.assertRaises(ValueError):
            union(rows, {first.identity: Record(first.identity, extra.slots, "imported")})

    def test_interrupted_restore(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            net, network, until, renew = fixture(root)
            renew()
            head = net.ledger
            chain = head.chain_id
            rows = {r.identity: r for r in map(record, range(128))}

            def open_app(name):
                vault = Vault(root / name)
                return PortableWallet(CheckpointWalletHistory(network=network), vault, network=network)

            source = open_app("source")
            with desktop_instance(source.vault.root):
                auth = dict(name="test", password=PASSWORD)
                source.create(auth)
                with source._lock():
                    source._persist(head, rows)
                packet = canonical(source.backup(dict(auth, chain_id=chain)))
                self.assertLess(len(packet), MAX_STRING)
                state = source._state(head, rows)
                for changes in (dict(height=head.height + 1), dict(height=True), dict(tip="wrong"),
                                dict(pin="other"), dict(schema="unknown")):
                    with self.assertRaises(ValueError):
                        source._validate(chain, dict(state, **changes))

            target = open_app("target")
            data = dict(name="copy", password=PASSWORD, backup=packet.decode())
            with desktop_instance(target.vault.root):
                with patch.object(target.vault, "restore", side_effect=OSError("interrupted")):
                    with self.assertRaisesRegex(OSError, "interrupted"):
                        target.restore(data)
                self.assertFalse(target.vault.list())
                self.assertEqual(target.overview({"account": ""})["pending"], sorted(rows))

            target = open_app("target")
            with desktop_instance(target.vault.root):
                self.assertFalse(target.vault.list())
                with target._lock():
                    self.assertEqual(target.records(chain), rows)
                for _ in range(2):
                    self.assertEqual(target.restore(data), dict(name="copy", saved_payments=128))
                self.assertEqual(len(target.vault.list()), 1)
                path = target.local._network(chain) / STATE
                before = path.read_bytes()
                path.chmod(0o644)
                self.assertTrue(target.overview({"account": ""})["outbox_review"]["incomplete"])
                with self.assertRaises(ValueError):
                    target.restore(data)
                self.assertEqual(path.read_bytes(), before)
                path.chmod(0o600)
                self.assertEqual(target.overview({"account": ""})["pending"], sorted(rows))
            print("PASS 128 synthetic records, 256 distinct labels, interrupted import and safe restart",
                  len(packet), "bytes")


if __name__ == "__main__":
    unittest.main(verbosity=2)
