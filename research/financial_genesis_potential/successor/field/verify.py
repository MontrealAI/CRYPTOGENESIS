"""Check retained pairs and/or generate new signed evidence in disposable local folders."""
from pathlib import Path
import sys,subprocess,hashlib,json,tempfile,argparse,os
assert __debug__
P=Path(__file__).resolve().parent
NAMES=('historical-study','successor')
def pins(path):
    for line in path.read_text().splitlines():
        digest,file=line.split('  ',1)
        assert hashlib.sha256((path.parent/file).read_bytes()).hexdigest()==digest,(path.name,file)
def run(*args):
    return subprocess.check_output([sys.executable,'-IB',*map(str,args)],cwd=P,text=True)
def audit(d):
    assert d.is_dir()
    result=json.loads(run('detached.py',d))
    for n in NAMES:
        print(run('readback.py',n,d).strip(),flush=True)
        row=json.loads((d/n/'record.json').read_bytes())
        assert row['profile']==n
        condensed={k:v for k,v in row.items() if k not in ('archive','states')}
        condensed['states']=[{k:v for k,v in s.items() if k not in ('origin','head','root')} for s in row['states']]
        condensed['heights']=row['archive']['height']
        condensed['refusal_count']=len(row['refusals'])
        result[n].update(condensed)
    assert result['historical-study']['states']==result['successor']['states'][:5]
    return result
def fresh(d,reference):
    for n in NAMES:
        print(run('experiment.py',n,d/n).strip(),flush=True)
        if reference:
            def trace(path):
                return json.loads((path/n/'record.json').read_bytes())['states']
            assert all(a['origin']!=b['origin'] and a['head']!=b['head'] and a['root']!=b['root'] for a,b in zip(trace(d),trace(reference),strict=True))
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--fresh',action='store_true',help='repeat both isolated experiments with newly generated disposable keys')
    args=parser.parse_args()
    for path in [P.parent/'native/PROFILE.sha256',P.parent/'base/protocol/FREEZE.sha256',P/'SOURCE.sha256']:
        pins(path)
    expected=json.loads((P/'results.json').read_bytes())
    retained=P/'retained'
    if retained.exists():
        pins(retained/'SHA256SUMS')
        assert audit(retained)==expected
    if args.fresh or not retained.exists():
        with tempfile.TemporaryDirectory() as name:
            fresh(Path(name),retained if retained.exists() else None)
            assert audit(Path(name))==expected
            print('PASS · Both fresh native Store and wallet experiments match the retained numerical and refusal results.')
    print('PASS · Local TEST under common administration. 2 origins, 14 blocks, 16 reconstructed roots, 348 signature components, 28 refusal checks plus 4 cross-origin refusals. Multi-host HOLD.')
if __name__=='__main__':main()
