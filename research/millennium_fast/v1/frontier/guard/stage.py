"""Check a proposed append on stdin and emit a candidate only. Never modify an active release."""
import sys,runpy,json,subprocess
from pathlib import Path
here=Path(__file__).resolve().parent
g=runpy.run_path(str(here/'check.py'))
if len(sys.argv)!=2:sys.exit('usage: python3 -IB stage.py RELEASE_PIN < proposal.json')
try:
    subprocess.run([sys.executable,'-IB',str(here/'check.py'),'--pin',sys.argv[1]],check=True,stdout=subprocess.DEVNULL)
    old=[g['loads'](s) for s in (here/'admissions.ndjson').read_bytes().splitlines()]
    history=g['read'](here.parent/'history.json')
    request=g['loads'](sys.stdin.buffer.read())
    g['exact'](request,'version reviewed action note change study')
    g['need'](request['version'] not in [x['version'] for x in old],'reuse of version')
    row=dict(request,seq=len(old),previous=old[-1]['digest'],historyHead=history[-1]['digest'])
    row['digest']=g['digest'](row)
    g['linked'](old+[row],row['digest'])
    new,approvals=g['derive'](old+[row],history,row['reviewed'])
    print(json.dumps(dict(mode='proposal-only',append=row,proposedInput=new,proposedApprovals=approvals),ensure_ascii=False))
except Exception as e:sys.exit('REFUSED · '+str(e))
