"""Historical meter summaries, including exact threshold and omission checks."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from qualification.frontier_uncertain import envelope as audit


def sample(values=()):
    readings = list(values) + ['2500'] * (1440 - len(values))
    return audit.HEADER + ''.join(f'2024-02-29,{i//60:02}:{i%60:02},{v}\n'
                                  for i, v in enumerate(readings)).encode('ascii')


class EnvelopeTests(TestCase):
    def test_exact_thresholds_and_different_kinds_of_loss(self):
        raw = sample(['2500.000001', '2499.999999'] + ['2500'] * 8 + ['2501', '2502', '2499'])
        compact, result = audit.analyze(raw)
        self.assertEqual(compact.splitlines()[1], b'2024-02-29,00:00,2500,2500.000001,1,0.000001,10,3000')
        self.assertEqual(result['storage']['full']['csv_bytes'], len(raw))
        self.assertEqual(result['storage']['envelope']['csv_bytes'], len(compact))
        c = result['caps_w']['2500']
        self.assertEqual(c['full'], dict(blocks=2, minutes=3, excess_wmin='3.000001'))
        self.assertEqual(c['envelope'], c['full'])
        self.assertEqual(c['mean'], dict(blocks=1, minutes=10, excess_wmin='2',
                                        missed_blocks=1, false_blocks=0, missed_minutes=1, false_minutes=8))
        self.assertEqual(c['mean_rounded_w']['missed_blocks'], 2)
        self.assertEqual(c['max_only'], dict(blocks=2, missed_blocks=0, false_blocks=0))
        self.assertEqual(result['caps_w']['2200']['full'], dict(blocks=144, minutes=1440, excess_wmin='432002'))

    def test_sub_microwatt_mean_and_round_half_up(self):
        raw = sample(['2500.000001'] + ['2500'] * 9 + ['2505'])
        compact, result = audit.analyze(raw, [2500])
        self.assertEqual(compact.splitlines()[1], b'2024-02-29,00:00,2500.0000001,2500.000001,1,0.000001')
        c = result['caps_w']['2500']
        self.assertEqual(c['mean']['excess_wmin'], '5.000001')
        self.assertEqual(c['mean_rounded_w']['excess_wmin'], '10')
        self.assertEqual(c['mean_rounded_w']['blocks'], 1)

    def test_flat_equality_zero_and_maximum_supported_load(self):
        raw = sample(['1000000'] + ['0'] * 9)
        compact, result = audit.analyze(raw, [1000000, 2500])
        self.assertEqual(audit.analyze(b'\xef\xbb\xbf' + raw.replace(b'\n', b'\r\n'), [1000000, 2500]),
                         (compact, result))
        self.assertEqual(result['caps_w']['1000000']['envelope']['minutes'], 0)
        self.assertEqual(result['caps_w']['2500']['full']['excess_wmin'], '997500')

    def test_invalid_grid_caps_and_measurements(self):
        raw = sample()
        for malformed in (raw.replace(b'watts', b'kW'), raw[:-8], raw + b'\n',
                          raw.replace(b'00:01', b'00:02', 1), raw.replace(b'02-29', b'02-30', 1),
                          *[raw.replace(b',2500\n', b',' + value + b'\n', 1) for value in (
                              b'', b'-1', b'NaN', b'1e3', b'1000001', b'1.1234567', b'5,8')]):
            with self.assertRaises(ValueError):
                audit.analyze(malformed)
        for caps in ([], [False], [1, 1], [1, 2, 3], [0], [1.5], [1000001]):
            with self.assertRaises(ValueError):
                audit.analyze(raw, caps)

    def test_independent_checker_rejects_serialized_errors(self):
        raw = sample(['2510'])
        rows = list(audit._parse(raw, False))
        compact, _ = audit.analyze(raw, [2500])
        for wrong in (compact.replace(b'2500w', b'2501w'), compact.replace(b'2510', b'2511'),
                      compact.replace(b',1,10\n', b',2,10\n'),
                      compact.replace(b',1,10\n', b',1,11\n'), compact.replace(b'00:00', b'00:01')):
            with self.assertRaises(ValueError):
                audit._audit(rows, [2500], wrong)

    def test_private_cli_defaults_to_stdout_and_cannot_overwrite(self):
        with TemporaryDirectory() as folder, redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()):
            path = Path(folder) / 'day.csv'
            path.write_bytes(sample())
            args = ['envelope', 'analyze', str(path), '--cap', '2000']
            with patch('sys.argv', args):
                audit.main()
                self.assertEqual(list(Path(folder).iterdir()), [path])
                summary = json.loads(out.getvalue())
                target = Path(folder) / 'result'
                args.extend(['--output', str(target)])
                audit.main()
                self.assertEqual(json.loads((target / 'result.json').read_bytes()), summary)
                self.assertEqual(audit.sha256((target / 'envelope.csv').read_bytes()), summary['envelope_sha256'])
                with self.assertRaises(SystemExit):
                    audit.main()
