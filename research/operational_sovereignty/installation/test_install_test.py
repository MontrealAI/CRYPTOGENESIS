"""Public checks. Run this file directly from the review checkout."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from install_test import check_pins
from review_binding import audit_review, check_vectors, digest, EDITION
from wheels import kit, KITS, WHEEL, FOUNDER, install, guard, wheel, check_edition


class Boundaries(unittest.TestCase):
    def test_wrong_edition_before_execution(self):
        with TemporaryDirectory() as d:
            p = Path(d)/'review.zip'
            p.write_bytes(b'legacy or unsupported archive')
            with self.assertRaisesRegex(ValueError,'wrong bytes'):
                audit_review(p)

    def test_matching_model_and_edition(self):
        declaration = f'EDITION = "{EDITION}"\n'
        check_edition(declaration.encode())
        for other in ['', 'EDITION = "other"', declaration + declaration]:
            with self.assertRaisesRegex(ValueError, 'wrong model edition'):
                check_edition(other.encode())

    def test_restoration_capacity_and_affirmative_votes(self):
        # Synthetic arithmetic. No proposal material or observation is required.
        base = dict(variant='synthetic', full='5', stricter='0', permanent='2',
                    alternates='0', excluded='1', requested='1', return_after='0',
                    fresh_yes='3', threshold='4', structural_before='3', shortfall='1',
                    filled='1', available_now='3', disposition='repaired', vote_test='capacity_short')
        returned = dict(base, variant='returned', return_after='1', available_now='4',
                        vote_test='votes_short')
        supported = dict(returned, variant='approved', fresh_yes='4', vote_test='votes_met')
        check_vectors([base, returned, supported])
        for changed in [dict(base, requested='2'), dict(base, available_now='4'),
                        dict(returned, vote_test='votes_met'), dict(base, fresh_yes='4'),
                        dict(returned, return_after='2'), dict(supported, structural_before='2')]:
            with self.assertRaises(ValueError):
                check_vectors([changed])

    def test_different_checkpoint(self):
        with TemporaryDirectory() as d:
            p = Path(d)/'checkpoint.json'
            p.write_bytes(b'{}')
            pin = digest(p.read_bytes())
            p.write_bytes(b'{"alternate":true}')
            with self.assertRaisesRegex(ValueError,'wrong bytes'):
                check_pins(p.parent, pin)

    def test_wrong_role_kit(self):
        with TemporaryDirectory() as d:
            folder = Path(d)
            (folder/'SOVEREIGN-NODE-RC9-531461ada348-TEST.zip').write_bytes(b'not approved')
            with self.assertRaisesRegex(ValueError,'wrong bytes'):
                kit(folder, 'NODE')

    def test_wrong_wheel(self):
        with self.assertRaisesRegex(ValueError, 'unrecognized input'):
            wheel(b'not the TEST wheel',None,None)

    def test_both_pinned_kits(self):
        root = Path(__file__).resolve()
        locations = [root.parents[1]/'inputs',root.parents[3]/'docs/test-y/downloads']
        kits = next((p for p in locations if p.is_dir()), None)
        self.assertIsNotNone(kits, 'need pinned NODE and WALLET ZIPs')
        for role in KITS:
            with self.subTest(role=role), TemporaryDirectory() as d:
                filename, payload, report = kit(kits,role)
                self.assertEqual(digest(payload), WHEEL)
                if role=='NODE':
                    self.assertEqual(report['base_register'],dict(clause_count=158,schedule_count=10,
                                                                  accepted_full_clauses=0))
                site,count=install(Path(d),filename,payload)
                self.assertEqual(count,1030)
                module=site/'cryptogenesis/founder_authority.py'
                original=module.read_bytes()
                self.assertEqual(digest(original),FOUNDER)
                replacement=guard(original)
                self.assertIn(b'INDEPENDENT_MANDATE_ADMISSION_UNAVAILABLE',replacement)
                with self.assertRaisesRegex(ValueError,'unrecognized legacy module'):
                    guard(replacement)
                self.assertEqual(module.read_bytes(),original)


if __name__=='__main__':
    unittest.main()
