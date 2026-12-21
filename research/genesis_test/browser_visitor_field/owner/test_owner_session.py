"""Disposable owner-loop regression, without any vault read or user unlock."""
import os,sys,tempfile,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from owner_session import Owner, H, parts as owner_parts, native, deps
kit=Path(os.environ['STOCK'])
a=native(kit)
fixture_src=Path(os.environ['BASE_SOURCE_DIR'])/'research/genesis_test/browser_return/exercise.py'
sys.path.insert(0,os.environ["OWNER_DEPS"])
sys.argv[:]=[sys.argv[0],str(kit/'candidate'/'web')]
exec(compile(fixture_src.read_text().split('with subprocess.Popen')[0],str(fixture_src),'exec'))
# Disposable public h1/h2, same certified replay as the operational helper.
rows.append(include(sign('bob','alice',5)))
w,checkpoint=owner_parts(Path(os.environ['WITNESS_SOURCE']),Path(os.environ['CHECKPOINT_SOURCE']))
bindings=deps(Path(os.environ['OWNER_DEPS']))
from operator_grant_courier import make_request
os.umask(0o077)
with tempfile.TemporaryDirectory() as tmp:
    stage=Path(tmp)
    def put(name,data):
        b=a["canonical"](data,max_bytes=3145728)+b'\n'
        (stage/name).write_bytes(b)
        return H(b)
    cfg=dict(genesis=genesis,chain=initial.chain_id,policy=wpolicy,pin=pin)
    profile_pin=put('public-profile.json',cfg)
    h1=put('retained-seal-1.json',fixture.seals[0])
    h2=put('retained-seal-2.json',fixture.seals[1])
    cp2=put('retained-checkpoint-2.json',rows[1][0])
    sponsor_policy=fixture.ledger.state["accounts"]["sponsor"]["policy"]
    scope_sponsor=dict(chain=initial.chain_id,floor_height=2,floor_tip=fixture.ledger.tip,sponsor="sponsor",
        sponsor_policy_sha256=H(a['canonical'](sponsor_policy)),first_nonce=0,amount=100,registration_fee=14,grants=1,ttl_blocks=12)
    scope=dict(schema="community-00001-private-witness-owner-v1",run_id='a'*64,
        not_before=int(time())-1,stop=int(time())+600,genesis_sha256=a['digest'](genesis),
        public_profile_sha256=profile_pin,seal1_sha256=h1,seal2_sha256=h2,checkpoint2_sha256=cp2,
        h2_tip=fixture.ledger.tip,sponsor_scope=scope_sponsor,sponsor_scope_sha256=H(a['canonical'](scope_sponsor)))
    local=Owner(a,w,checkpoint,bindings,stage,scope,disposable=True)
    try:
        local.bind(dict(schema='community-00001-ubuntu-wallets/1',wallets=dict(accounts={"sponsor":wallet.wallet_document(keys["bob"])},
            witnesses={n:wallet.wallet_document(keys[n]) for n in witnesses[-2:]})))
    except ValueError: pass
    else: raise AssertionError("wrong sponsor unexpectedly accepted")
    local.bind(dict(schema='community-00001-ubuntu-wallets/1',wallets=dict(accounts={"sponsor":wallet.wallet_document(keys["sponsor"])},
        witnesses={n:wallet.wallet_document(keys[n]) for n in witnesses[-2:]})))
    import time as tm
    tm.sleep(1.1)
    local.witness()
    visitor=wallet.new_keys(crypto,ledger.PQ_ONLY_ALGORITHMS)
    pub=ledger.make_policy(visitor.values()); account='wallet-'+H(canonical(pub))[:40]
    body=fixture.ledger.transaction('sponsor_account','sponsor',dict(account=account,policy=pub,amount=100),valid_for=12)
    proof=wallet.sign_message(crypto,visitor,ledger.proof_message(body))
    req=make_request(scope_sponsor,body,proof)
    put("grant-request.json",req)
    put("grant-request-id.json",dict(run_id=scope["run_id"],request_id=req["request_id"]))
    txid=local.grant()
    signed=a['loads']((stage/'signed-grant-response.json').read_bytes())
    assert local.grant()==txid
    for i in (3,4):
        before=fixture.ledger.tip
        if i==3: item=signed['envelope']
        else:
            body=fixture.ledger.transaction('transfer',account,dict(to='alice',amount=7),valid_for=100)
            item=ledger.envelope(body,wallet.sign_message(crypto,visitor,ledger.tx_message(body)))
        rows.append(include(item))
        rh=put(f'seal-{i}.json',fixture.seals[-1])
        req=dict(run_id=scope["run_id"],height=i,before_tip=before,seal_sha256=rh,txid=submission.transaction_id(item))
        req["request_id"]=H(canonical(req))
        put(f'witness-{i}-request.json',req)
        cp=local.advance(i)
        assert cp['statement']['block_id']==fixture.ledger.tip
        row=a['loads']((stage/f'witnessed-{i}.json').read_bytes(),max_bytes=3145728)
        assert row['txid']==req['txid'] and len(row['witness_fragments'])==2
    assert local.head.state['accounts'][account]['balance']==84
    (stage/'STOP').touch()
    assert not local.window.active()
print('PASS: actual native disposable H2 replay and renewal, wrong sponsor refused, courier replay idempotent, two witnessed certified successors, STOP closes window.')

