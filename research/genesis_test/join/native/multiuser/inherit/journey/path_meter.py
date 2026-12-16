"""Strict, acyclic i64 blocks and conditional loop-entry metering in TEST only.

No jump opcode is accepted. A loop with no incoming branch executes once.
Validate every path and charge loop-entry checks only on the selected path.
"""
import asyncio
import hashlib
from pathlib import Path
import sys
import tempfile

import block_probe as baseline


def candidate(root):
    baseline.candidate(root)
    path = root/'strict.py'
    source = path.read_text()

    def edit(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise RuntimeError(old)
        source = source.replace(old, new)

    edit("    def segment(i, stop, level):", """    threshold = 2
    def segment(i, stop, level, prefix=0, active=True):
        nonlocal threshold""")
    edit("""                    i,yes = segment(i+3,0x05,level+1)
                    i,no = segment(i,0x0b,level+1)
                    fuel += 2 + (yes if operands is None or operands[local]==0 else no)""",
         """                    left = operands is None or operands[local] == 0
                    split = prefix + fuel + 3
                    i,yes = segment(i+3,0x05,level+1,split,active and left)
                    i,no = segment(i,0x0b,level+1,split,active and not left)
                    fuel += 2 + (yes if left else no)""")
    edit("elif op == 0x02:", "elif op in (0x02, 0x03):")
    edit("No jumps, loops or calls.", "No jumps, back edges or calls.")
    edit("                i, body = segment(i+1,0x0b,level+1)", """                if active and op == 0x03:
                    threshold = max(threshold, 2 + prefix + fuel)
                i, body = segment(i+1,0x0b,level+1,prefix+fuel,active)""")
    edit("return 1+segment(0,None,0)[1]", """cost = 1 + segment(0,None,0)[1]
    return cost, threshold""")
    edit("cost = expression(contract", "cost, threshold = expression(contract")
    edit('if r["fuel"] < 2:', 'if r["fuel"] < threshold:')
    path.write_text(source)
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file()}


def vectors():
    cases = baseline.vectors()
    for expr in ('037e20020b', '200250047e037e42070b0520030b',
                 '200250047e200305037e42070b0b', '2002037e20030b7c',
                 '027e4201037e42020b7c0b', '037e2002037e20030b7c0b',
                 '200250047e20030542010b037e20040b7c',
                 '200250047e037e20032004800b0520030b'):
        cases.append(['deploy',dict(contract=2,module=baseline.program(expr))])
        for args in ((0,4,0),(3,4,1)):
            for fuel in (1,2,3,4,5,6,7,250000):
                cases.append(baseline.migration(expr,args,fuel))
    return cases


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(baseline.compare(Path(sys.argv[1]),Path(sys.argv[2]),Path(tmp),
                                     candidate,vectors,'027e20020c000b'))
