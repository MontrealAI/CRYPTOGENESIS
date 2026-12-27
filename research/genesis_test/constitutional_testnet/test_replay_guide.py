"""Keep the two trust anchors in the recovery guide bound to the executable."""
from pathlib import Path
import unittest

from replay_fixture import FIXTURE, RUNTIME


class ReplayGuide(unittest.TestCase):
    def test_historical_trust_comes_from_pinned_manifest(self):
        page = Path(__file__).with_name("NATIVE-REPLAY.md").read_text(encoding="utf-8")
        self.assertIn(f"| pins.json | `{FIXTURE}` |", page)
        self.assertIn(f"| Runtime manifest / Manifeste | `{RUNTIME}` |", page)
        trust, = (line for line in page.splitlines() if line.startswith("| retained/trust.json |"))
        self.assertNotIn("$(", trust)
        self.assertIn("`pins.json`", trust)
        self.assertIn("`trust`", trust)
        self.assertIn(f'if sha256(raw).hexdigest() != "{FIXTURE}":', page)


if __name__ == "__main__":
    unittest.main()

