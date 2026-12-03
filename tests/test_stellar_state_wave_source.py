from hashlib import sha256
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from unittest import TestCase

from cryptogenesis import wallet
from qualification.native_account_expansion import REVIEWED
from qualification.stellar_state_wave_source import HISTORICAL_PRODUCER, verify_source
from qualification.stellar_state_waves import Waves


ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "docs/evidence/stellar-ordinary-integration/original-state-writer.json"
NAMES = REVIEWED + Waves.reviewed


class StateWaveSource(TestCase):
    def test_historical_producer_and_reviewed_reader_have_distinct_immutable_inputs(self):
        historical = wallet.read_json(SAMPLE)["files"]
        installed = {n: sha256((ROOT / n).read_bytes()).hexdigest() for n in NAMES}
        verify_source(HISTORICAL_PRODUCER, historical, NAMES, ROOT)
        self.assertNotEqual(historical, installed)
        with self.assertRaisesRegex(ValueError, "historical state producer source"):
            verify_source(HISTORICAL_PRODUCER, installed, NAMES, ROOT)
        with self.assertRaisesRegex(ValueError, "installed writer source differs"):
            verify_source("028a1b95df45d8bc2de7025cec5fa8162a96ca09", historical, NAMES, ROOT)

    def test_unqualified_installed_state_pages_fail_with_the_exact_historical_trace(self):
        historical = wallet.read_json(SAMPLE)["files"]
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for name in NAMES:
                (root / name).parent.mkdir(exist_ok=True, parents=True)
                copyfile(ROOT / name, root / name)
            path = root / "cryptogenesis/state_pages.py"
            with path.open("ab") as stream:
                stream.write(b"\n# altered reader storage code\n")
            with self.assertRaisesRegex(ValueError, "installed state reader source"):
                verify_source(HISTORICAL_PRODUCER, historical, NAMES, root)
