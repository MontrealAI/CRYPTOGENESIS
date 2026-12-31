"""Isolated integration checks with ephemeral signed contacts and native TEST seals."""
import asyncio
from contextlib import ExitStack, closing
from hashlib import sha256
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import time
import unittest

from cryptogenesis import history_renewal, ledger, wallet
from cryptogenesis.codec import canonical, loads
from cryptogenesis.wallet_network import profile_pin
from qualification.wallet_journey import JourneyNetwork
from .observer import read
from .renew import renew
from .routebook import SCHEMA, message, policy_id
from .stream import Stream
from .trial import Mirror


class TestStream(unittest.TestCase):
    def test_dual_routebook(self):
        with TemporaryDirectory() as tmp, ExitStack() as stack:
            asyncio.run(self.run_catalog(Path(tmp), stack))

    async def run_catalog(self, root, stack):
        network = JourneyNetwork(root, stack, in_process=True)
        profile = network.profile
        pin = profile_pin(profile)
        crypto = network.crypto

        async def start(addr, role):
            m = await Mirror().start(root, pin, addr, role)
            stack.callback(m.server.close)
            return m

        a = await start("127.0.0.1", "directory")
        b = await start("::1", "directory")
        archive = await start("::1", "archive")
        archive.offer(network)
        policy, keys = history_renewal._fixture_policy(profile["chain_id"], 1, ledger.PQ_ONLY_ALGORITHMS, crypto)
        route_policy = dict(threshold=2, publishers=policy["witnesses"], minimum_generation=1)
        settings = dict(profile=profile, pin=pin, route_policy=route_policy, seeds=[a.contact, b.contact])
        trusted = sha256(canonical(settings)).hexdigest()
        now = int(time.time())

        def signed(generation, peers):
            body = dict(schema=SCHEMA, profile=pin, policy=policy_id(route_policy), generation=generation,
                        issued=now, expires=now + 300, contacts=[p.contact for p in peers])
            return dict(body=body, approvals={name: wallet.sign_message(crypto, pair, message(body))
                                              for name, pair in list(keys.items())[:2]})

        good = signed(1, [a, archive])
        # A referral cannot bypass a missing PQ approval.
        a.index(archive.contact)
        a.files["routes"] = loads(canonical(good))
        del next(iter(a.files["routes"]["approvals"].values()))["ml-dsa-65"]
        b.files["routes"] = loads(canonical(good))
        b.files["routes"]["approvals"].popitem()
        path = root / "database"
        with closing(sqlite3.connect(path)) as db, closing(Stream(db, settings, trusted)) as stream:
            result = await stream.poll(lab=True)
            self.assertIsNone(result["verified"])
            self.assertEqual(result["requests"], 2)
            self.assertIsNone(read(db, "catalog"))
            inbox = root / "inbox"
            wallet.write_json(inbox / "first.json", good)
            target = root / "web" / "routes.json"
            self.assertTrue(renew(stream.book, inbox, target, lab=True)["updated"])
            self.assertFalse(renew(stream.book, inbox, target, lab=True)["updated"])
            b.files["routes"] = wallet.read_json(target)
            first = await stream.poll(network.first_transaction, lab=True)
            self.assertEqual(first["status"], "verified")
            self.assertEqual(first["catalog_generation"], 1)
            a.files["routes"] = signed(1, [b, archive])
            wallet.write_json(inbox / "other.json", a.files["routes"])
            with self.assertRaisesRegex(ValueError, "conflicting"):
                renew(stream.book, inbox, target, lab=True)
            self.assertEqual(wallet.read_json(target), good)
            (inbox / "other.json").unlink()
            second = await stream.poll(lab=True)
            self.assertEqual(second["status"], "hold")
            self.assertIn("ConflictingCatalog", second["failures"])
        with closing(sqlite3.connect(path)) as db, closing(Stream(db, settings, trusted)) as stream:
            a.server.close()
            self.assertEqual((await stream.poll(lab=True))["status"], "hold")
            wallet.write_json(inbox / "second.json", signed(2, [archive, b]))
            self.assertEqual(renew(stream.book, inbox, target, lab=True)["generation"], 2)
            archive.files["routes"] = wallet.read_json(target)
            third = await stream.poll(network.first_transaction, lab=True)
            self.assertEqual(third["verified"], first["verified"])
            self.assertEqual(third["catalog_generation"], 2)
            b.server.close()
            archive.files["routes"] = good
            fourth = await stream.poll("0" * 64, lab=True)
            self.assertEqual(fourth["catalog_generation"], 2)
            self.assertIn("StaleCatalog", fourth["failures"])
            self.assertIsNone(fourth["verified"]["receipt"])
            self.assertEqual(fourth["advanced"], 0)
            self.assertEqual(fourth["replayed_in_session"], 1)
            audit = stream.audit(network.first_transaction)
            self.assertEqual(audit["historical"]["receipt"], first["verified"]["receipt"])
            self.assertEqual(audit["requests"], 0)
            self.assertIsNone(audit["verified"])
        plain = {k: v for k, v in settings.items() if k != "route_policy"}
        with closing(sqlite3.connect(path)) as db:
            with self.assertRaisesRegex(ValueError, "downgrade"):
                Stream(db, plain, sha256(canonical(plain)).hexdigest())
            with db:
                db.execute("UPDATE seals SET value=? WHERE height=1", (canonical({}),))
            with self.assertRaises((ValueError, KeyError)):
                Stream(db, settings, trusted)

    def test_witness_publisher_overlap(self):
        with TemporaryDirectory() as tmp, ExitStack() as stack:
            network = JourneyNetwork(Path(tmp), stack, in_process=True)
            profile = network.profile
            pin = profile_pin(profile)
            route = dict(threshold=2, publishers=profile["witness_policy"]["witnesses"], minimum_generation=1)
            seeds = [{"body": {"identity": str(i)}} for i in range(2)]
            config = dict(profile=profile, pin=pin, route_policy=route, seeds=seeds)
            with closing(sqlite3.connect(":memory:")) as db:
                with self.assertRaisesRegex(ValueError, "witness overlap"):
                    Stream(db, config, sha256(canonical(config)).hexdigest())


if __name__ == "__main__":
    unittest.main()
