import json
from pathlib import Path
import tempfile
import unittest

import host
import replay
import pilot
import ladder


class Package(unittest.TestCase):
    def test_inventory_excludes_private_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for name in replay.COMMON:
                (root/name).write_text('{}')
            public=root/'work/public'
            public.mkdir(parents=True)
            for system,names in replay.PUBLIC.items():
                for name in names:
                    (public/name).write_text('{}')
                (root/'log').write_text('excluded')
                (public/'other').write_text('excluded')
                items=replay.inventory(root,system)
                self.assertNotIn('log',items)
                self.assertNotIn('work/public/other',items)
                self.assertEqual(len(items),len(names)+len(replay.COMMON))
                indirect=public/names[0]
                indirect.unlink()
                indirect.symlink_to(root/'log')
                with self.assertRaisesRegex(ValueError,'indirect'):
                    replay.inventory(root,system)

    def test_wrong_anchor_before_readback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            pilot.write(root/'keyless.json',{})
            with self.assertRaisesRegex(ValueError,'inventory pin'):
                replay.replay(root,'0'*64)

    def test_published_other_host_refusal(self):
        doc=json.loads((pilot.HERE/'screening.json').read_bytes())
        self.assertEqual(doc['limits'],host.LIMITS)
        self.assertIn('ubuntu', doc['holds'])
        self.assertIn('initial_free',doc['holds'])
        self.assertIs(doc['dispatch'],False)

    def test_historical_seven_is_excluded(self):
        doc=json.loads((pilot.HERE/'native_result.json').read_bytes())
        self.assertFalse(doc['comparison_credit'])
        self.assertEqual(doc['totals'],dict(assigned=174, performed=174, included=144, unknown=0, missed=0))
        for field,count in doc['totals'].items():
            self.assertEqual(sum(row[field] for row in doc['per_identity'].values()),count)
        self.assertEqual(doc['terminal']['height'],47)
        self.assertTrue(all(r['status']=='HOLD_UNMEASURED' for r in ladder.manifest()['cells']))


if __name__ == '__main__':
    unittest.main()
