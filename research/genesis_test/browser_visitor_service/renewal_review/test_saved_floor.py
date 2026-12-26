"""Exercise the JS floor from the source transformation. No wallet or grant calls."""
import ast
from pathlib import Path
import shutil
import subprocess
import unittest


class SavedFloor(unittest.TestCase):
    def test_replay_binding(self):
        source = Path(__file__).with_name("review.py").read_text(encoding="utf8")
        parts = [n.value for n in ast.walk(ast.parse(source))
                 if isinstance(n, ast.Constant) and isinstance(n.value, str)]
        floor, = (s for s in parts if s.startswith("const auditedH5="))
        binding, = (s for s in parts if "verifiedFloors.set(" in s)
        self.assertIn("floor(chunks)", binding.split("verifiedFloors.set(",1)[1])
        node = shutil.which("node")
        self.assertIsNotNone(node, "Node.js required for stored wallet regression")
        subprocess.run([node, "--input-type=module"], text=True, input=floor + r"""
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
""", check=True, timeout=30)


if __name__ == "__main__":
    unittest.main()
