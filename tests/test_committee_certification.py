import base64
from contextlib import ExitStack, closing
from dataclasses import dataclass, replace
from fractions import Fraction
import hashlib
from io import BytesIO
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from qualification import committee_certification as cert
from qualification import validator_registry as registry
from qualification.validator_committee_risk import horizon_risk


@dataclass(frozen=True)
class PublicFixtureKey:
    algorithm: str
    public_key: str


class TranscriptFixture:
    """Deterministic stand-in for journal and framing tests. No private cryptography."""

    @staticmethod
    def sign(key, message):
        data = hashlib.shake_256(key.public_key.encode() + b"\0" + message)
        return base64.b64encode(data.digest(cert.ALGORITHMS[key.algorithm].signature_bytes)).decode()

    def verify(self, suite, public, signature, message):
        return signature == self.sign(PublicFixtureKey(suite, public), message)


def fixture(number):
    keys = {
        suite: PublicFixtureKey(suite, base64.b64encode(f"{suite}/{number}".encode()).decode())
        for suite in cert.SUITES
    }
    credential = cert.Credential(keys[cert.SUITES[0]].public_key, keys[cert.SUITES[1]].public_key,
                                 hashlib.sha256(f"admin/{number}".encode()).digest(),
                                 hashlib.sha256(f"infrastructure/{number}".encode()).digest())
    return credential, keys


class CommitteeCertificationTests(unittest.TestCase):
    def setUp(self):
        self.resources = ExitStack()
        self.addCleanup(self.resources.close)
        self.path = Path(self.resources.enter_context(TemporaryDirectory()))
        self.backend = TranscriptFixture()
        self.store = self.resources.enter_context(closing(registry.Registry(self.path / "registry", bytes(32))))
        self.members = tuple(fixture(i) for i in range(17))
        self.governors = cert.GovernorSet(tuple(member for member, _ in self.members[-4:]))
        self.keys = {member.identity: keys for member, keys in self.members}
        self.credentials = {member.identity: member for member, _ in self.members}
        self.root = self.store.apply(self.store.snapshot(), [(i, member.identity)
                                                            for i, (member, _) in enumerate(self.members[:13])])
        self.budget = cert.Budget(2, 100, 32)
        self.old = self._committee(0)
        self.new = self._committee(1)
        self.state = b"1000 TEST"
        self.pinned = cert.Checkpoint(35, cert.state_commitment(self.state), self.old.digest, bytes(48),
                                      self.governors.digest)
        self.plan = cert.Handoff(self.pinned, self.old, self.new, self.governors)

    def _committee(self, number, seed=1, *, root=None, credentials=None):
        if root is None:
            root = self.root
        if credentials is None:
            credentials = self.credentials
        epoch = cert.Epoch(bytes(48), number, root, seed.to_bytes(32, "big"), self.budget)
        ranks = registry.committee_ranks(root, cert.committee_size(root.root.count, self.budget),
                                        number, epoch.duty, epoch.seed)
        proofs = tuple(self.store.prove_rank(root, rank) for rank in ranks)
        return cert.Committee(epoch, proofs, tuple(credentials[proof.identity] for proof in proofs))

    def _signed(self, authority, plan, role):
        votes = {}
        for index, member in enumerate(authority.credentials[:authority.quorum]):
            message = cert.vote_message(plan.transcript, role, index)
            votes[index] = {suite: self.backend.sign(key, message)
                            for suite, key in self.keys[member.identity].items()}
        return cert.Certificate.assemble(authority, votes)

    def _evidence(self):
        return (self._signed(self.governors, self.plan, cert.ADMISSION),
                self._signed(self.old, self.plan, cert.OUTGOING),
                self._signed(self.new, self.plan, cert.INCOMING))

    def _journal(self, member, checkpoint=None):
        return self.resources.enter_context(closing(cert.Journal(self.path / member.identity.hex(), member.identity,
                                                                  checkpoint or self.pinned)))

    def test_handoff_preserves_state_and_verifies_three_quorums(self):
        result = self.plan.verify(*self._evidence(), self.backend)
        self.assertEqual((result.height, result.state_root, result.active, result.predecessor),
                         (36, self.pinned.state_root, self.new.digest, self.pinned.digest))
        for position in range(3):
            evidence = list(self._evidence())
            evidence[position] = replace(evidence[position], pages=())
            with self.assertRaises(ValueError):
                self.plan.verify(*evidence, self.backend)

    def test_admission_binds_successor_and_cannot_cross_role(self):
        altered = cert.Handoff(self.pinned, self.old, self._committee(1, 4), self.governors)
        admission, outgoing, incoming = self._evidence()
        with self.assertRaisesRegex(ValueError, "invalid native PQ vote"):
            altered.verify(admission, outgoing, incoming, self.backend)
        mistaken = self._signed(self.old, self.plan, cert.INCOMING)
        with self.assertRaisesRegex(ValueError, "invalid native PQ vote"):
            self.plan.verify(admission, mistaken, incoming, self.backend)

    def test_successor_rules_and_pinned_authority(self):
        with self.assertRaisesRegex(ValueError, "network, epoch or horizon"):
            cert.Handoff(self.pinned, self.old, self._committee(2), self.governors)
        with self.assertRaisesRegex(ValueError, "wrong checkpoint authority"):
            cert.Handoff(replace(self.pinned, active=bytes(48)), self.old, self.new, self.governors)
        wrong = cert.GovernorSet(tuple(member for member, _ in self.members[-4:][::-1]))
        with self.assertRaisesRegex(ValueError, "wrong checkpoint authority"):
            cert.Handoff(self.pinned, self.old, self.new, wrong)

    def test_durable_lock_rejects_equivocation_and_stale_authority(self):
        member = self.old.credentials[0]
        keys = self.keys[member.identity]
        altered = cert.Handoff(self.pinned, self.old, self._committee(1, 3), self.governors)
        evidence = self._evidence()
        journal = self._journal(member)
        vote = journal.vote(self.plan, cert.OUTGOING, keys, self.backend, admission=evidence[0])
        reopened = self._journal(member)
        self.assertEqual(reopened.vote(self.plan, cert.OUTGOING, keys, self.backend, admission=evidence[0]), vote)
        with self.assertRaisesRegex(ValueError, "already sealed"):
            reopened.vote(altered, cert.OUTGOING, keys, self.backend,
                          admission=self._signed(self.governors, altered, cert.ADMISSION))
        successor = reopened.advance(self.plan, *evidence, self.backend)
        self.assertEqual(successor, self.plan.next)
        with self.assertRaisesRegex(ValueError, "wrong journal identity or checkpoint"):
            reopened.vote(self.plan, cert.OUTGOING, keys, self.backend, admission=evidence[0])
        self._journal(member, successor)

    def test_incoming_needs_quorum_and_exact_state(self):
        member = self.new.credentials[0]
        keys = self.keys[member.identity]
        journal = self._journal(member)
        admission, outgoing, _ = self._evidence()
        with self.assertRaisesRegex(ValueError, "requires outgoing quorum"):
            journal.vote(self.plan, cert.INCOMING, keys, self.backend, admission=admission, state=self.state)
        with self.assertRaisesRegex(ValueError, "state does not match"):
            journal.vote(self.plan, cert.INCOMING, keys, self.backend, admission=admission,
                         outgoing_certificate=outgoing, state=b"999 TEST")
        index, signatures = journal.vote(self.plan, cert.INCOMING, keys, self.backend, admission=admission,
                                         outgoing_certificate=outgoing, state=self.state)
        self.assertEqual((index, set(signatures)), (0, set(cert.SUITES)))
        self.assertEqual(journal.db.execute("SELECT state FROM retained_states").fetchone()[0], self.state)

    def test_shared_domain_and_reused_key_are_rejected(self):
        other = tuple(fixture(i + 20)[0] for i in range(4))
        with self.assertRaisesRegex(ValueError, "duplicate signing key"):
            cert.GovernorSet((other[0], replace(other[1], ml_dsa=other[0].ml_dsa), *other[2:]))
        with self.assertRaisesRegex(ValueError, "fault domain exceeds"):
            cert.GovernorSet((other[0], replace(other[1], infrastructure=other[0].infrastructure), *other[2:]))
        credentials = tuple(replace(item[0], administrator=bytes(32)) for item in self.members[:13])
        by_identity = {member.identity: member for member in credentials}
        root = self.store.apply(self.root, [(i, None) for i in range(13)]
                                           + [(i, member.identity) for i, member in enumerate(credentials)])
        with self.assertRaisesRegex(ValueError, "fault domain exceeds"):
            self._committee(1, root=root, credentials=by_identity)

    def test_bitmap_spare_bits_and_changed_signature_refuse(self):
        admission, outgoing, incoming = self._evidence()
        for bad in (replace(incoming, header=incoming.header[:-1] + b"\x9f"),
                    replace(incoming, pages=(incoming.pages[0][:-1],)),
                    replace(incoming, pages=(bytes([incoming.pages[0][0] ^ 1]) + incoming.pages[0][1:],))):
            with self.assertRaises(ValueError):
                self.plan.verify(admission, outgoing, bad, self.backend)

    def test_certificate_crosses_page_boundary(self):
        from types import SimpleNamespace
        members = tuple(fixture(i + 500) for i in range(40))
        authority = SimpleNamespace(size=40, quorum=27, credentials=tuple(member for member, _ in members))
        message = b"multi-page framing fixture"
        votes = {index: {suite: self.backend.sign(key, cert.vote_message(message, cert.OUTGOING, index))
                         for suite, key in keys.items()}
                 for index, (_, keys) in enumerate(members[13:], 13)}
        proof = cert.Certificate.assemble(authority, votes)
        self.assertEqual(tuple(map(len, proof.pages)), (cert.PAGE_BYTES, 3 * cert.SIGNATURE_WIDTH))
        self.assertEqual(proof.verify(authority, message, cert.OUTGOING, self.backend), tuple(range(13, 40)))
        class ShortReader(BytesIO):
            def read(self, size):
                return super().read(min(4096, size))

        wire = b"".join(proof.wire())
        stream = ShortReader(wire + b"next frame")
        self.assertEqual(cert.verify_wire(stream, authority, message, cert.OUTGOING, self.backend), tuple(range(13, 40)))
        self.assertEqual(stream.read(10), b"next frame")
        with self.assertRaisesRegex(ValueError, "truncated"):
            cert.verify_wire(ShortReader(wire[:-1]), authority, message, cert.OUTGOING, self.backend)
        with self.assertRaisesRegex(ValueError, "field width"):
            replace(proof, pages=proof.pages[::-1]).verify(authority, message, cert.OUTGOING, self.backend)

    def test_budget_exact_threshold_and_quorum_intersection(self):
        budget = cert.Budget(200_000_000_000, 10**12, 25)
        size = cert.committee_size(10**12, budget)
        threshold = Fraction(1, 1 << budget.failure_bits)
        self.assertEqual(size, 856)
        self.assertLessEqual(horizon_risk(10**12, budget.adversarial, size, budget.draws), threshold)
        self.assertGreater(horizon_risk(10**12, budget.adversarial, size - 3, budget.draws), threshold)
        with self.assertRaisesRegex(ValueError, "no committee"):
            cert.committee_size(10**12, cert.Budget(300_000_000_000, 10**12, 64))
        for n in (4, 7, 10):
            quorum = 2 * n // 3 + 1
            sets = [set(group) for group in combinations(range(n), quorum)]
            self.assertGreater(min(len(left & right) for left in sets for right in sets), (n - 1) // 3)


if __name__ == "__main__":
    unittest.main()
