"""Check the old h96 chain and the separate Job and synthetic entitlement histories."""
import json
import lzma
from pathlib import Path
import sys
import tempfile
from hashlib import sha256
from project import verify
from proof_mirror import raw, local, require, publish

base, legacy = map(Path,sys.argv[1:])
sys.path.insert(0, str(legacy))
from proofs import retain


def check(name, source, anchor, height, block):
    m = json.loads(local(source, anchor['root']))
    receipt = m['receipts'][block-1]
    report = verify(base, source, anchor, receipt)
    require(report['height']==height and report['proof']['height']==block,'Wrong height')
    print(json.dumps(dict(fixture=name, **report)), flush=True)


anchor = json.loads((base/'station1/h96.json').read_bytes())
require(anchor['root']=='bafkreiguw54fsd4hiqy2wp3h2oweom6owd3dhbepsk2kpdws3z7qi3e2d4','Different h96')
check('mesh1',base/'station1/h96',anchor,96,80)

with tempfile.TemporaryDirectory() as temp:
    source = Path(temp)
    data = (Path(__file__).resolve().parents[2]/'routes/community/evidence/jobs.json.xz').read_bytes()
    require(sha256(data).hexdigest()=='5f233fec5d19888868e157180942aa6c8307a87d91ac4fa560f2759fbd75e4ed','Jobs')
    graph = json.loads(lzma.decompress(data))
    for key, obj in graph['blocks'].items():
        publish(source/key, raw(obj))
    for h in (10,11,12):
        check('jobs',source,graph['info'],12,h)

with tempfile.TemporaryDirectory() as temp:
    data = (legacy/'evidence/history.json.xz').read_bytes()
    require(sha256(data).hexdigest()=='e3b39fd21360e61e5b133f45ee8bcaeefbd574cde2242350c7c744b5358041a9','Legacy')
    source = Path(temp)
    anchor = retain(source,json.loads(lzma.decompress(data)))
    check('legacy',source,anchor,4,3)
    check('legacy',source,anchor,4,4)
