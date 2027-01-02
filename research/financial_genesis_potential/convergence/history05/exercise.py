from common import *
import concurrent.futures,signal,subprocess,fcntl
from isolation import isolated
def run(d,out,tag,seat,sites):
    import necessity.native as N
    V=N.V
    lost=['V'+x for x in tag];alive=[x for x in V if x not in lost]
    allnames=V+['W']
    out.mkdir(exist_ok=True)
    nodes={};floor={};meta={};events=[];blocks=[]
    pool=concurrent.futures.ThreadPoolExecutor(6)
    def fan(names,f):return dict(zip(names,pool.map(f,names)))
    def boot(a,mode='new',path=None):
        home=path or d/('db'+a)
        if mode!='resume':home.mkdir(mode=0o700)
        p=isolated(sites/('WALLET' if a=='W' else 'NODE'),home,a,mode)
        nodes[a]=p
        hello=json.loads(p.stdout.readline())
        if mode=='new':meta[a]=hello
        else:check(hello['policies']==(meta[a]['policies'] if mode=='resume' else {}),'role changed')
        return hello['policies']
    def rpc(a,op,expect=None,**kw):
        p=nodes[a]
        p.stdin.write(N.canonical(dict(op=op,**kw))+b'\n');p.stdin.flush()
        raw=p.stdout.readline()
        if kw.get('crash'):
            check(not raw and p.wait(timeout=20) in [71,72],'did not exit at cut')
            del nodes[a]
            return
        check(raw,'host died '+a)
        r=N.loads(raw)
        if expect:
            check(not r['ok'] and expect in r.get('error',''),(a,op,expect,r.get('error','accepted')))
            events.append([l.height,a,op,'refusal',r['error']])
            return
        check(r['ok'],(a,op,r.get('error')))
        floor[a]=r['floor']
        return r['value']
    def down(a):
        p=nodes.pop(a)
        p.stdin.close()
        check(p.wait(timeout=20)==0,'shutdown')
    def restart(a,mode='resume',path=None):
        if a in nodes:down(a)
        boot(a,mode,path)
        return rpc(a,'start',g=g,origin=l.chain_id,floor=floor[a] if mode=='resume' else None)
    def claim(action):
        return rpc('W','action',action=action,head=N.pin(l))
    def body(action):
        item=claim(action)
        return rpc('V1','propose',tx=item)
    def req(b,n,phase='prevote',proof=None):
        return dict(body=b,round=n,phase=phase,proof=proof)
    def votes(names,q):
        sigs=fan(names,lambda a:rpc(a,'ballot',req=q))
        return dict(proposal=N.L.block_id(q['body']),phase=q['phase'],round=q['round'],signatures=sigs)
    def write(k,x):(out/(k+'.json')).write_bytes(N.canonical(x))
    def decide(b,voters,n=0):
        pr=votes(voters,req(b,n))
        return dict(body=b,prevote=pr,precommit=votes(voters,req(b,n,'precommit',pr)))
    def commit(r):
        fan(list(nodes),lambda a:rpc(a,'commit',block=r))
        l.commit(r);blocks.append(r);write('%03d'%l.height,r)
        views.append(N.snapshot(l))
        check(all(y==views[-1] for y in fan(list(nodes),lambda a:rpc(a,'view')).values()),'disagreement')
    def occupied(path):
        with (path/'writer').open('ab') as f:
            try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:return True
            return False
    try:
        pubs=fan(allnames,boot)
        check(all(len({meta[a]['namespaces'][k] for a in allnames})==8 for k in ['mnt','uts','pid','net','user']),'overlap')
        c=N.OpenSSLCrypto()
        owners={x:N.wallet.new_keys(c,N.L.PQ_ONLY_ALGORITHMS) for x in V[:5]}
        catalog=dict(get(ROOT/'terms.json'))
        catalog['continuity']=dict(owners={x:N.L.make_policy(k.values()) for x,k in owners.items()},case=tag)
        g=N.make(pubs['W'],{a:pubs[a][a] for a in V},catalog)
        l=N.Ledger(g);views=[N.snapshot(l)]
        write('genesis',g)
        check(all(y==N.pin(l) for y in fan(allnames,lambda a:rpc(a,'start',g=g,origin=l.chain_id)).values()),'origin')
        t=catalog['d']
        for i,a in enumerate([dict(kind='book'),dict(kind='deliver',evidence=t['evidence']),dict(kind='accept',evidence=t['evidence'],units=t['gross'],measured=t['value'])]):
            commit(decide(body(dict(a,key='d')),(V[i:]+V[:i])[:5]))
        check(views[-1]['amounts']['aggregate_unpaid_gross']==3000000001,'due')
        pending=body(dict(kind='book',key='a'))
        b=body(dict(kind='settle',key='d',instruction=l.book['jobs']['d']['instruction']))
        path=d/('db'+seat)
        check(occupied(path),'single-writer lock')
        earlier=floor[seat]
        first=rpc(seat,'ballot',req=req(pending,0))
        cut=floor[seat]
        check(cut['n']==earlier['n']+1,'floor')
        write('prior-vote',dict(body=pending,signature=first,previous=earlier))
        head=N.pin(l)
        terms=dict(profile='NW05-TEST',seat=seat,origin=l.chain_id,parent=head,
            validator=g['base']['validators'][seat],floor=cut,purpose='exclusive same-seat resume',until=4)
        ticket=dict(body=terms,proof=N.wallet.sign_message(c,owners[seat],b'NW05/seat/v1\0'+N.canonical(terms)))
        write('owner',ticket)
        del owners
        errors=[]
        def reject(reason,fn):
            try:fn()
            except (RuntimeError,ValueError,KeyError) as e:errors.append([reason,str(e)]);return
            raise RuntimeError('accepted '+reason)
        def gate(t=ticket,s=seat,h=head,f=cut,exclusive=True):
            authority(N,g,h,s,f,t,s not in nodes,exclusive)
        reject('old writer active',gate)
        for a in lost:nodes[a].kill()
        for a in lost:
            p=nodes.pop(a);check(p.wait(timeout=30)!=0,'shutdown')
            p.stdin.close();p.stdout.close()
        import time
        deadline=time.monotonic()+8
        while occupied(path) and time.monotonic()<deadline:time.sleep(0.02)
        check(not occupied(path),'writer survived')
        detached=d/'cold-volume'
        path.rename(detached)
        for a in lost:
            if a!=seat:shutil.rmtree(d/('db'+a))
        check(all(not (d/('db'+x)).exists() for x in lost),'loss boundary')
        # Four still connected. No finality without the missing authority.
        pr=votes(alive,req(b,1))
        for a in alive:rpc(a,'ballot',req=req(b,1,'precommit',pr),expect='5 distinct')
        incomplete=dict(body=b,prevote=pr,precommit=dict(pr,phase='precommit',signatures={}))
        for a in ['W',alive[0]]:rpc(a,'commit',block=incomplete,expect='5 distinct')
        check(all(x==views[-1] for x in fan(list(nodes),lambda a:rpc(a,'view')).values()),'halt')
        reject('missing owner',lambda:gate(t={}))
        reject('different owner proof',lambda:gate(t=dict(ticket,proof=first)))
        reject('stale floor',lambda:gate(f=earlier))
        reject('another seat',lambda:gate(s=next(x for x in V[:5] if x!=seat)))
        reject('other head',lambda:gate(h=views[2]['pin']))
        reject('uncertain exclusivity',lambda:gate(exclusive=False))
        gate()
        mobile=d/'recovered';detached.rename(mobile)
        check(restart(seat,path=mobile)==head and occupied(mobile),'recovered')
        check(floor[seat]==cut and rpc(seat,'ballot',req=req(pending,0))==first,'old vote')
        rpc(seat,'ballot',req=req(b,0),expect='vote locked')
        r=decide(b,alive+[seat],1)
        check(all(pr['signatures'][a]==r['prevote']['signatures'][a] for a in alive),'unchanged votes')
        # Lose WALLET acknowledgment after durable settlement. Retry is idempotent.
        rpc('W','commit',block=r,crash='after')
        after=l.fork();after.commit(r)
        check(restart('W')==N.pin(after),'wallet cold start')
        commit(r)
        tid=N.transaction_id(b['transactions'][0])
        for a in sorted(nodes):
            check(rpc(a,'commit',block=r)=='already' and rpc(a,'receipt',txid=tid)['height']==4,'idempotence')
        check(l.book['wallets']['worker4']==3000000001 and len(l.book['transfers'])==1,'one payment')
        write('views',views)
        write('trace',dict(lost=lost,alive=alive,restored=seat,controls=errors,refusals=events,
            origin=l.chain_id,receipt=tid,unchanged_roster=l.state['validators']==g['base']['validators'],
            phases=['H3 earned','record conditional prevote','owner mandate','three workers killed','four rejected','resume exclusive volume','old vote replay','H4 round 1','wallet restart','receipt confirmed']))
        return tag,seat
    finally:
        pool.shutdown()
        for a in list(nodes):down(a)
