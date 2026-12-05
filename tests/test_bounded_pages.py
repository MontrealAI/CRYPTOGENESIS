"""Exercise byte-driven checkpoint refinement with a small balanced toy ledger."""

import unittest
from unittest.mock import patch

from qualification import adaptive_ranges as ar
from qualification import bounded_pages as bp


class BoundedPageTests(unittest.TestCase):
    def test_byte_budget_refines_below_the_exception_budget(self):
        root = ar.uniform(0, 8)
        for holder in range(0, 8, 2):
            root = ar.transfer(root, holder, holder + 1, 1, 0, authorized=True)

        def record_size(node):
            return len(ar.encode([node.head.wire(), ar.checkpoint(node)]))

        children = ar.split(root)
        limit = max(map(record_size, children))
        self.assertLess(limit, record_size(root))
        self.assertLess(len(ar.checkpoint(root)['exceptions']), bp.PAGE_EXCEPTIONS)
        with patch.object(bp, 'PAGE_BYTES', limit):
            records = list(bp.pages(root))
            replay = bp.verify_pages(root.head, records)
            self.assertEqual(replay['pages'], 2)
            self.assertEqual(replay['root'], root.head.digest)
            self.assertEqual(replay['exceptions'], 8)
            self.assertEqual(replay['max_page_bytes'], limit)

        with self.assertRaisesRegex(ValueError, 'unnecessary noncanonical subdivision'):
            bp.verify_pages(root.head, records)


if __name__ == '__main__':
    unittest.main()
