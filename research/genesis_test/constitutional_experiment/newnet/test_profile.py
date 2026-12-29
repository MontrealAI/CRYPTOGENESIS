"""Native TEST signatures and certified replay under common test administration.

Each enrolled role has distinct disposable keys. This exercises the protocol
boundary only and cannot attest independence, adoption or field enrollment.
"""
from copy import deepcopy
import secrets
import unittest

from cryptogenesis import constitutional_test, founder_authority
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import (Ledger, LedgerError, PQ_ONLY_ALGORITHMS,
                                  envelope, make_policy)
from sovereign_compute import forks
from . import mandate, profile


class NativeProfile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.crypto = OpenSSLCrypto()
        roles = profile.TEST_ROLES + profile.NODES + profile.WITNESSES
        cls.keys = {name: {alg: cls.crypto.generate(alg) for alg in PQ_ONLY_ALGORITHMS}
                    for name in roles + ("g1",)}
        cls.policies = {name: make_policy(cls.keys[name].values()) for name in roles}
        cls.origin = profile.construct(profile.NAME + secrets.token_hex(16),
                                       cls.policies, profile.sha(b"disposable TEST fixture"))
        cls.g1 = make_policy(cls.keys["g1"].values())
        cls.base = Ledger(cls.origin, cls.crypto)

    @classmethod
    def tearDownClass(cls):
        cls.keys.clear()

    def sign(self, name, data):
        return {alg: self.crypto.sign(key, data) for alg, key in self.keys[name].items()}

    def entry(self, chain, kind, *, holder=True, review=False, consent=False,
              seat_proof=False, policy=None, **fields):
        act = mandate.action(chain.state["founding"], kind, **fields)
        body = profile.body_for(chain, act, policy)

        def proof(role, identity):
            name = "review-" + identity if role == "review" else identity
            return self.sign(name, profile.message(body, role, identity))

        return envelope(body, proof("holder", profile.HOLDER) if holder else {},
                        {"review": {"verification": proof("review", "verification")} if review else {},
                         "consent": {"g1": proof("consent", "g1")} if consent else {}},
                        {"g1": proof("seat", "g1")} if seat_proof else {})

    def commit(self, chain, item):
        body = chain.prepare_block([item])
        message = chain.finality_message(body)
        cert = {n: self.sign(n, message) for n in profile.NODES[:3]}
        block = {"body": body, "certificate": cert}
        receipt = chain.commit(block)
        self.assertEqual(receipt["state_root"], chain.state_commitment())
        self.assertEqual(sum(a["balance"] for a in chain.state["accounts"].values()), 10**18)
        return block

    def test_edition_execution_and_domain(self):
        self.assertEqual(self.base.state["governors"], {})
        self.assertEqual(self.base.state["founding"]["instrument"]["edition"], mandate.R311)
        self.assertEqual(self.base.compute_config()["evm"], forks.OSAKA)
        for path, value in (
            (("constitutional_test", "mandate", "edition"), profile.sha(b"different")),
            (("constitutional_test", "mandate", "build"), profile.sha(b"different")),
            (("native_compute", "base_fee"), 7),
            (("evolution_registry", "active", "evm", "implementation"), "inactive-v1"),
            (("native_asset", "symbol"), "SOV"),
            (("name",), profile.NAME + "0" * 32),
            (("constitutional_test", "witnesses", "watch1"), self.policies["node1"]),
            (("accounts", "founder", "balance"), 1),
        ):
            with self.subTest(path=path):
                changed = deepcopy(self.origin)
                row = changed
                for field in path[:-1]:
                    row = row[field]
                row[path[-1]] = value
                with self.assertRaises(ValueError):
                    Ledger(changed, self.crypto)
        other = deepcopy(self.origin)
        other["name"] = other["constitutional_test"]["mandate"]["network"] = (
            profile.NAME + secrets.token_hex(16))
        separate = Ledger(other, self.crypto)
        self.assertNotEqual(self.base.chain_id, separate.chain_id)
        item = self.entry(self.base, "record", subject=profile.sha(b"nomination"))
        with self.assertRaises(ValueError):
            separate.prepare_block([item])

    def test_existing_profiles_remain_separate(self):
        for schema in (constitutional_test.instrument(), constitutional_test.evolving()):
            other = deepcopy(self.origin)
            other.update(name=constitutional_test.NAME, constitutional_test=schema)
            self.assertFalse(profile.selected(other))
            with self.assertRaises(LedgerError):
                Ledger(other, self.crypto)
            with self.assertRaises(LedgerError):
                constitutional_test.check(other)

    def assert_legacy_closed(self, chain):
        root = chain.state_commitment()
        for legacy in ("set_reserve_mandate", "authorize", "suspend"):
            body = chain.transaction("founder_decision", profile.HOLDER, {"decision": legacy}, valid_for=1)
            holder = self.sign(profile.HOLDER, founder_authority.message(body))
            with self.assertRaisesRegex(LedgerError, "legacy holder decisions"):
                chain.prepare_block([envelope(body, holder)])
        self.assertEqual(chain.state_commitment(), root)
        self.assertFalse(chain.state["founder_authority"]["permits"])
        for held in chain.state["founder_authority"]["reserve_mandates"].values():
            self.assertEqual(held["terms"]["total_atoms"], 0)

    def test_termination_cannot_open_legacy_decisions(self):
        chain = self.base.fork()
        self.assert_legacy_closed(chain)
        self.commit(chain, self.entry(chain, "terminate"))
        self.assertEqual(chain.state["founding"]["mode"], "held")
        self.assert_legacy_closed(chain)

    def test_signed_mandate_handoff_and_replay(self):
        chain = self.base.fork()
        entry = self.entry(chain, "record", subject=profile.sha(b"TEST report nomination"))
        before = chain.state_commitment()
        for missing in PQ_ONLY_ALGORITHMS:
            partial = deepcopy(entry)
            del partial["signatures"][missing]
            with self.assertRaises(LedgerError):
                chain.prepare_block([partial])
        self.assertEqual(chain.state_commitment(), before)
        blocks = [self.commit(chain, entry)]
        self.assertEqual(chain.state["founding"]["last"]["governor_votes"], 0)
        self.assertEqual(chain.state["founding"]["mode"], "founding")
        self.assertEqual(chain.state["governors"], {})
        with self.assertRaises(ValueError):
            chain.prepare_block([entry])

        nomination = self.entry(chain, "appoint", consent=True, review=True,
                                policy=self.g1, seat_proof=True, available=["g1"], seat="g1",
                                terms=profile.sha(b"fixture terms"),
                                control=profile.sha(b"fixture holder"))
        prior = chain.state_commitment()
        for purpose in ("review", "consent"):
            incomplete = deepcopy(nomination)
            incomplete["proof"][purpose].clear()
            with self.assertRaises(ValueError):
                chain.prepare_block([incomplete])
        missing = deepcopy(nomination)
        missing["approvals"].clear()
        with self.assertRaises(ValueError):
            chain.prepare_block([missing])
        self.assertEqual(chain.state_commitment(), prior)
        blocks.append(self.commit(chain, nomination))
        current = chain.state["founding"]
        self.assertEqual((current["mode"], current["retired_at"]), ("ordinary", 2))
        self.assertEqual(current["last"]["governor_votes"], 0)
        self.assertEqual(chain.state["governors"], {"g1": self.g1})
        self.assert_legacy_closed(chain)
        with self.assertRaises(ValueError):
            chain.prepare_block([self.entry(chain, "record", subject=profile.sha(b"retired"))])
        vote = self.entry(chain, "authorize", holder=False, review=True, seat_proof=True,
                          subject=profile.sha(b"reviewed TEST report"))
        blocks.append(self.commit(chain, vote))
        self.assertEqual(chain.state["founding"]["last"]["governor_votes"], 1)
        replay = Ledger(self.origin, self.crypto)
        for block in blocks:
            replay.commit(block)
        self.assertEqual((chain.height, chain.tip, chain.state_commitment()),
                         (3, replay.tip, replay.state_commitment()))
        self.assertEqual(replay.state["founding"], chain.state["founding"])
        self.assert_legacy_closed(replay)


if __name__ == "__main__":
    unittest.main()
