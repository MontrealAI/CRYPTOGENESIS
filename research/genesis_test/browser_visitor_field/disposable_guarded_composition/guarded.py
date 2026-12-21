from guarded_h2_round import GuardedRound,SEATS,RUNTIME,FIELDS
from field_h24 import stage_receipts
from qualification.live_admission import LiveRoutes
from cryptogenesis.codec import digest
assert tuple(seats)==SEATS
cohort_root=Path.cwd()/'cohort'
cohort_root.mkdir(mode=0o700)
profile_id=sha256(b'only disposable profile').hexdigest()
package_id=sha256(b'only disposable package').hexdigest()
identity={s:sha256(s.encode()).hexdigest() for s in SEATS}
boundary=None
events=[]
accepted=set()
restored=set()
h2=fixture.ledger
cp_h2=rows[-1][0]
anchor,wkeys=history.authenticate(wpolicy,pin,cp_h2,at_unix=int(time()),backend=crypto)

def measured(seat):
    l=fixture.ledger
    return {'seat':seat,'runtime':RUNTIME,'profile':profile_id,'identity':identity[seat],
        'height':l.height,'tip':l.tip,'state':l.state_commitment(),'pending':[]}

class DisposableChannel:
    def __init__(self,seat): self.seat=seat
    def preflight(self,remaining):
        assert remaining>0
        return dict(measured(self.seat),status='verified',authority=False,chain=h2.chain_id,
            package_sha256=package_id,active_round=False,runtime_inventory_verified=True,local_fence_verified=True)
    def call(self,op,*args,remaining):
        assert remaining>0
        if op=='restore':
            assert self.seat not in restored
            restored.add(self.seat)
            return measured(self.seat)
        if op=='measure':
            return measured(self.seat)
        assert boundary is not None
        h=boundary['head'].height
        events.append((h,self.seat,op))
        if op=='admit':
            assert args[0]==boundary['item']
            return {'accepted':True,'duplicate':False,'id':digest('unified-live-transfer-v1',args[0])}
        if op=='poll':
            assert [x for x in events if x[0]==h and x[2]=='admit']==[(h,s,'admit') for s in SEATS]
            assert fixture.ledger is boundary['head']
            # The stock native cryptographic logic seals the exact operation.
            boundary['row']=include(boundary['item'])
            return {'seal':fixture.seals[-1], 'frame':canonical(dict.fromkeys(FIELDS)|{
                'anchor':LiveRoutes(boundary['head'],governed=True).anchor,'messages':[]}).decode()}
        assert op=='accept' and args[0]==fixture.seals[-1] and (h,self.seat) not in accepted
        accepted.add((h,self.seat))
        cp,receipts=boundary['row']
        assert history.assemble(args[1])==cp
        l=fixture.ledger
        return {'height':l.height,'tip':l.tip,'ids':[boundary['id']],'checkpoint':cp,'receipts':receipts}
guarded=GuardedRound(cohort_root/'native',{s:DisposableChannel(s) for s in SEATS},identity,
    profile_id,package_id,int(time())+900)
assert guarded.restore_h2(h2,{},cp_h2,cp_h2)['persisted']==list(SEATS)

def through_guarded(wire):
    global boundary,anchor,wkeys
    parent=fixture.ledger
    assert parent.height in (2,3)
    item=json.loads(wire)
    txid=submission.transaction_id(item)
    visitor=item['body']['payload']['account'] if parent.height==2 else item['body']['actor']
    boundary={'head':parent,'item':item,'id':txid}
    advanced,sealed=guarded.offer_exact(parent,wire,txid,visitor,wkeys)
    cp,_=boundary['row']
    fragments=[{'schema':history.FRAGMENT,'witness':w,'statement':cp['statement'],'signatures':sig} for w,sig in cp['approvals'].items()]
    response={'schema':'community-00001-next-checkpoint/1','txid':txid,
        'seal_digest':sha256(canonical(sealed,max_bytes=parent.round_envelope_budget)).hexdigest(),
        'witness_fragments':fragments,'checkpoint':cp}
    ledger2,anchor,result=guarded.accept_witnessed(parent,sealed,response,wpolicy,pin,anchor,crypto,txid)
    _,wkeys=history.authenticate(wpolicy,pin,cp,at_unix=int(time()),backend=crypto)
    assert ledger2.tip==advanced.tip==fixture.ledger.tip and result['native']==3 and result['witnesses']==2
    assert result['persisted']==list(SEATS) and result['supply']==10000
    seen=stage_receipts(cohort_root,txid)
    observed={x['record']:x for x in seen['receipts'][0]['observed']}
    assert all('admit-'+s+'-ack' in observed for s in SEATS)
    assert 'seal-persisted' in observed and 'first-failure' not in observed
    if parent.height==3: ids.append(txid)
    rows.append(boundary['row'])
    print('PASS: composed browser mailbox -> exact GuardedRound + field_h24 stage reader; H'+str(ledger2.height)+', 4 fixture seat accepts, 3 native signatures, 2 witness signatures',flush=True)

journal=Journal(Path.cwd()/'guarded-browser-journal.sqlite',initial.chain_id,lambda:fixture.ledger,through_guarded,receipt_from_native)
