"""Disposable successor rehearsal. No AWS, network listeners or operating keys."""
from tempfile import TemporaryDirectory
from pathlib import Path
from time import time
from hashlib import sha256

from cryptogenesis import archive, history, history_renewal, ledger, submission, wallet
from cryptogenesis.codec import canonical, loads
from qualification.native_relay import PeerRelay
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from h2_restore_readback import digest,verify_h2,verify_four_reports
from prepare_observed_h2 import stage,SOURCES
from guarded_h2_round import RUNTIME

crypto = StandardCrypto()
seats = tuple(f"validator-{i}" for i in range(4))
gov = tuple(f"governor-{i}" for i in range(4))
witnesses = tuple(f"witness-{i}" for i in range(3))
accounts = {"alice":100,"bob":100,"fees":0,"sponsor":9799,"recipient":1}
keys = {n:wallet.new_keys(crypto,ledger.PQ_ONLY_ALGORITHMS)
        for n in (*seats,*gov,*witnesses,*accounts)}

def policy(n): return ledger.make_policy(keys[n].values())

genesis=ledger.make_genesis({n:{"balance":b,"policy":policy(n)} for n,b in accounts.items()},
    {n:policy(n) for n in seats},name="Disposable Block 2 successor rehearsal",pq_only=True,
    validator_replacement=True,validator_capacity="valueless-bounded-validator-expansion-v2",
    native_rounds=True,sustained_rounds=True,governors={n:policy(n) for n in gov},
    native_asset={"symbol":"TEST","decimals":0},
    native_fees={"collector":"fees","transfer":9,"registration":14})
fixture=SealingFixture(StandardNativeLedger(genesis,crypto),seats,keys)
chain=fixture.ledger.chain_id
wpolicy=dict(schema=history.POLICY,chain_id=chain,version=1,witness_threshold=2,minimum_height=1,
    maximum_age_seconds=900,witnesses={n:{k:v for k,v in policy(n).items() if k!="version"} for n in witnesses})
policy_pin=history.policy_digest(wpolicy)

def signed(actor, kind, payload, *, valid_for=6):
    body=fixture.ledger.transaction(kind,actor,payload,valid_for=valid_for)
    return ledger.envelope(body,wallet.sign_message(crypto,keys[actor],ledger.tx_message(body)))

def checkpoint():
    now=int(time())
    node=fixture.ledger
    stmt=dict(schema=history.STATEMENT,chain_id=chain,policy_digest=policy_pin,policy_version=1,
        height=node.height,block_id=node.tip,state_root=node.state_commitment(),
        issued_at=now,valid_until=now+wpolicy["maximum_age_seconds"])
    cp=history.assemble([history._sign(w,keys[w],stmt,wpolicy,crypto) for w in witnesses[:2]])
    anchor,wkeys=history.authenticate(wpolicy,policy_pin,cp,at_unix=now,backend=crypto)
    history._observes_history(wkeys,anchor)(node,fixture.seals[-1]["native_block"])
    return cp,now


fixture.include(signed("alice","transfer",{"to":"bob","amount":7}))
fixture.include(signed("bob","transfer",{"to":"alice","amount":5}))
h1_seal,h2_seal=fixture.seals
h2=fixture.ledger
previous_txid=submission.transaction_id(h2_seal["native_block"]["body"]["transactions"][0])
h1_raw,h2_raw=[canonical(s,max_bytes=h2.round_envelope_budget)+b"\n" for s in fixture.seals]
issued=int(time())
def packet(at):
    stmt=dict(schema=history.STATEMENT,chain_id=chain,policy_digest=history.policy_digest(wpolicy),
        policy_version=1,height=2,block_id=h2.tip,state_root=h2.state_commitment(),
        issued_at=at,valid_until=at+wpolicy["maximum_age_seconds"])
    parts=[history._sign(w,keys[w],stmt,wpolicy,crypto) for w in witnesses[:2]]
    return canonical({"schema":"community-00001-first-checkpoint/1","txid":previous_txid,
       "seal_digest":digest(canonical(h2_seal,max_bytes=h2.round_envelope_budget)),
       "checkpoint":history.assemble(parts),"witness_fragments":parts})+b"\n"
old,fresh=packet(issued-3),packet(issued)
pins=dict(chain=chain,genesis_digest=digest(canonical(genesis)),witness_policy_pin=history.policy_digest(wpolicy),
    h1_raw_sha256=digest(h1_raw),h2_raw_sha256=digest(h2_raw),h2_previous_txid=previous_txid,
    h2_retained_sha256=digest(old))
clean=verify_h2(genesis,wpolicy,crypto,pins,h1_raw,h2_raw,old)
assert clean["historical_verified"] and "valid_until" not in clean
verified=verify_h2(genesis,wpolicy,crypto,pins,h1_raw,h2_raw,old,fresh,digest(fresh),now=issued)
assert verified["height"]==2 and verified["witnesses"]==2 and verified["tip"]==h2.tip
def rejects(call):
    try: call()
    except ValueError: return
    raise AssertionError("unsafe readback accepted")
rejects(lambda:verify_h2(genesis,wpolicy,crypto,pins,h1_raw,h2_raw+b" ",old))
rejects(lambda:verify_h2(genesis,wpolicy,crypto,pins,h1_raw,h2_raw,old,old,digest(old),now=issued))
rejects(lambda:verify_h2(genesis,wpolicy,crypto,pins,h1_raw,h2_raw,old,fresh,digest(fresh),
                         now=issued+wpolicy["maximum_age_seconds"]+1))
rejects(lambda:verify_h2(genesis,wpolicy,crypto,{**pins,"h2_previous_txid":"0"*64},
                         h1_raw,h2_raw,old,fresh,digest(fresh),now=issued))
bare=canonical(loads(fresh)["checkpoint"])+b"\n"
bare_old=canonical(loads(old)["checkpoint"])+b"\n"
assert verify_h2(genesis,wpolicy,crypto,pins,h1_raw,h2_raw,old,bare,digest(bare),now=issued)==verified
assert verify_h2(genesis,wpolicy,crypto,{**pins,"h2_retained_sha256":digest(bare_old)},
                 h1_raw,h2_raw,bare_old,bare,digest(bare),now=issued)==verified
for value in ({**loads(bare),"schema":"other"}, {k:v for k,v in loads(bare).items() if k!="schema"}):
    bad=canonical(value)+b"\n"
    rejects(lambda:verify_h2(genesis,wpolicy,crypto,pins,h1_raw,h2_raw,old,bad,digest(bad),now=issued))
renewed=loads(fresh[:-1])
renewed["txid"]="0"*64
wrong=canonical(renewed)+b"\n"
rejects(lambda:verify_h2(genesis,wpolicy,crypto,pins,h1_raw,h2_raw,old,wrong,digest(wrong),now=issued))
expected={seat:{"runtime":sha256(b"fixture runtime").hexdigest(),
                "binding":sha256(("binding:"+seat).encode()).hexdigest(),
                "channel":sha256(("channel:"+seat).encode()).hexdigest()} for seat in seats}
reports={seat:{"seat":seat,**expected[seat],**{k:verified[k] for k in ("chain","height","tip","state_root")},
    "pending":0,"active_round":False,"already_enrolled":True,"persistent_disk_verified":True,
    "stop_timer_active":True,"local_fence_verified":True,"native_runtime_verified":True} for seat in seats}
assert verify_four_reports(verified,expected,reports,now=issued)["persisted"]==sorted(seats)
for field,wrong_value in [("tip","wrong"),("height",1),("pending",1),("active_round",True),
                          ("stop_timer_active",False),("persistent_disk_verified",False),
                          ("channel","0"*64),("already_enrolled",False)]:
    bad={**reports,seats[0]:{**reports[seats[0]],field:wrong_value}}
    rejects(lambda:verify_four_reports(verified,expected,bad,now=issued))
rejects(lambda:verify_four_reports(verified,expected,{k:v for k,v in reports.items() if k!=seats[0]},now=issued))

with TemporaryDirectory() as temp:
    root=Path(temp)
    source_dir=root/"fixture-code"
    source_dir.mkdir(mode=0o700)
    inputs={}
    pinned_sources={}
    for name in sorted(SOURCES):
        f=source_dir/name
        raw=("fixture-only payload for "+name+"\n").encode()
        f.write_bytes(raw)
        inputs[name]=f
        pinned_sources[name]=digest(raw)
    channel=source_dir/"channel.fixture"
    channel.write_bytes(b"fixture-only no commands\n")
    stock_digest=lambda obj:digest(canonical(obj))
    cfg={"genesis":genesis,"policy":wpolicy,"chain":chain,"pin":pins["witness_policy_pin"]}
    roster={seat:{"vote":policy(seat)} for seat in seats}
    # These deliberately synthetic resource-shaped values never leave this fixture.
    approved_targets={name:{"instance":"i-"+format(i+1,"017x"),
                             "volume":"vol-"+format(i+11,"017x"),"port":21000+i}
                      for i,name in enumerate(("seat-a","seat-b","seat-c","seat-d"))}
    named={name:roster[prior] for name,prior in zip(approved_targets,seats)}
    targets_raw=canonical(approved_targets)
    review=b"fixture only source pack"
    md={"runtime":RUNTIME,"chain_id":chain,"witness_policy_pin":cfg["pin"],
        "candidate_genesis_native_digest":pins["genesis_digest"],
        "seat_bindings":{name:stock_digest({"runtime":RUNTIME,"seat":name,"profile":stock_digest(cfg),
                                             "identity":stock_digest(named[name])})
                         for name in approved_targets}}
    ap={"reference":"disposable fixture scope","schema":"community-00001-h2-visitor-private-restore/1",
        "not_before":issued-2,"guest_stop":issued+60,"aws_stop":issued+90,"h2_pins":pins,
        "renewed_sha256":digest(fresh),"targets_sha256":digest(targets_raw),"review_sha256":digest(review)}
    approval=canonical(ap)
    directory=root/"generated"
    def make(dest,ref="disposable fixture scope"):
        return stage(dest,approval_raw=approval,approval_sha256=digest(approval),confirmed_reference=ref,
                     target_raw=targets_raw,review_raw=review,reviewed=md,roster=named,cfg=cfg,
                     stock={"c":crypto,"digest":stock_digest},h1_raw=h1_raw,h2_raw=h2_raw,
                     retained_raw=old,renewed_raw=fresh,sources=inputs,source_pins=pinned_sources,
                     channel_code=channel,channel_pin=digest(channel.read_bytes()),now=issued)
    rejects(lambda:make(root/"wrong","not the independently confirmed reference"))
    made=make(directory)
    assert made["height"]==2 and made["tip"]==h2.tip
    private_decision=loads((directory/"restore-decision.json").read_bytes())
    bootstrap=loads((directory/"restore-bootstrap.json").read_bytes())
    assert set(private_decision)=={"profile","stop_at","seats"} and bootstrap["aws_stop_at"]==issued+90
    for name in approved_targets:
        staging=directory/name
        plan=loads((staging/"plan.json").read_bytes())
        assert plan["h2_pins"]==pins and plan["seat"]==name
        assert all(digest((staging/f).read_bytes())==hash_text for hash_text,f in
                   (line.split("  ",1) for line in (staging/"deps.sha").read_text().splitlines()))
print("PASS OFFLINE EXACT H2 RESTORE READBACK | stock native seal replay, wrapped same-floor renewal, 2/3 witness | 4 synthetic independently pinned seat readbacks and adverse refusals | no listeners or peer startup")
