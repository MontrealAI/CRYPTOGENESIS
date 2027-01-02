"""Private synthetic laboratory worker. Reads one framed message at a time."""
import os,socket,sys
from .journal import *
def send(result):
    sys.stdout.buffer.write(canonical(result)+b'\n')
    sys.stdout.flush()
def main(name,mode):
    members=V+['V8']
    check((ROLE=='NODE' and name in members) or (ROLE=='WALLET' and name=='W'),'role')
    c=OpenSSLCrypto()
    home=Path('/data')
    names=[name] if name in members else BASE+G
    keys={}
    if mode=='new':
        check(not any(home.iterdir()),'used storage')
        for a in names:
            keys[a]=wallet.new_keys(c,L.PQ_ONLY_ALGORITHMS)
            wallet.save_wallet(home/a,keys[a])
    elif mode=='resume':
        for a in names:keys[a]=wallet.load_wallet(home/a,c)
    else:check(mode=='observe','mode')
    pol={a:L.make_policy(k.values()) for a,k in keys.items()}
    info={f:os.readlink('/proc/self/ns/'+f) for f in ['user','pid','mnt','uts','net']}
    send(dict(role=ROLE,host=socket.gethostname(),namespaces=info,policies=pol,version=sys.version.split()[0]))
    db=None
    for line in sys.stdin.buffer:
        try:
            q=loads(line)
            op=q['op']
            if op=='start':
                check(db is None,'already started')
                g=q['g']
                check(digest('necessity-test-genesis',g)==q['origin'],'origin')
                b=g['base']
                check(not pol or (pol[name]==(g['catalog']['standby'] if name=='V8' else b['validators'][name]) if name in members else
                      g==make(pol,b['validators'],g['catalog'])),'roster')
                db=Journal(home,g,name,c,q.get('floor'),mode!='resume')
                val=pin(db.l)
            else:
                check(db is not None,'not initialized')
                l=db.l
                if op=='commit':
                    val=db.commit(q['block'],q.get('crash'))
                elif op=='handover':val=handover(l,q['suggestions'],q['preferred'],q['number'])
                elif op=='carry':val=[dict(body=e['req']['body'],proof=e['req']['proof']) for s,e in db.ballots.items() if s[1]]
                elif op=='view':val=snapshot(l)
                elif op=='export':val=db.records[q['height']-1]
                elif op=='receipt':val=db.receipt(q['txid'])
                elif op=='ballot':
                    check(mode!='observe' and name in members,'observer only')
                    val=db.vote(q['req'],keys[name],q.get('crash'))
                elif op=='propose':
                    val=l.prepare_block([q['tx']])
                elif op=='endorse':
                    check(mode!='observe' and name in ['V5','V8','W'] and q['head']==pin(l),'endorser')
                    val=endorse(l,keys)
                elif op=='action':
                    check(name=='W' and mode!='observe' and q['head']==pin(l),'wallet head')
                    act=q['action']
                    env=l.approvals(act)
                    m.transition(l.book,l.tip,env)
                    body=l.order(act)
                    val=dict(body=body,signatures={r:wallet.sign_message(c,keys[account(r)],sign_bytes(r,body))
                              for r in env['assents'] if r!='R4'})
                elif op=='pay':
                    check(name=='W' and mode!='observe' and q['head']==pin(l),'wallet head')
                    a='worker1'
                    to=wallet_sdk.recipient(wallet_sdk.address(l.chain_id,'worker3'),l.chain_id,verified_ledger=l)
                    amount=wallet_sdk.parse_display_amount('2.000000001',9)
                    body=wallet_sdk.prepare(l,'transfer',a,dict(to=to,amount=amount),valid_for=1)['review']['transaction']
                    val=L.envelope(body,wallet.sign_message(c,keys[a],L.tx_message(body)))
                    l.prepare_block([val])
                else:raise ValueError('no such route')
            send(dict(ok=True,value=val,floor=db.floor()))
        except (ValueError,m.Refusal,KeyError,TypeError,IndexError,AttributeError) as e:
            send(dict(ok=False,error=str(e)[:180]))
if __name__=='__main__':main(*sys.argv[1:])
