"""Replay only. Put the trusted NODE kit on PYTHONPATH and pass a separate pin.
No private material, new signatures, external peers or independent verdicts.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing
import sys
import json
import engine
from cryptogenesis import archive, codec, sdk, submission, wallet_network
from qualification.unified_rules import StandardNativeLedger
from test_job_cycle import check, contract, CONFIG, BALANCES


def replay(feed,lab,inputs,expected):
    engine.keyless()
    engine.StandardCrypto.generate=engine.readonly
    profile=engine.read(feed/'profile.json')
    first=engine.read(feed/'1.json')
    head=engine.read(feed/'head.json')
    check(engine.digest(dict(profile=profile,first=first,head=head))==expected,'wrong external history pin')
    g=profile['genesis']
    check(g['native_compute']==CONFIG and {k:v['balance'] for k,v in g['accounts'].items()}==BALANCES,
          'unsupported opening')
    identity=dict(profile=profile,pin=wallet_network.profile_pin(profile),archive=True,
                  first=engine.digest(first),origin=engine.digest(head))
    plan=contract(lab,inputs)
    with TemporaryDirectory() as tmp:
        dbpath=Path(tmp)/'state.sqlite'
        with closing(engine.connect(dbpath,create=True)) as db:
            node=engine.Node(db,identity)
            node.sync(feed)
        with closing(engine.connect(dbpath)) as db:
            node=engine.Node.load(db)
            chain=node.chain
            check(chain.height==len(node.seen)==12 and node.moves['seat-aa']['first_vote']==3,'history')
            check(chain.state['compute']['jobs']==plan,'Lab commitment mismatch')
            check(sdk.native_supply(chain)['total']=='300','conservation')
            final={k:[v['balance'],v['nonce']] for k,v in chain.state['accounts'].items()}
            check(final=={'fees':[39,0],'sponsor':[2,5],'recipient':[7,0],'reader-a':[69,2],
                          'reader-b':[69,2],'review':[54,2],'judge':[60,0]},'net balances or nonces')
            blocks=[]
            receipts=[]
            queue=Path(tmp)/'intake'
            queue.mkdir(mode=0o700)
            pool=submission.TransactionPool(queue,chain.chain_id)
            parent=StandardNativeLedger(g,engine.StandardCrypto())
            for h in range(1,13):
                block=engine.read(feed/f'block-{h}.json')
                check(block==engine.read(feed/f'seal-{h}.json')['native_block'],'unequal block copies')
                item,=block['body']['transactions']
                txid=submission.transaction_id(item)
                check(node.seen[txid]==h,'wrong inclusion')
                if h in (6,11):
                    check(item['body']['payload']['action']=='job_settle','wrong action')
                    pool.submit(item,parent)  # deliberately discard acknowledgment
                    pool=submission.TransactionPool(queue,chain.chain_id)
                    check(pool.submit(item,parent)['state']=='queued','lost outstanding transaction')
                parent.commit(block)
                blocks.append(block)
                check(sdk.native_supply(parent)['job_escrow']==('15' if h in (1,2,3,4,5,7,8,9,10) else '0'),
                      'escrow at '+str(h))
                if h in (6,11):
                    check(not pool._plans(parent,blocks,reserve=False,count=1),'unnecessary repeat')
                    original=pool.receipt(txid)
                    pool=submission.TransactionPool(queue,chain.chain_id)
                    check(pool.submit(item,parent)==original==dict(id=txid,state='certified',admitted_height=h-1,
                          included_height=h,included_block=parent.tip),'retry changed settlement')
                    receipts.append(dict(job=item['body']['payload']['input']['job'],id=txid,h=h,
                                         receipt=engine.sha(node.receipt(txid))))
            other=archive.verify_archive(feed/'history.jsonl',expected_chain_id=chain.chain_id,
                    expected_tip=chain.tip,crypto=engine.StandardCrypto(),ledger_type=StandardNativeLedger)
            check(other.state==parent.state==chain.state,'archive mismatch')
            for row in receipts:
                check(engine.sha(node.receipt(row['id']))==row['receipt'],'changed receipt')
            return dict(scope='private TEST, one administrator, simulated decisions',independent_acceptance=False,
                chain=chain.chain_id,tip=chain.tip,root=chain.state_commitment(),height=chain.height,pin=expected,
                receipts=receipts,balances_and_nonces=final,supply=sdk.native_supply(chain),signing=False)


if __name__=='__main__':
    print(json.dumps(replay(*map(Path,sys.argv[1:4]),sys.argv[4]),sort_keys=True,indent=2))
