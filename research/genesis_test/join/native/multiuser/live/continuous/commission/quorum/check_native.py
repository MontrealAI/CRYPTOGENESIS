"""Recheck downloaded native CI evidence, without creating a chain or signing anything."""
import argparse
from collections import Counter
from copy import deepcopy
import io
import json
from pathlib import Path
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'archive_trial'))
from installed import bind
from release import BUILD, check, read, sha

PUBLIC = {
    4: (17059310364, '1268ff54447c08ce033671fc45d217122d487a5b74e1f0aa957618bc64cc8490'),
    7: (17058062886, '009a3a36d84f217e0b9a83b157f08ab01cf6fb29b79a198f842376f99c709c9a'),
}


def files(path, expected, revision):
    data = read(path, 32 << 20)
    check(sha(data) == expected, 'Different Actions ZIP')
    with ZipFile(io.BytesIO(data)) as z:
        names = z.namelist()
        check(len(names) == len(set(names)) == 40 and
              sum(f.file_size for f in z.infolist()) <= 96 << 20, 'Unexpected artifact')
        check(z.read('commit.txt') == (revision+'\n').encode(), 'Source mismatch')
        manifest = [line.split('  ./',1) for line in z.read('SHA256SUMS').decode().splitlines()]
        check(len(manifest) == 39 and {k for _,k in manifest} == set(names)-{'SHA256SUMS'},
              'Incomplete artifact manifest')
        for digest,name in manifest:
            check(sha(z.read(name)) == digest, 'Damaged artifact')
        return {k.removeprefix('sustained/'):z.read(k) for k in names if k.startswith('sustained/')}


def verify(path, count, artifact, expected, revision):
    import reader as native
    from cryptogenesis.genesis_ceremony import verify_native_consents
    from qualification.distributed_peer import leader
    from forward import rows
    from publisher import raw
    native.engine.keyless()
    data = files(path,expected,revision)
    genesis = json.loads(data['genesis/genesis.json'])
    chain = native.StandardNativeLedger(genesis,native.c)
    check(native.browser_access.test_network(chain), 'Require sustained valueless TEST')
    verify_native_consents(chain,json.loads(data['genesis/consents.json']))
    roster = chain.state['validators']
    seats = tuple(sorted(roster))
    quorum = chain.quorum
    report = json.loads(data['report.json'])
    check(len(seats)==count and report['chain_id']==chain.chain_id and report['height']==14, 'Identity')
    ledger = data['ledger.jsonl'].splitlines()
    check(len(ledger)==16 and raw(json.loads(ledger[0]))==
          raw(dict(format='cryptogenesis.archive.v1',genesis=genesis)), 'Archive')
    votes, rotated, ids, cases = Counter(), [], set(), []
    for h in range(1,15):
        seal = json.loads(data[f'seals/{h:08d}.json'])
        block = seal['native_block']
        check(raw(block)==raw(json.loads(ledger[h])), 'Different application certificate')
        if h==2:
            # Do not infer a live result from this lower-layer check. These
            # artifacts do not carry the browser witness/settlement packets.
            try:
                next(rows(io.BytesIO(raw(dict(seals=seal))+b'\n')))
            except ValueError:
                cases.append('seal alone refused by publisher')
            else:
                raise AssertionError('Unwitnessed publication')
            for label in ('missing timeout','below native quorum','below precommit quorum'):
                bad = deepcopy(seal)
                if label=='missing timeout':
                    bad['timeouts'] = []
                else:
                    signatures = (bad['native_block']['certificate'] if label=='below native quorum'
                                  else bad['precommits']['signatures'])
                    while len(signatures)>=quorum:
                        signatures.pop(next(iter(signatures)))
                try:
                    native.verify_certified(chain.fork(),bad)
                except ValueError:
                    cases.append(label)
                else:
                    raise AssertionError(label)
        chain = native.verify_certified(chain,seal)
        check(chain.height==h and raw(chain.state['validators'])==raw(roster), 'Roster changed')
        signers = tuple(sorted(block['certificate']))
        votes[signers] += 1
        if h>1:
            check('validator-2' not in signers, 'Unexpected voter after stop')
        if leader(seats,0,h)=='validator-2':
            check(seal['proposal']['round']>0 and seal['proposal']['validator']!='validator-2',
                  'No replacement proposer')
            rotated.append(h)
        tx, = block['body']['transactions']
        txid = native.transaction_id(tx)
        check(txid not in ids, 'Duplicate transaction')
        ids.add(txid)
        accounts = chain.state['accounts']
        transfers = max(0,h-2)
        balances = {name:[v['balance'],v['nonce']] for name,v in accounts.items()}
        check(balances == dict(payer=[4990-5*transfers,1+transfers],
                               recipient=[5+3*transfers,0],collector=[5+2*transfers,0]),
              'Balance, fee or nonce mismatch')
    check(raw(json.loads(ledger[-1]))==raw(dict(format='cryptogenesis.archive.end.v1',
          chain_id=chain.chain_id,height=chain.height,tip=chain.tip)), 'Archive footer')
    check(chain.tip==report['tip'] and len(votes)>=2 and rotated and
          report['economics']['fees_base_units']['total']=='29', 'Readback')
    return dict(source=revision, artifact=artifact, sha256=expected, native_roster=count,
                quorum=quorum, chain=chain.chain_id, height=chain.height, tip=chain.tip,
                authorized_sets_observed=[dict(votes=k,blocks=n) for k,n in votes.items()],
                changed_proposer_heights=rotated, transactions=len(ids), balances_and_nonces=balances,
                transfers=12, fees=29, refused=cases, same_host_processes=True, physical=False,
                browser_settlement=None, community_authorization=None)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('app',type=Path)
    p.add_argument('four',type=Path)
    p.add_argument('seven',type=Path)
    a = p.parse_args()
    bind(a.app.resolve())
    sys.path.insert(0,str(HERE))
    out = [verify(path,n,*PUBLIC[n],BUILD) for path,n in ((a.four,4),(a.seven,7))]
    check(out[0]['chain'] != out[1]['chain'],'Separate histories required')
    print(json.dumps(out,sort_keys=True,indent=2))


if __name__ == '__main__':
    main()
