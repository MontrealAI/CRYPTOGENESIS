"""Optional regression for the real JS floor logic using the existing synthetic harness."""
import unittest
import test_saved_floor as base


class SavedSameSecond(unittest.TestCase):
    def test_advance_then_reject_older_height_at_same_second(self):
        base.SavedFloor.setUpClass()
        base.SavedFloor().replay("""
const initial=sample()
bind(initial)
persist(initial)
clock=start+1
const h5=sample(renewed,clock)
bind(h5)
persist(h5)
const h6=sample(renewed,clock,true)
h6.statements[5]={...h6.statements[5],issued_at:clock,valid_until:clock+60}
bind(h6)
assert.deepEqual(persist(h6),{version:2,height:6,tip:'block6',link:cid('f'),issued:clock})
const h7=structuredClone(h6)
h7.chunks.push({link:cid('g')})
h7.rows.push({receipt:{block_hash:'block7'}})
h7.statements.push({...h6.statements[5],height:7,block_id:'block7'})
h7.latest.tip='block7'
h7.end.cid=cid('g')
bind(h7)
assert.deepEqual(persist(h7),{version:2,height:7,tip:'block7',link:cid('g'),issued:clock})
refused(()=>persist(h6))
refused(()=>bind(h5))
refused(()=>bind(initial))
""")


if __name__ == "__main__":
    unittest.main(verbosity=2)
