"""Cold read of the original integrated U2 control. No client launch."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import LIB, ComponentCrypto, StandardNativeLedger, c, check, native, pin
from repro import bind_rows
import runner as u4

PINS = dict(sovereign='9231b1e7a56540972d09de30052d58d5c349633bd5a86e3eb8558028ca711ef5',
            ethereum='35ec15b3c392e41603b70a69de1a0c945900e491a991a8dd57375abbb1647af5')


def controls(root):
    check(c.sha(root/'runtime.whl')==c.BUILDS['sovereign']['wheel'],'control build drift')
    for name,digest in PINS.items():
        folder = root/'u2'/name
        check(c.sha(folder/'index.json')==digest and
              u4.inventory(folder,name,True)==c.read(folder/'index.json'),'U2 inventory mismatch')
    folder = root/'u2/sovereign'
    chain = StandardNativeLedger(c.read(folder/'genesis.json'),ComponentCrypto(LIB))
    balances,jobs = native.model(chain.genesis,25)
    pids = c.read(folder/'binding.json')['pids']
    check(len(pids)==len(set(pids))==25,'full-peer placement')
    roles = native.names(25)
    rows = c.read(folder/'rows.json')
    steps,_ = bind_rows(rows,c.offers('payment',0))
    expected = {h:t for row in rows for h,t in zip(row['heights'],row['txs'],strict=True)}
    observed = {}
    with (folder/'certificates.jsonl').open('rb') as tape:
        for height,line in enumerate(tape,1):
            record = c.loads(line)
            seal = record['seal']
            tx, = seal['native_block']['body']['transactions']
            check(pin(tx)==expected[height],'U2 signed action')
            native.duties(chain,seal,record['outboxes'])
            chain = native.check_step(chain,seal,steps[height],balances,jobs)
            check(set(record['states'])==set(roles),'U2 roster')
            for r,pid in zip(roles,pids,strict=True):
                process,h,tip = record['states'][r]
                check(process==pid and height<=h<=len(steps),'U2 peer progress')
                observed.setdefault(h,set()).add(tip)
            check(observed.pop(height,set())<={chain.tip},'U2 divergent head')
    check(chain.height==len(rows)==34 and not jobs and not observed,'incomplete U2 control')
    return dict(index=PINS,roles=25,full_peers=25,tip=chain.tip,payments=len(rows))

