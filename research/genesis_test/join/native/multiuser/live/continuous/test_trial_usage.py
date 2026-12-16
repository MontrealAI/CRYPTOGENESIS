import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from trial_usage import measure


class Measurements(unittest.TestCase):
    def test_only_original_process_and_descendants(self):
        with TemporaryDirectory() as folder:
            proc=Path(folder)
            for pid,parent,usage in [(32,5,110),(33,32,220),(34,33,330),(41,5,9999)]:
                d=proc/str(pid)
                d.mkdir()
                (d/'stat').write_text(f'{pid} (trial ) process) S {parent} '+'0 '*17+'123')
                (d/'smaps_rollup').write_text(f'Rss: 999 kB\nPss: {usage} kB\nPss_File: 5 kB')
            self.assertEqual(measure(32,123,proc),(3,660))
            self.assertIsNone(measure(32,124,proc))
            self.assertIsNone(measure(87,123,proc))
