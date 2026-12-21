from guarded_h2_round import GuardedRound,SEATS,RUNTIME,FIELDS,guarded_stdio_seats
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

# Stock services are separate local processes; only the reported provider preflight
# is simulated. Each process receives a fresh private, synthetic H2 state store.
import atexit, os
from contextlib import ExitStack
from cryptogenesis.codec import loads
from time import monotonic
from types import SimpleNamespace
stock=Path(os.environ['STOCK'])
field=stock/'candidate/web/field.py'
exec(compile(field.read_bytes(),str(field),'exec'),port.__dict__)
roster={s:{'vote':policy(s),'govern':policy(gov[i])} for i,s in enumerate(SEATS)}
roster.update({w:{k:v for k,v in policy(w).items() if k!='version'} for w in witnesses})
roster['sponsor']={a:policy(a) for a in accounts}
cfg=port.commission(roster)
assert cfg['genesis']==genesis and cfg['policy']==wpolicy
package_id=port.digest(genesis)
profile_id=port.digest(cfg)
identity={s:port.digest(roster[s]) for s in SEATS}
now=int(time())
old=cp_h2['statement']['issued_at']
if now<=old:
    __import__('time').sleep(old-now+1)
now=int(time())
stmt={**cp_h2['statement'],'issued_at':now,'valid_until':now+3600}
renewed=history.assemble([history._sign(w,keys[w],stmt,wpolicy,crypto) for w in witnesses[:2]])
# The public H2 feed binds the original pinned H2; #300 accepts the separately
# renewed same-floor witness before advancing to the next block.
anchor,wkeys=history.authenticate(wpolicy,pin,renewed,at_unix=now,previous=anchor,backend=crypto)

class DisposableSeat:
    def __init__(self,seat):
        self.seat=seat
        self.base=cohort_root/seat
        self.base.mkdir(mode=0o700)
        self.binding=port.digest(dict(runtime=RUNTIME,seat=seat,profile=profile_id,identity=identity[seat]))
        approved={'schema':'community-test-seat/1','decision':'FOUNDER-APPROVED-PRIVATE-TEST',
                 'seat':seat,'runtime':RUNTIME,'binding':self.binding,'mode':'restore',
                 'capacity':'valueless-bounded-validator-expansion-v2','genesis_sha256':package_id,
                 'chain_id':h2.chain_id,'policy_pin':pin}
        for fn,v in [('binding.json',self.binding),('approval.json',approved),('consumed.json',self.binding),
                      ('floor.json',port.digest(cp_h2))]:
            wallet.write_json(self.base/fn,v)
        wallet.save_wallet(self.base/'vote.json',keys[seat])
        node=port.Seat.__new__(port.Seat)
        node.identity=seat
        node.keys=keys[seat]
        node.path_base=self.base/seat
        node.path_base.mkdir(mode=0o700)
        node.server=SimpleNamespace(sealed={})
        node.db=node.store=node.seal=None
        node.bind(cfg)
        for native in fixture.seals[:2]:
            node.catchup(native)
        assert node.ledger.tip==h2.tip and not node.queue.pending()
        node.store.close()
        self.serve=[str(stock/'python/bin/python3.12'),'-ISB',str(stock/'candidate/service.py'),
                    RUNTIME,seat,self.binding,port.digest(approved)]
seats_local={s:DisposableSeat(s) for s in SEATS}
stop_at=int(time())+900
dec={'seats':{},'profile':profile_id,'stop_at':stop_at}
for seat,item in seats_local.items():
    claims=dict(measured(seat),status='verified',authority=False,chain=h2.chain_id,
        package_sha256=package_id,active_round=False,runtime_inventory_verified=True,local_fence_verified=True,
        review_sha256=sha256(b'disposable fixture only').hexdigest(),binding=item.binding,stop_at=stop_at)
    preflight_bytes=canonical(claims)+b"\n"
    # A dedicated loopback fixture emits modeled preflight facts, not AWS or field authority.
    preflight=item.base/'fixture-preflight.json'
    preflight.write_bytes(preflight_bytes)
    probe=[str(stock/'python/bin/python3.12'),'-ISB','-c',
           'import sys;from pathlib import Path;sys.stdout.buffer.write(Path(sys.argv[1]).read_bytes())',str(preflight)]
    # Pipe cwd is shared by design. Each wrapper switches only to its synthetic private store.
    local=[str(stock/'python/bin/python3.12'),'-ISB','-c',
           f'import os; os.chdir({str(item.base)!r}); os.execv({item.serve[0]!r}, {item.serve!r})']
    dec['seats'][seat]={'identity':identity[seat],'readback_sha256':sha256(preflight_bytes).hexdigest(),
                        'preflight_argv':probe,'seat_argv':local}
# No operating controller, remote input or unreviewed argv is accepted.
import fixture_pipes as field_driver
sys.modules["field_driver"]=field_driver
field_driver.ALLOWED.update(tuple(entry[k]) for entry in dec['seats'].values()
                            for k in ('preflight_argv','seat_argv'))
field_driver.RESPONSE_LIMIT=3*h2.round_envelope_budget+256
decision=canonical(dec)
stack=ExitStack()
atexit.register(stack.close)
channels=guarded_stdio_seats(decision,sha256(decision).hexdigest(),
    {'seat_bindings':{s:item.binding for s,item in seats_local.items()}},
    str(Path.cwd()),stack,h2.round_envelope_budget)
guarded=GuardedRound(cohort_root/'native',channels,identity,profile_id,package_id,stop_at)
assert guarded.restore_h2(h2,roster,cp_h2,renewed)['persisted']==list(SEATS)
assert len({x.pipe.p.pid for x in channels.values()})==4
print('PASS: four unchanged stock subprocesses restored H2 through actual guarded_stdio_seats',flush=True)

def through_guarded(wire):
    global boundary,anchor,wkeys
    parent=fixture.ledger
    assert parent.height in (2,3)
    item=json.loads(wire)
    txid=submission.transaction_id(item)
    visitor=item['body']['payload']['account'] if parent.height==2 else item['body']['actor']
    boundary={'head':parent,'item':item,'id':txid}
    advanced,sealed=guarded.offer_exact(parent,wire,txid,visitor,wkeys)
    issued=max(int(time()),anchor['issued_at']+1)
    now=int(time())
    if issued>now:
        __import__('time').sleep(issued-now)
    statement=dict(schema=history.STATEMENT,chain_id=advanced.chain_id,policy_digest=pin,policy_version=1,
        height=advanced.height,block_id=advanced.tip,state_root=advanced.state_commitment(),
        issued_at=issued,valid_until=issued+3600)
    fragments=[history._sign(w,keys[w],statement,wpolicy,crypto) for w in witnesses[:2]]
    cp=history.assemble(fragments)
    response={'schema':'community-00001-next-checkpoint/1','txid':txid,
        'seal_digest':sha256(canonical(sealed,max_bytes=parent.round_envelope_budget)).hexdigest(),
        'witness_fragments':fragments,'checkpoint':cp}
    ledger2,anchor,result=guarded.accept_witnessed(parent,sealed,response,wpolicy,pin,anchor,crypto,txid)
    _,wkeys=history.authenticate(wpolicy,pin,cp,at_unix=int(time()),backend=crypto)
    assert ledger2.tip==advanced.tip and result['native']==3 and result['witnesses']==2
    assert result['persisted']==list(SEATS) and result['supply']==10000
    # Read the committed rows through SQLite, including any current WAL.
    import sqlite3
    from contextlib import closing
    for seat, local_seat in seats_local.items():
        base=local_seat.base/seat
        with closing(sqlite3.connect((base/'local/ledger.sqlite3').as_uri()+'?mode=ro',uri=True)) as db:
            height,tip,data=db.execute('SELECT height,id,data FROM blocks ORDER BY height DESC LIMIT 1').fetchone()
            assert (height,tip)==(ledger2.height,ledger2.tip)
            assert json.loads(data)==sealed['native_block']
        with closing(sqlite3.connect((base/'pending.db').as_uri()+'?mode=ro',uri=True)) as db:
            assert db.execute('SELECT 1 FROM pending LIMIT 1').fetchone() is None
        assert not (local_seat.base/'active.json').exists()
        assert wallet.read_json(local_seat.base/'floor.json')==port.digest(cp)
    print(f'Stock readback H{ledger2.height} / 4 stores / 3 votes / 2 witnesses / pending 0',flush=True)
    seen=stage_receipts(cohort_root,txid)
    observed={x['record']:x for x in seen['receipts'][0]['observed']}
    assert all('admit-'+s+'-ack' in observed for s in SEATS)
    assert 'seal-persisted' in observed and 'first-failure' not in observed
    if parent.height==3: ids.append(txid)
    fixture.ledger=ledger2
    fixture.seals.append(sealed)
    rows.append((cp,[dict(certificate=sealed['native_block']['certificate'],
        packet=submission.browser_settlement(ledger2,cp,lambda h:sealed['native_block']['body'],txid,ledger2.height))]))
    print('PASS: composed browser mailbox -> exact GuardedRound + field_h24 stage reader; H'+str(ledger2.height)+', 4 independent stock subprocess accepts, 3 native signatures, 2 witness signatures',flush=True)

journal=Journal(Path.cwd()/'guarded-browser-journal.sqlite',initial.chain_id,lambda:fixture.ledger,through_guarded,receipt_from_native)
