"""Fresh valueless native TEST exercise; keys ephemeral only, no external services."""
from pathlib import Path
import json,sys,time,tempfile
from copy import deepcopy
from cryptogenesis import ledger as L,wallet,history,sdk,wallet_network
from cryptogenesis import potential_research as P
from cryptogenesis.codec import canonical
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from qualification.native_history import NativeHistory
from qualification.checkpoint_sync import publish,page_name,state_head
def main(out,mode):
    assert mode in ("early","standdown","fallback","stale")
    out.mkdir(exist_ok=False)
    c=StandardCrypto(memory_library="/lib/x86_64-linux-gnu/libcrypto.so.3")
    seats=[f"V{i}" for i in range(1,5)];gov=[f"G{i}" for i in range(1,5)];ws=[f"W{i}" for i in range(1,4)]
    keys={n:wallet.new_keys(c,L.PQ_ONLY_ALGORITHMS) for n in sorted(P.ROLES)+seats+gov+ws}
    def pol(n):return L.make_policy(keys[n].values())
    def sig(n,b):return wallet.sign_message(c,keys[n],L.tx_message(b))
    g=L.make_genesis({n:dict(balance=P.OPEN if n=="Owner" else 0,policy=pol(n)) for n in sorted(P.ROLES)},
        {n:pol(n) for n in seats},"C1 Native Necessity Decay - isolated valueless TEST",
        survivor_only_retirement=True,pq_only=True,native_asset=dict(symbol="TEST",decimals=9),
        native_fees=dict(collector="Carrier",transfer=1,registration=0),validator_replacement=True,
        governors={n:pol(n) for n in gov},native_rounds=True,sustained_rounds=True)
    g[P.FIELD]=P.policy()
    f=SealingFixture(StandardNativeLedger(g,c),seats,keys)
    def head():return state_head(f.ledger)
    def packet(action,data,roles):
        l=f.ledger
        b=l.transaction(P.KIND,"Operator",dict(action=action,parent=l.tip,height=l.height+1,input=deepcopy(data)),valid_for=1)
        return L.envelope(b,sig("Operator",b),approvals={n:sig(n,b) for n in roles})
    R=["R1","R2","R3"]; A=["F","B","Buyer","Supplier"]+R
    E=["Buyer","Supplier"]+R
    def include(action,data,roles):
        tx=packet(action,data,roles);f.include(tx)
        assert f.ledger.chain_id==origin
        sdk.native_supply(f.ledger)
        return tx
    negatives=[]
    def deny(tx,label,reason=None):
        before=head()
        try:f.ledger.prepare_block([tx])
        except L.LedgerError as e:
            assert reason is None or reason in str(e),(label,str(e))
            negatives.append(dict(case=label,reason=str(e)))
        else:raise AssertionError(label)
        assert before==head()
    origin=f.ledger.chain_id
    deny(packet("reserve",P.BOOK["SEC"]["order"],A),"before native activation")
    deny(packet("activate",dict(profile=P.PROFILE,book=P.BOOK_SHA),A+gov[:2]),"underquorum activation")
    include("activate",dict(profile=P.PROFILE,book=P.BOOK_SHA),A+gov[:3])
    # Exact native Wallet profile + witness bootstrap at pre-issuance H1.
    with tempfile.TemporaryDirectory() as td:
        td=Path(td)
        wpolicy=dict(schema=history.POLICY,chain_id=origin,version=1,witness_threshold=2,
                     witnesses={n:{k:v for k,v in pol(n).items() if k!="version"} for n in ws},
                     minimum_height=1,maximum_age_seconds=3600)
        pin=history.policy_digest(wpolicy)
        now=int(time.time())
        stmt=dict(schema=history.STATEMENT,policy_digest=pin,policy_version=1,issued_at=now,valid_until=now+1800,**head())
        bundle=history.assemble([history._sign(n,keys[n],stmt,wpolicy,c) for n in ws[:2]])
        snapshot=publish(f.ledger,td/"snapshot")
        profile=dict(schema=wallet_network.PROFILE,chain_id=origin,genesis=g,witness_policy=wpolicy,witness_pin=pin,minimum_height=1)
        network=wallet_network.WalletNetwork(td/"wallet",allow_valueless_loopback=True)
        network.configure(profile,wallet_network.profile_pin(profile),"http://127.0.0.1:54321")
        def fetch(key):return wallet.read_json(td/"snapshot/pages"/page_name(key))
        with network.follower() as follower:follower.bootstrap(bundle,snapshot,fetch,at_unix=now)
        def order(ref):return deepcopy(P.BOOK[ref]["order"])
        def settle(ref):return deepcopy(P.BOOK[ref]["receipt"])
        def earn(ref):return P.delivery(ref)
        def monetary():
            m=f.ledger.state[P.FIELD]
            return [deepcopy(m[k]) for k in ("issued","reserved","escrow","claims")]+[
                {k:v["balance"] for k,v in f.ledger.state["accounts"].items()}]
        def make_progress():
            include("reserve",order("AB"),A)
            include("earn",earn("AB"),E)
            before=monetary()
            bad=P.measure();bad["doublings"]=50
            deny(packet("measure",bad,R),"invented benchmark","unproved progress")
            include("measure",P.measure(),R)
            assert monetary()==before
            assert P.optional_cap(f.ledger.state[P.FIELD]["progress"])==187
            deny(packet("measure",P.measure(),R),"duplicate benchmark","unproved progress")
        if mode!="early":make_progress()
        deny(packet("settle",settle("SEC"),R),"unearned obligation","settlement refused")
        deny(packet("reserve",order("SEC"),A[:-1]),"missing reviewer","review quorum absent")
        bad=deepcopy(order("SEC"));bad["winner"]["atoms"]=1
        deny(packet("reserve",bad,A),"altered winner","order or necessity differs")
        # In late histories essential SEC is paid despite cap 187 already active.
        include("reserve",order("SEC"),A)
        malformed=earn("SEC");malformed["prefix"][0]+=1
        deny(packet("earn",malformed,E),"incorrect delivery","performance unproved")
        include("earn",earn("SEC"),E)
        sec=include("settle",settle("SEC"),R)
        deny(sec,"replayed original signed settlement","transaction has expired")
        t=packet("settle",settle("SEC"),R); b=deepcopy(t["body"]); b["payload"]["parent"]=origin
        deny(L.envelope(b,sig("Operator",b),approvals={n:sig(n,b) for n in R}),"fresh signed wrong predecessor","wrong certified predecessor")
        deny(packet("settle",settle("SEC"),R),"duplicate fresh settlement","settlement refused")
        deny(packet("reserve",order("ECO"),A),"missing productive cofunding","co-funding missing")
        def transfer(sender,dest,amount):
            t=f.ledger.transaction("transfer",sender,dict(to=dest,amount=amount),valid_for=1)
            f.include(L.envelope(t,sig(sender,t)))
        transfer("Supplier","Buyer",1500)
        assert f.ledger.state["accounts"]["Buyer"]["balance"]==1500
        eco=None
        marker_financial_unchanged=None
        if mode=="early":
            # Progress follows earned original obligation; never reprice existing.
            assert P.optional_cap(None)==6000
            include("reserve",order("ECO"),A)
            include("earn",earn("ECO"),E)
            old=deepcopy(f.ledger.state[P.FIELD]["claims"]["ECO"])
            make_progress()
            assert f.ledger.state[P.FIELD]["claims"]["ECO"]==old
            deny(packet("optional-reapproval",P.reapproval_terms(f.ledger.state[P.FIELD]["progress"]),A),"existing earned claim needs no fallback","no eligible optional reapproval")
            bad=settle("ECO");bad["original"]="0"*64
            deny(packet("settle",bad,R),"repricing earned terms","settlement refused")
            include("settle",settle("AB"),R)
            eco=include("settle",settle("ECO"),R)
        else:
            deny(packet("reserve",order("ECO"),A),"over-cap new optional work","TEST optional prospective ceiling")
            assert "ECO" not in f.ledger.state[P.FIELD]["claims"]
            if mode in ("fallback","stale"):
                v=P.reapproval_terms(f.ledger.state[P.FIELD]["progress"])
                bad=dict(v,terms="wrong")
                deny(packet("optional-reapproval",bad,A),"wrong fallback scope","incorrect reapproval scope")
                deny(packet("optional-reapproval",v,A[:-1]),"underquorum fallback","review quorum absent")
                if mode=="stale":
                    # Funded buyer consumes its balance BEFORE the marker. The
                    # next ordinary reserve cannot bypass missing cofunding.
                    transfer("Buyer","Supplier",1499)
                    assert f.ledger.state["accounts"]["Buyer"]["balance"]==0
                previous=monetary()
                include("optional-reapproval",v,A)
                marker_financial_unchanged=previous==monetary()
                assert marker_financial_unchanged and "ECO" not in f.ledger.state[P.FIELD]["claims"]
                assert not f.ledger.state[P.FIELD]["optional_reapproval"]["consumed"]
                deny(packet("optional-reapproval",v,A),"duplicate fallback marker","one fixture reapproval only")
                deny(packet("reserve",order("ECO"),A[:-1]),"marker is not ordinary authority","review quorum absent")
                bad=order("ECO");bad["winner"]["atoms"]=1
                deny(packet("reserve",bad,A),"marker is not necessity proof","order or necessity differs")
                if mode=="stale":
                    deny(packet("reserve",order("ECO"),A),"marker does not fund escrow","co-funding missing")
                    transfer("Supplier","Buyer",1000)
                    deny(packet("reserve",order("ECO"),A),"stale next-parent marker","TEST optional prospective ceiling")
                else:
                    include("reserve",order("ECO"),A)
                    assert f.ledger.state[P.FIELD]["optional_reapproval"]["consumed"]
                    deny(packet("settle",settle("ECO"),R),"marker and reserve not delivery","settlement refused")
                    include("earn",earn("ECO"),E)
                    eco=include("settle",settle("ECO"),R)
                    deny(packet("settle",settle("ECO"),R),"fallback payout cannot repeat","settlement refused")
            include("settle",settle("AB"),R)
        if eco:
            deny(packet("settle",settle("ECO"),R),"paid optional claim cannot settle twice","settlement refused" if f.ledger.height<P.B_END else "synthetic founding mandate expired")
        else:
            assert "ECO" not in f.ledger.state[P.FIELD]["claims"]
        assert f.ledger.height=={"early":12,"standdown":9,"fallback":13,"stale":12}[mode]
        # Actual installed native wallet follower applies each signed suffix;
        # reopen after process-local loss and reverify all committed effects.
        with network.follower() as follower:
            for seal in f.seals[1:]:follower.apply(seal)
            assert state_head(follower.ledger)==head()
        net2=wallet_network.WalletNetwork(td/"wallet",allow_valueless_loopback=True)
        with net2.follower() as follower:
            assert state_head(follower.ledger)==head()
            proof=sdk.balance_proof(follower.ledger,"Supplier")
            p=head()
            balance=sdk.verify_balance_proof(proof,chain_id=origin,height=p["height"],tip=p["block_id"],
                state_root=p["state_root"],account="Supplier")
            assert int(balance)==f.ledger.state["accounts"]["Supplier"]["balance"]
            # Archive API has all post-bootstrap native certificates. Exact
            # signed settlement identity occurs once, never inferred from balance.
            with follower.certified_blocks() as entries: blocks=list(entries)
            matches=[b for b in blocks if b["body"]["transactions"][0]==sec]
            assert len(matches)==1
            if eco:assert len([b for b in blocks if b["body"]["transactions"][0]==eco])==1
        # Also independently verify from full origin, no checkpoint shortcut.
        H=NativeHistory(g,origin,lambda n:f.seals[n-1])
        l,blocks=H.advance(f.ledger.height,f.ledger.tip,checkpoint=head())
        assert state_head(l)==head() and l.state[P.FIELD]==f.ledger.state[P.FIELD]
        assert l.state["accounts"]["Owner"]["balance"]==P.OPEN
        # Validate the exact receipt identity and unchanged earned principal.
        assert l.state[P.FIELD]["issued"]==dict(FRONTIER=10_000_000,SECURITY=4000,ECOSYSTEM=3000 if eco else 0,TREASURY=0)
        assert l.state[P.FIELD]["reserved"]==dict.fromkeys(P.CAP,0)
        assert int(sdk.native_supply(l)["total"])==P.OPEN+(10_007_000 if eco else 10_004_000)
        # Public native TEST evidence only, no private keys.
        def emit(n,obj):(out/n).write_bytes(canonical(obj)+b"\n")
        emit("genesis.json",g);emit("witness-policy.json",wpolicy);emit("wallet-profile.json",profile)
        emit("H1-checkpoint.json",bundle)
        for n,seal in enumerate(f.seals,1):emit(f"seal-{n}.json",seal)
        report=dict(scope="fresh synthetic TEST chain; C1 closed SEC/ECO/AB optional decay and separate fallback; no production authority",mode=mode,source=P.SOURCE,
                    head=head(),checks=negatives,settled=l.state[P.FIELD],supply=sdk.native_supply(l),founder_balance=P.OPEN,
                    wallet_balance_proof=balance,c1_manifest=P.C1,override_manifest=P.OVERRIDE_C1,optional_ceiling_atoms=P.optional_cap(l.state[P.FIELD]["progress"]),
                    marker_financial_unchanged=marker_financial_unchanged,witnessed_bootstrap_height=1,retained_SEC_receipt_matches=1,retained_ECO_receipt_matches=1 if eco else 0,
                    full_native_replay_height=H.ledger.height,proof_scope="native 4 validators, 3 signatures by phase; 3 synthetic witness roles 2 sign H1; common controller")
        emit("summary.json",report)
        return report
if __name__=="__main__":print(json.dumps(main(Path(sys.argv[1]).resolve(),mode=sys.argv[2]),indent=2,sort_keys=True))
