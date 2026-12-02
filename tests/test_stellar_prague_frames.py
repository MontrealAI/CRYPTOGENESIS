"""Guard SS-07's synchronous entry/return proof before admitting a reported depth."""
import unittest

from qualification.prague_frames import checked_trace


class TraceEvidence(unittest.TestCase):
    def test_ordered_nested_returns_bound_depth_and_emitter(self):
        address, topic = "a1"*20, "c2"*32
        rows = [{"address":address,"topics":[topic],"data":f"{depth:064x}{close:064x}"}
                for depth,close in ([(d,0) for d in range(1,11)]+[(d,1) for d in range(10,0,-1)])]
        self.assertEqual(checked_trace(rows,address,topic,10),20)
        shuffled = rows[:]
        shuffled[10],shuffled[11] = shuffled[11],shuffled[10]
        for invalid in (rows[1:],rows+rows,shuffled,[{**rows[0],"address":"00"*20},*rows[1:]]):
            with self.assertRaises(ValueError):
                checked_trace(invalid,address,topic,10)
        with self.assertRaises(ValueError):
            checked_trace([],address,topic,13)
