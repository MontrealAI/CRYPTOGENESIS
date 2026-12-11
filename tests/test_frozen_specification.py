from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase

from scripts import check_frozen_specification as guard


class FrozenSpecificationTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git("init", "-q")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "user.name", "Disposable fixture")
        self.put("README.md", "Original commitment\n")
        self.put("README.fr.md", "Engagement original\n")
        self.put("docs/evidence/archive.bin", "immutable receipt")
        self.put("scripts/public_gateway.py", "# frozen generator\n")
        self.put("examples/example.py", "# original example\n")
        self.put("cryptogenesis/implementation.py", "# old product\n")
        self.original = self.commit()
        self.put("README.md", "Original commitment\nPreviously added branding\n")
        self.frozen = self.commit()

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), *args]).decode().strip()

    def put(self, path, content):
        item = self.root / path
        item.parent.mkdir(parents=True, exist_ok=True)
        item.write_text(content, encoding="utf-8")

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def check(self, head, **rendered):
        tree = self.git("rev-parse", head + "^{tree}")
        merge = self.git("commit-tree", tree, "-p", self.original, "-p", head, "-m", "fixture merge")
        return guard.review(self.root, candidate=merge, base=self.original, head=head,
                            canonical=self.original, frozen=self.frozen, **rendered)

    def test_product_change_does_not_rewrite_specification(self):
        self.put("cryptogenesis/implementation.py", "# actual new product\n")
        report = self.check(self.commit())
        self.assertTrue(report["post_freeze_zero_drift"])
        self.assertFalse(report["tracked_specification_zero_drift"])
        self.assertEqual([x["path"] for x in report["pre_freeze_differences_requiring_disposition"]], ["README.md"])
        self.assertFalse(report["independent_baseline_accepted"])
        self.assertFalse(report["merge_authorized"])
        self.assertFalse(report["publication_authorized"])

    def test_canonical_restore_requires_actual_equal_rendered_output(self):
        self.put("README.md", "Original commitment\n")
        head = self.commit()
        self.assertFalse(self.check(head)["zero_drift"])
        self.put("baseline-site/index.html", "same output")
        self.put("candidate-site/index.html", "same output")
        rendered = {"before": self.root / "baseline-site", "after": self.root / "candidate-site"}
        report = self.check(head, **rendered)
        self.assertTrue(report["zero_drift"])
        self.assertEqual(report["canonical_drift"], [])
        self.put("candidate-site/index.html", "a changed commitment")
        report = self.check(head, **rendered)
        self.assertTrue(report["tracked_specification_zero_drift"])
        self.assertFalse(report["zero_drift"])
        self.assertEqual(report["rendered_site"]["changes"][0]["path"], "index.html")

    def test_undisposed_evidence_addition_is_drift(self):
        self.put("README.md", "Original commitment\n")
        self.put("docs/evidence/unreviewed.json", "{}")
        report = self.check(self.commit())
        self.assertFalse(report["tracked_specification_zero_drift"])
        self.assertEqual([entry["path"] for entry in report["canonical_drift"]], ["docs/evidence/unreviewed.json"])

    def test_add_delete_rename_and_generator_changes_are_detected(self):
        self.put("README.fr.md", "Changed")
        (self.root / "examples/example.py").rename(self.root / "examples/new.py")
        self.put("scripts/public_gateway.py", "# changed generator")
        self.put("docs/new.md", "new statement")
        report = self.check(self.commit())
        self.assertFalse(report["post_freeze_zero_drift"])
        found = {x["path"]: x["change"] for x in report["post_freeze_drift"]}
        self.assertEqual(found, {"README.fr.md": "modified", "docs/new.md": "added",
                                 "examples/example.py": "deleted", "examples/new.py": "added",
                                 "scripts/public_gateway.py": "modified"})

    def test_archive_change_and_mode_change_are_detected(self):
        self.put("docs/evidence/archive.bin", "different receipt")
        path = self.root / "examples/example.py"
        path.chmod(0o755)
        report = self.check(self.commit())
        found = {x["path"]: x for x in report["post_freeze_drift"]}
        self.assertIn("docs/evidence/archive.bin", found)
        self.assertEqual(found["examples/example.py"]["candidate"]["mode"], "100755")

    def test_head_is_not_a_prospective_merge(self):
        with self.assertRaisesRegex(ValueError, "prospective merge"):
            guard.review(self.root, candidate=self.frozen, base=self.original, head=self.frozen,
                         canonical=self.original, frozen=self.frozen)

    def test_symbolic_commit_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "exact full Git commit"):
            guard.review(self.root, candidate="HEAD", base=self.original, head=self.frozen,
                         canonical=self.original, frozen=self.frozen)
