from pathlib import Path
import sys,shutil
from tempfile import TemporaryDirectory
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared_replay import replay
from common import c
from cryptogenesis.ledger import LedgerError
root=Path(sys.argv[1])
for i in range(6):
    with TemporaryDirectory() as d:
        tmp=Path(d)
        for f in root.iterdir():
            shutil.copyfile(f,tmp/f.name)
        if i<4:
            f=tmp/'finish.json'
            obj=c.read(f)
            if i==0: obj['fault']['denied'].popitem()
            if i==1: obj['fault']['online'].pop()
            if i==2: obj['fault']['restart'][1]=obj['fault']['old_pid']
            if i==3: obj['fault']['closed'].popitem()
            f.write_bytes(c.encode(obj))
        else:
            f=tmp/'blocks.jsonl'
            lines=f.read_bytes().splitlines()
            obj=c.loads(lines[5])
            if i==4: obj['included'].pop()
            if i==5:
                votes=obj['votes']['application']
                role=next(k for k in votes if k not in obj['included'])
                votes[role]=obj['votes']['prevote'][role]
            lines[5]=c.encode(obj)
            f.write_bytes(b'\n'.join(lines)+b'\n')
        try: replay(tmp)
        except (ValueError,LedgerError) as e: print('refused',i,str(e)[:95],flush=True)
        else: raise AssertionError(i)
