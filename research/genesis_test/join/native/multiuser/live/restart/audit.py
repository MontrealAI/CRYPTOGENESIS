"""Independent native replay of the signed history plus consistency checks on observed UI events."""
import json
import sys
from pathlib import Path
from exercise import raw, cid
from port import replay, digest
from reconcile import inspect


def require(ok, message):
    if not ok:
        raise ValueError(message)


def audit(folder):
    if not __debug__:
        raise RuntimeError('Native reconciliation requires assertions')
    proof = json.loads((folder / 'trial.json').read_bytes())['history']
    report = inspect(folder / 'trial.json')
    notes = json.loads((folder / 'observations.json').read_bytes())
    events = report['events']
    require(len(events) == 9 and report['escrow'] == 0, 'count or obligations')
    expected = ['compute', 'sponsor_account', 'transfer', 'transfer', 'job_commission',
                'job_submit', 'job_review', 'job_accept', 'job_settle']
    require([row['action'] for row in events] == expected, 'action order')
    for row, observed in zip(events, notes['events'], strict=True):
        h = row['height']
        require(row['signers'] == ['seat-a','seat-b','seat-c'], 'not this quorum')
        require(observed['height'] == h and observed['tx'] == row['tx'], 'wrong transaction')
        require(bool(observed.get('sawPending')) == (h not in (1,6,7)), 'pending log')
        manifest = dict(schema='join-native-history-1',profile=cid(raw({
            k:proof[k] for k in ['chain','pin','policy','genesis']})))
        for k in ('seals','checkpoints','receipts'):
            manifest[k]=[cid(raw(x)) for x in proof[k][:h]]
        require(cid(raw(manifest)) == observed['cid'], 'manifest')
        row['cid'] = observed['cid']
    seen = []
    for view in notes['viewer']:
        seen.extend(view['added'])
        require(len(seen)==view['height'] and view['last']==events[len(seen)-1]['settlement'],'viewer')
    require(seen == [row['tx'] for row in events], 'missed, duplicated or shuffled')
    require([v['height'] for v in notes['viewer']]==[1,2,3,4,5,7,8,9], 'gap')
    before = dict(proof, **{k:proof[k][:3] for k in ('seals','checkpoints','receipts')})
    ch, _, rows = replay(before, False, recover=True)
    require(notes['restart']['boundary'] == dict(chain=ch.chain_id, height=3, tip=ch.tip,
        member='seat-a', state=ch.state_commitment(), policy=digest(ch.state['validators']['seat-a'])), 'restart boundary')
    holder = notes['first']['address']
    require(notes['restored']==dict(holder=notes['first'],proof=rows[2]['settlements'][0]),'restored receipt')
    for key, balance, nonce in [('grant',100,0),('first',84,1),('second',70,2)]:
        require(notes[key]==dict(address=holder,balance=balance,nonce=nonce),'wallet')
    require(report['accounts'][holder]==[70,2] and list(rows[2]['accounts'][holder])==[84,1], 'native balances')
    for i, amount in [(2,7),(3,5)]:
        tx=proof['seals'][i]['native_block']['body']['transactions'][0]['body']
        require(tx['actor']==holder and tx['payload']['amount']==amount and
                tx['payload']['to']=='recipient' and events[i]['fees']==9,'transfer')
    require([e['job'][1] for e in events[4:]]==[40,40,40,40,0] and
            events[-1]['job'][0]=='settled','escrow')
    if 'recoveryScope' in notes:
        require(notes['recoveryScope'] ==
            'controller, signing quorum and witness fixture browsers closed and reopened on original certified TEST chain',
            'seat recovery scope')
        require(notes.get('walletRecoveryScope') ==
            'old guest context closed; encrypted export imported into separate clean context',
            'wallet recovery scope')
        require(notes.get('backupRefusals') == 4, 'encrypted backup refusal controls')
        require(notes.get('controllerRecovery') == dict(
            height=3, root=events[2]['cid'],
            scope='controller, three validators and witness fixture re-opened after complete signing shutdown'),
            'controller restart evidence')

        require(notes.get('coldReader') == dict(
            height=9, receipt=events[2]['tx'], proof=events[2]['settlement'],
            scope='controller, signer and original viewer browsers closed; loopback proof server retained'),
            'cold receipt after browser shutdown')
    return report


if __name__ == '__main__':
    print(json.dumps(audit(Path(sys.argv[1])),indent=2))
