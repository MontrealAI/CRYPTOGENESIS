from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from qualification import civilization_campaign as campaign


class CampaignJournalTests(unittest.TestCase):
    def setUp(self):
        self.work = TemporaryDirectory()
        self.addCleanup(self.work.cleanup)
        self.root = Path(self.work.name) / "history"
        self.terms = Path(self.work.name) / "terms.json"
        self.terms.write_bytes(b'{"scope":"valueless-test"}')

    def append(self, stage, outcome, previous, fields=None):
        roles = fields if fields is not None else campaign.STAGES[stage]
        return campaign.append(self.root, "test-campaign", stage, outcome,
                               {name: self.terms for name in roles}, previous)["head_sha256"]

    def test_compare_and_append_and_independently_held_tip(self):
        first = self.append("freeze", "observed", None)
        self.assertEqual(self.append("freeze", "observed", None), first)
        with self.assertRaisesRegex(ValueError, "stale"):
            self.append("fund", "observed", "a" * 64)
        with self.assertRaisesRegex(ValueError, "stage"):
            self.append("reward", "observed", first)
        funded = self.append("fund", "observed", first)
        self.assertEqual(campaign.verify(self.root, funded)["next_stage"], "build")
        with self.assertRaisesRegex(ValueError, "checkpoint"):
            campaign.verify(self.root, first)
        (self.root / "events/00000001.json").unlink()
        with self.assertRaisesRegex(ValueError, "checkpoint"):
            campaign.verify(self.root, funded)

    def test_independent_conflicting_actor_actions_have_one_winner(self):
        first = self.append("freeze", "observed", None)
        other = Path(self.work.name) / "alternative"
        other.write_bytes(b"alternative commitment")

        def attempt(path):
            try:
                return campaign.append(self.root, "test-campaign", "fund", "observed",
                                       {"funded_head": path, "native_history": self.terms}, first)
            except ValueError:
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(attempt, (self.terms, other)))
        winners = [r for r in results if r is not None]
        self.assertEqual(len(winners), 1)
        self.assertEqual(campaign.verify(self.root, winners[0]["head_sha256"])["events"], 2)

    def test_inconclusive_review_allows_terminal_resolution_only(self):
        head = None
        for stage in ("freeze", "fund", "build"):
            head = self.append(stage, "observed", head)
        refused = self.append("review", "inconclusive", head, {"adverse"})
        with self.assertRaisesRegex(ValueError, "stage"):
            self.append("reward", "observed", refused)
        closed = self.append("resolve", "observed", refused, campaign.REFUND)
        self.assertIsNone(campaign.verify(self.root, closed)["next_stage"])

    def test_full_chain_accepts_only_the_referenced_bytes(self):
        head = None
        for stage in campaign.ORDER:
            verdict = "observed" if stage in campaign.OBSERVATIONS else "accepted"
            head = self.append(stage, verdict, head)
        self.assertEqual(campaign.verify(self.root, head)["stage"], "close")
        evidence = next((self.root / "objects").glob("[a-f0-9]*"))
        evidence.write_bytes(b"modified public evidence")
        with self.assertRaisesRegex(ValueError, "differs"):
            campaign.verify(self.root, head)

    def test_rejects_replacement_and_nonregular_inputs(self):
        first = self.append("freeze", "observed", None)
        self.terms.write_text("changed terms")
        with self.assertRaisesRegex(ValueError, "different retry"):
            self.append("freeze", "observed", None)
        with self.assertRaisesRegex(ValueError, "lacks required"):
            self.append("fund", "observed", first, {"native_history"})
        with self.assertRaises(ValueError):
            campaign.verify(self.root, first, 1)
