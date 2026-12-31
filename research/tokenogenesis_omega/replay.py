"""Offline deterministic reproduction. Python 3.12+, Node 24. No signing or external writes."""
import hashlib,sys,json,subprocess,tempfile,shutil,os
from pathlib import Path
root=Path(sys.argv[1]).resolve()
here=Path(__file__).resolve().parent
py=sys.executable
if not __debug__ or os.getenv('PYTHONOPTIMIZE'): raise ValueError("assertions required")
def check(file,cmd):
    out=subprocess.check_output(cmd,cwd=root,env=dict(os.environ,PYTHONPATH=str(root),PYTHONDONTWRITEBYTECODE="1"))
    if json.loads(out)!=json.loads((here/file).read_bytes()):
        raise ValueError("observation differs: "+file)
    print("PASS",file)
with tempfile.TemporaryDirectory() as s:
    dest=Path(s)
    stream=dest/'slates.jsonl'
    check('dispatch.json',['node',here/'dispatch.cjs',root,stream])
    for name,cmd in [('verification','check_slates'),('price-certificate','price_certificate'),
                     ('price-controls','test_prices'),('pareto','pareto')]:
        check(name+'.json',[py,'-B',here/(cmd+'.py'),stream])
    for name,cmd in [('frontier','frontier'),('frontier-verification','frontier_verify'),('terms','terms')]:
        check(name+'.json',[py,'-B',here/(cmd+'.py')])
    shutil.copy(here/'selection.py',dest)
    subprocess.run([py,'-B',dest/'selection.py'],cwd=dest,check=True,stdout=subprocess.DEVNULL)
    if json.loads((dest/'selection.json').read_bytes())!=json.loads((here/'selection.json').read_bytes()):
        raise ValueError('different committee result')
    print('PASS selection.json')
    a=json.loads((here/'verification.json').read_bytes())
    b=json.loads((here/'dispatch.json').read_bytes())
    assert hashlib.sha256(stream.read_bytes()).hexdigest()==a['stream_sha256']
    for r in b['cohorts']:
        x=a['cohorts'][str(r['seed'])]
        assert r['slates']==x['slates'] and r['strict']==x['strict_matched'] and r['saved']==x['matched_savings']
        assert r['policies']['fixed']['count']==x['fixed_filled']
        assert r['policies']['leastCash']['count']==x['best_filled'] and r['upperCount']==x['best_upper']
    print('PASS source agreement. No rights or deployment decision.')
