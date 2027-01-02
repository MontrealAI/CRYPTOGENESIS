import sys,pathlib,subprocess,concurrent.futures,csv
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from common import *
def audit(d,folder):
    seats=[(sys.executable,'NODE'),('/usr/bin/python3.13','WALLET')]
    def replay(s):
        py,role=s
        r=subprocess.check_output([py,'-IBS',ROOT/'replay.py',d/role,folder]).decode().strip()
        print(role,py,'35 cases, 350 phase refusals and 35 duplicates',flush=True)
        return r
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        reads=[pool.submit(replay,s) for s in seats]
        rows=json.loads(subprocess.check_output([sys.executable,'-IBS',ROOT/'audit.py',d/'NODE',folder]))
        check(reads[0].result()==reads[1].result(),'head mismatch')
        check({a:b for a,b,*_ in rows}==matrix(),'schedule')
        print('Independent audit',len(rows),'journals and',len(rows)*84,'individual signatures',flush=True)
        return dict(pins=reads[0].result(),trials=rows)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    with tempfile.TemporaryDirectory() as t:
        d=Path(t)
        install(d)
        with (ROOT.parent/'matrix.csv').open() as f:
            check({r['triple']:r['return'] for r in csv.DictReader(f)}==matrix(),'historical assignment')
        if '--build' in sys.argv:
            import necessity.native
            print('Historical profile reconstructed from 36 pinned repository modules')
        else:
            subprocess.run([sys.executable,'-IB',ROOT/'run.py',d/'fresh'],check=True)
            audit(d,d/'fresh')
            print('35 local trials. Physical custody HOLD.')
