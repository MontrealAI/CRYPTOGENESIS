from unittest import TestCase
from unittest.mock import Mock
from fresh_h45_operator import Operator


class Independent(TestCase):
    def setUp(self):
        self.op=Operator.__new__(Operator)
        self.op.plan=dict(run='a'*64,stop=dict(at=999))
        self.op._locked=None
        self.op.independent=Mock(return_value='b'*64)

    def test_disagreement(self):
        with self.assertRaises(ValueError):
            self.op.locked_receipt='c'*64
        self.assertIsNone(self.op.locked_receipt)

    def test_consumed(self):
        self.op.locked_receipt='b'*64
        self.op.independent.assert_called_once_with('locked','a'*64,999)
        with self.assertRaises(ValueError):
            self.op.locked_receipt='b'*64
