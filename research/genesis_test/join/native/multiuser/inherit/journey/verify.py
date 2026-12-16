"""Check the exact candidate, historical observations and independent replay inputs.

These are regression tests. No access, availability or deployment decision.
"""
from pathlib import Path
import json
import sys
import tempfile

from compose import build
from reconcile import inspect
from audit_reader import check

here = Path(__file__).resolve().parent


def records():
    evidence = here / 'evidence'
    def read(name):
        return json.loads((evidence / (name+'.json')).read_bytes())
    ch = read('chromium-comparison')
    assert len(ch['queries'])==len(ch['results'])==74
    assert ch['results'][20]['execution']['result']==60
    for engine in ('chromium','webkit'):
        comp=read(engine+'-comparison')
        assert comp['wasmtime']=='51.0.0' and comp['interruptedWorker']
        assert comp['nativeDigest']==comp['browserDigest']==ch['nativeDigest'] and not comp['differences']
        assert comp['limit']==ch['limit'] and comp['limit']['abstained']
        assert comp['limit']['native']['execution']['result']==8
        assert all(comp[k]==ch[k] for k in ('strict','bundle','history','state','tip','core','rows','receipts'))
        r=read(engine+'-history')
        assert r['cut']['metrics']['height']==46 and r['resumed']['height']==64
        assert r['extended']['metrics']['requests']-r['resumed']['metrics']['requests']==577
        assert r['extended']['height']==r['cold']['height']==256
        assert r['cold']['found']==r['resumed']['found']==r['extended']['found']
        assert r['cold']['found']['height']==5 and r['cold']['tip']==r['extended']['tip']
        assert r['cold']['metrics']['requests']==770 and r['cold']['metrics']['maxBatch']<=3*1048576
        assert r['cold']['tip']==read('chromium-history')['cold']['tip']
    with tempfile.TemporaryDirectory() as tmp:
        files=build(tmp)
        assert files==read('build')
    print('Two recorded 74-case comparisons, 256-block regressions and rebuilt app match')
    return files


def recheck(folder, dist):
    files=records()
    assert json.loads((folder/'build.json').read_text())==files
    for key in ('run','first','second','anchor'):
        assert (folder/(key+'.json')).read_bytes()==(here/'evidence'/(key+'.json')).read_bytes()
    run=json.loads((folder/'run.json').read_text())
    assert run['before']==run['after']
    assert run['original']['isolated'] and run['cut']['reads']==run['original']['reads']
    assert run['original']['submissions']==3+run['renewals']
    assert run['survivor']['submissions']>0
    for row in run['blocks']:
        h=row['height']
        assert [r['pinned'] for r in row['retained']]==[3*h+2]*(2 if h<=4 else 1)
    report=inspect(folder)
    assert report==json.loads((here/'evidence/reconciliation.json').read_text())
    assert [x['height'] for x in run['cold']]==[3,14,21]
    for cold in run['cold']:
        h=cold['height']
        assert cold['id']==run['blocks'][h-1]['ids'][0]
        assert cold['settlement']==report['events'][h-1]['receipt']
    audited=check(dist,here/'evidence')
    assert audited==json.loads((here/'evidence/reader.json').read_text())
    assert audited['tip']==report['tip']
    print('Reconciled the pinned raw archive and the reader. Field remains closed.')


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Assertions must be enabled')
    if len(sys.argv)==1:
        records()
    else:
        recheck(Path(sys.argv[1]),Path(sys.argv[2]))
