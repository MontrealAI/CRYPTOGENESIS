"""Reconcile a private preflight or witnessed run from its full signed prefix."""
from exercise import SHOW,PILOT,cid,raw,sha
from reconcile import inspect
import json,sys
from pathlib import Path
def verify(path,track):
    assert track in ('pilot','show')
    expected=SHOW if track=='show' else PILOT
    check=inspect(path/'trial.json')
    trial=json.loads((path/'trial.json').read_bytes())
    entries=json.loads((path/'entries.json').read_bytes())
    retry=json.loads((path/'retry.json').read_bytes())
    result=[]
    assert entries[0]['track']=='bootstrap' and check['events'][0]['action']=='compute'
    assert retry['queueDuplicates']==4 and sum(retry['id'] in x['ids'] for x in entries)==1
    assert retry['found'] in entries and retry['refused'][0]=='LedgerError'
    owners=['sponsor','alice','bob','recipient']
    manifest={'schema':'join-native-history-1'}
    doc=trial['history']
    manifest['profile']=cid(raw({k:doc[k] for k in ('chain','pin','policy','genesis')}))
    for k in ['seals','checkpoints','receipts']:manifest[k]=[]
    for event,row in zip(check['events'],entries,strict=True):
        h=event['height']
        item=doc['seals'][h-1]['native_block']['body']['transactions'][0]
        tx=item['body']
        for k in ['seals','checkpoints','receipts']:manifest[k].append(cid(raw(doc[k][h-1])))
        assert row['height']==h and cid(raw(manifest))==row['cid']
        assert row['chain']==check['chain'] and row['ids']==[event['tx']]==[sha(raw(item))]
        if row['track']!=track:continue
        name=expected[len(result)]
        action=event['action']
        if ' ' in name:
            who,to,amount=name.split()
            assert action=='transfer' and tx['actor']==owners[int(who)]
            assert tx['payload']['to']==to and tx['payload']['amount']==int(amount)
        else:
            assert action==dict(grant='sponsor_account',replace='replace_validator',growth='admit_capability').get(name,name)
        if name in ('job_commission','job_submit','replace','commerce','job_review','job_accept'):
            assert event['job'][1]==40
        if name=='job_settle':
            assert event['job']==['settled',0]
            assert tx['actor']=='alice' and tx['payload']['input']['job']=='join-qualification'
        if name=='growth':assert trial['states'][h]['storage']['pages']==81
        result.append(dict(**event,cid=row['cid']))
    assert len(result)==len(expected)
    assert len(set(r['tx'] for r in result))==len(expected)
    assert len({r['fees'] for r in result})>=3
    assert sum(e['action']=='job_settle' for e in result)==1
    assert check['escrow']==0
    return dict(track=track,count=len(result),chain=check['chain'],fees=check['fees'],escrow=check['escrow'],
                retry=retry,work=trial['work'],events=result)
if __name__=='__main__':print(json.dumps(verify(Path(sys.argv[1]),sys.argv[2]),indent=2))
