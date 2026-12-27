"""Exercise the JS floor from the source transformation. No wallet or grant calls."""
import ast
from pathlib import Path
import shutil
import subprocess
import unittest


class SavedFloor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = Path(__file__).with_name("review.py").read_text(encoding="utf8")
        parts = [n.value for n in ast.walk(ast.parse(source))
                 if isinstance(n, ast.Constant) and isinstance(n.value, str)]
        cls.floor, = (s for s in parts if s.startswith("const auditedH5="))
        cls.binding, = (s for s in parts if "verifiedFloors.set(" in s)
        cls.save, = (s for s in parts if s == "saveFloor(chunks,end.cid)")

    def run_js(self, script):
        node = shutil.which("node")
        self.assertIsNotNone(node, "Node.js required for stored wallet regression")
        subprocess.run([node, "--input-type=module"], text=True, input=self.floor + script,
                       check=True, timeout=30)

    def test_replay_binding(self):
        self.assertIn("floor(chunks)", self.binding.split("verifiedFloors.set(",1)[1])
        self.run_js(r"""
import assert from 'node:assert/strict'
const PROFILE={floor:{tip:'block5'}},key=()=>0,C=/^bafkrei[a-z2-7]{52}$/,need=assert.ok
const ids=[...auditedH5.keys()], next='bafkrei'+'z'.repeat(52)
let saved
const localStorage={getItem:()=>JSON.stringify(saved)}
const chunks=Array.from({length:5},()=>({link:next}))
const record={height:5,version:2,tip:'block5',issued:1798235537,link:next}
saved={height:5,link:next}
assert.throws(()=>floor(chunks))
verifiedFloors.set(chunks,Array(5).fill(record))
floor(chunks)
saved=record
floor(chunks)
assert.equal(ids.length,5)
for (const link of ids) {
  saved={height:5,link}
  floor(chunks)
  saved={...record,link,issued:auditedH5.get(link)}
  floor(chunks)
}
for(saved of [
  {...record,issued:1798235538},
  {...record,tip:'different'},
  {...record,link:ids[4],issued:1798235538},
  {...record,link:ids[4],tip:'different'},
  {...record,version:3},
  {height:5,link:ids[4],version:2},
  {...record,link:[ids[4]],issued:1798235535},
  {height:5,link:'bafkrei'+'x'.repeat(52)},
  {...record,link:ids[4],issued:1798235535},
  {...record,issued:1798235536},
  {...record,height:6},
  {...record,extra:true}
]) assert.throws(()=>floor(chunks))
saved={height:5,link:ids[0]}
verifiedFloors.set(chunks,Array(5).fill({...record,tip:'other'}))
assert.throws(()=>floor(chunks))
verifiedFloors.set(chunks,Array(5).fill({...record,issued:auditedH5.get(ids[0])}))
assert.throws(()=>floor(chunks))
""")

    def replay(self, cases):
        # The row and checkpoint data are synthetic outputs of native replay.
        # Run the actual reader binding and persistence expression, including
        # their reads of the current clock and the latest stored browser floor.
        self.run_js(r"""
import assert from 'node:assert/strict'
const PROFILE={floor:{chain:'fixture',tip:'block5'}}
const key=()=>'saved', C=/^bafkrei[a-z2-7]{52}$/, need=assert.ok
const known=[...auditedH5.keys()].at(-1), start=auditedH5.get(known)
const cid=c=>'bafkrei'+c.repeat(52), renewed=cid('x')
let clock=start, saved=null
Date.now=()=>clock*1000
const localStorage={getItem:k=>{assert.equal(k,'saved');return saved}}
function sample(link=known, issued=start, advance=false) {
  const head=advance?6:5
  const rows=Array.from({length:head},(_,i)=>({receipt:{block_hash:'block'+(i+1)}}))
  const chunks=rows.map((_,i)=>({link:i===4?link:cid('abcdef'[i])}))
  const statements=rows.map((row,i)=>{
    const time=i===4?issued:i===5?start+120:start-1000+i*100
    return {height:i+1,chain_id:'fixture',block_id:row.receipt.block_hash,
            issued_at:time,valid_until:time+60}
  })
  return {rows,chunks,statements,latest:{tip:'block'+head},end:{cid:chunks.at(-1).link}}
}
function bind({chunks,rows,statements,latest}){
  const payload={checkpoints:statements.map(statement=>JSON.stringify({statement}))}
""" + self.binding + r"""
}
function persist({chunks,end}){
  saved=""" + self.save + r"""
  return JSON.parse(saved)
}
function refused(fn) {
  const before=saved
  assert.throws(fn,assert.AssertionError)
  assert.equal(saved,before)
}
""" + cases)

    def test_head_valid_from_issuance_until_exclusive_expiry(self):
        self.replay("""
const h5=sample()
clock=start-1
refused(()=>bind(h5))
clock=start
bind(h5)
assert.equal(persist(h5).issued,start)
clock=start+59
bind(h5)
clock=start+60
refused(()=>bind(h5))
assert.ok(!verifiedFloors.has(h5.chunks) && !floorTimes.has(h5.chunks))
""")

    def test_delayed_save_rechecks_clock_and_link(self):
        self.replay("""
const h5=sample()
bind(h5)
refused(()=>persist({...h5,end:{cid:renewed}}))
clock=start+60
refused(()=>persist(h5))
assert.equal(saved,null)
""")

    def test_return_after_same_height_renewal_and_concurrent_write(self):
        self.replay("""
const original=sample()
bind(original)
const first=persist(original)
assert.deepEqual(first,{version:2,height:5,tip:'block5',link:known,issued:start})
const returning=sample()
bind(returning)
assert.deepEqual(persist(returning),first)
clock=start+1
refused(()=>bind(sample(renewed,start)))
const later=sample(renewed,start+1)
bind(later)
const second=persist(later)
assert.deepEqual(second,{...first,link:renewed,issued:start+1})
// Another tab had already verified the previous head before this save.
refused(()=>persist(returning))
refused(()=>bind(sample()))
const reopened=sample(renewed,start+1)
bind(reopened)
assert.deepEqual(persist(reopened),second)
""")

    def test_chain_binding_for_current_and_historical_rows(self):
        self.replay("""
for(const i of [0,4]){
  const h5=sample()
  h5.statements[i].chain_id='unrelated'
  refused(()=>bind(h5))
  refused(()=>persist(h5))
}
""")

    def test_verified_known_cid_binds_issuance_even_without_local_storage(self):
        self.replay("""
clock=start+1
const h5=sample(known,start+1)
refused(()=>bind(h5))
refused(()=>persist(h5))
""")

    def test_expired_earlier_rows_allowed_only_with_fresh_head(self):
        self.replay("""
const h5=sample()
assert.ok(h5.statements.slice(0,4).every(s=>s.valid_until<=clock))
bind(h5)
persist(h5)
clock=start+120
const h6=sample(known,start,true)
assert.ok(h6.statements[4].valid_until<=clock)
bind(h6)
assert.deepEqual(persist(h6),{version:2,height:6,tip:'block6',link:cid('f'),issued:clock})
clock+=60
refused(()=>bind(sample(known,start,true)))
""")

    def test_current_height_six_cannot_regress_a_retained_height_five(self):
        self.replay("""
clock=start+1
const newer=sample(renewed,start+1)
bind(newer)
persist(newer)
clock=start+120
refused(()=>bind(sample(known,start,true)))
const advanced=sample(renewed,start+1,true)
bind(advanced)
assert.equal(persist(advanced).height,6)
""")


if __name__ == "__main__":
    unittest.main()
