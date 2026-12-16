"""Stage only public objects. No signing, generation or enrollment."""
import json
import sys
from pathlib import Path
from check_earned import load
from proof_mirror import local, publish, raw, require

HERE = Path(__file__).resolve().parent
out = Path(sys.argv[1])
out.mkdir(mode=0o700)
if len(sys.argv) == 2:
    data = load(HERE.parent/'evidence/earnings-tail.json.xz')
    report = json.loads((HERE.parent/'evidence/earnings.json').read_bytes())
    require(data['root'] == report['events'][-1]['root'] and data['pins'] == report['pins'], 'Mismatch')
    keys = data['blocks']
    for k, value in keys.items():
        require(k.isalnum() and len(k) == 59, 'Invalid key')
        publish(out/k, value.encode())
    pins = data['pins']
    events = report['events']
else:
    source = Path(sys.argv[2])
    index = json.loads((source/'index.json').read_bytes())
    require(len(index) == 96 and index[0]['cid'] == 'bafkreigg4btqr4nsqs4xh7vedxo4d55cccoogdh47i6ydryhxvjde5uyra'
            and index[-1]['cid'] == 'bafkreiguw54fsd4hiqy2wp3h2oweom6owd3dhbepsk2kpdws3z7qi3e2d4', 'Wrong fixture')
    pins = {k:index[0][k] for k in ('height','tip','head','cid','chain','pin')}
    events = []
    for row in index:
        m = json.loads(local(source/'blocks', row['cid']))
        for k in (row['cid'], m['profile'], m['seals'][-1], m['receipts'][-1], m['checkpoints'][-1]):
            if not (out/k).exists():
                publish(out/k, local(source/'blocks', k))
        events.append(dict(height=row['height'], root=row['cid'], tx=row['id'],
                           receipt=m['receipts'][-1], settlement=row['settlement']))
publish(out/'anchor.json', raw(dict(pins=pins, root=events[-1]['root'], events=events)))
