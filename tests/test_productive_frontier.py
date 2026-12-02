from pathlib import Path
from tempfile import TemporaryDirectory
import os
import unittest

from qualification import productive_frontier as study
from sovereign_compute import productive_meter, productive_peak


class ProductiveMeterTests(unittest.TestCase):
    def test_two_raw_sources_match_independent_sqlite(self):
        date,data=study.raw_day('meter')
        observed=productive_meter.measure(data,date); quarters,_=study.conventional(data)
        self.assertEqual(observed['daily_watt_minutes'],1504820)
        self.assertEqual(observed['quarters_watt_minutes'],quarters)
        date,data=study.raw_day('peak');result=productive_peak.peaks(data,date);_,hours=study.conventional(data)
        self.assertEqual(list(zip(range(0,1381,15),result['windows_watt_minutes'])),hours)
        self.assertEqual((result['maximum_watt_minutes'],result['start_minutes_after_midnight']),(290368,[1230]))
        self.assertNotEqual(study.terms('meter')['work_id'],study.terms('peak')['work_id'])

    def test_missing_out_of_order_and_incomplete_are_refused(self):
        date,raw=study.raw_day('meter');all_rows=raw.splitlines(keepends=True)
        first=all_rows[1].rstrip().split(b';')
        observed=[b''.join(all_rows[:-1]),b''.join([all_rows[0],all_rows[2],all_rows[1],*all_rows[3:]]),
                  b''.join([all_rows[0],b';'.join(first[:2]+[b'?'])+b'\n',*all_rows[2:]])]
        for bad in observed:
            with self.assertRaises(ValueError): productive_meter.measure(bad,date)

    def test_all_tied_hourly_windows_are_reported(self):
        date='3/10/2010'
        readings='Date;Time;Global_active_power\n'+''.join(f'{date};{i//60:02}:{i%60:02}:00;1.000\n' for i in range(1440))
        result=productive_peak.peaks(readings.encode('ascii'),date)
        self.assertEqual(result['maximum_watt_minutes'],60000)
        self.assertEqual(result['start_minutes_after_midnight'],list(range(0,1381,15)))

    @unittest.skipUnless(os.environ.get('SOV_FRONTIER_SOURCE'), 'provide the separately source-pinned public HARNESS')
    def test_retention_and_cold_refusal_of_changed_physical_output(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'packet'; source=Path(os.environ['SOV_FRONTIER_SOURCE'])
            result=study.build(path,source); self.assertEqual(study.verify(path,source),result)
            (path/'peak-result.json').write_text('{}\n')
            with self.assertRaises(ValueError): study.verify(path,source)
