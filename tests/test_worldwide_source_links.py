"""Regression checks for the Git objects exposed by worldwide source links."""

import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.worldwide_source_links import SourceLinks, mutable_repository_path


class SourceLinkTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.git("init", "--quiet")
        self.git("config", "user.name", "Local source-link fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        (self.root / "fixture").mkdir()
        self.note = self.root / "historical.md"
        self.note.write_text("See old.txt.\n")
        self.target = self.root / "fixture/guide.md"
        self.target.write_text("historical\n")
        self.old = self.root / "old.txt"
        self.old.write_text("retired reference\n")
        self.base = self.save()
        self.target.write_text("revised\n")
        self.old.unlink()
        self.current = self.root / "new.md"
        self.current.write_text("current source\n")
        self.checkpoint = self.save()
        self.links = SourceLinks(self.root, self.checkpoint, self.base)

    def git(self, *args):
        return subprocess.run(
            ["git", *args], cwd=self.root, capture_output=True, text=True, check=True
        ).stdout.strip()

    def save(self):
        self.git("add", "-A")
        self.git("commit", "--quiet", "-m", "Local source snapshot")
        return self.git("rev-parse", "HEAD")

    def test_new_and_changed_file_link_to_matching_checkpoint(self):
        for file in (self.target, self.current):
            url = self.links.url(file, self.current)
            self.assertIn("/blob/" + self.checkpoint + "/", url)
            self.assertNotIn("/main/", url)
        self.target.write_text("historical\n")
        self.assertIn("/blob/" + self.base + "/", self.links.url(self.target, self.current))
        self.target.write_text("unreviewed edit\n")
        with self.assertRaisesRegex(ValueError, "no immutable source object"):
            self.links.url(self.target, self.current)

    def test_removed_file_requires_matching_historical_referrer(self):
        self.assertIn("/blob/" + self.base + "/", self.links.url(self.old, self.note))
        with self.assertRaisesRegex(ValueError, "no immutable source object"):
            self.links.url(self.old, self.current)

    def test_directory_links_match_the_tracked_subtree(self):
        directory = self.target.parent
        (directory / "untracked-local-file").write_text("local only")
        self.assertIn("/tree/" + self.checkpoint + "/", self.links.url(directory, self.current))
        self.target.write_text("unreviewed edit\n")
        with self.assertRaisesRegex(ValueError, "no immutable source object"):
            self.links.url(directory, self.current)

    def test_mutable_absolute_project_links_are_recognized(self):
        base = "https://github.com/MontrealAI/CRYPTOGENESIS"
        self.assertEqual(
            mutable_repository_path(base + "/blob/main/docs/old%20guide.md#limits"),
            ("docs/old guide.md", "limits"),
        )
        self.assertEqual(mutable_repository_path(base + "/tree/HEAD/examples"), ("examples", ""))
        self.assertEqual(
            mutable_repository_path(
                "https://raw.githubusercontent.com/MontrealAI/CRYPTOGENESIS/main/proof.json"
            ),
            ("proof.json", ""),
        )
        self.assertIsNone(mutable_repository_path(base + "/blob/" + self.base + "/old.txt"))
        self.assertIsNone(mutable_repository_path(base + "/blob/sovereign-testnet-v0.1.0-rc.5/old.txt"))
        self.assertIsNone(
            mutable_repository_path("https://github.com/another/project/blob/main/readme.md")
        )


if __name__ == "__main__":
    unittest.main()
