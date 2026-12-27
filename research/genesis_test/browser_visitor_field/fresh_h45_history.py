"""H45 private browser feed. Inputs are independently pinned by the controller.
No authority, network access, key operations or activation. The caller must
authenticate the decision, retained history, operator IDs and current time.
"""
from fresh_h45_receipts import check_floor, registration, settlement, digest
from h3_payment_readback import verified_h3_renewal
from fresh_h45_provider import H3
from base64 import b32encode
from hashlib import sha256
import re
from time import time
from cryptogenesis import history, submission
from cryptogenesis.codec import canonical
from qualification.native_history import NativeHistory
from qualification.unified_network import StandardCrypto

GENESIS = "91a46050af0da613c3f6f7e885c7f58dcec8f7ee0c9f3992f70704af4b724a70"
PORT = "d74455537cf926dfe975f53113b992e99c90f44ee765529fdc9428d352b21658"
KINDS = ("seals","receipts","checkpoints")
VISITOR = re.compile(r"wallet-[a-f0-9]{40}")

def needed(value, reason):
    if not value:
        raise ValueError(reason)

def h(data):
    return sha256(data).hexdigest()

def cid(raw):
    return "b"+b32encode(b"\x01\x55\x12\x20"+sha256(raw).digest()).decode("ascii").lower().rstrip("=")

def publish(funded, original, archived, renewed, new_seals, checkpoints, *,
            prior, browser_source, out, stop, retained_pin, ttl,
            grant_id=None, sponsor_id=None, payment_id=None,clock=time):
    """Create only a new private directory. Never promote current.json."""
    floor=check_floor(funded)
    profile=funded["profile"]
    policy,pin=profile["policy"],profile["pin"]
    genesis=profile["genesis"]
    backend=StandardCrypto()
    count=len(new_seals)
    needed(len(original)==3 and len(archived)==2 and count==len(checkpoints) and 0<=count<=2
           and floor.tip==H3 and h(canonical(genesis))==GENESIS
           and digest(funded["retained"])==retained_pin and original[2]==funded["seal"]
           and type(stop) is int and int(clock())<stop,"wrong private history")
    needed((grant_id is not None)==(sponsor_id is not None)==(count>=1)
           and (payment_id is not None)==(count==2),"wrong receipt phase")
    verified_h3_renewal(floor,funded["retained"],renewed,tip_pin=H3,retained_pin=retained_pin,
        witness_policy=policy,witness_pin=pin,backend=backend,now=int(clock()),stop=stop)
    expected=[floor]
    if count:
        four,visitor=registration(funded,new_seals[0],sponsor_id,grant_id,ttl)
        expected.append(four)
    if count==2:
        expected.append(settlement(funded,new_seals[0],sponsor_id,grant_id,ttl,new_seals[1],payment_id))
    ss=[*original,*new_seals]
    ww=[*archived,renewed,*checkpoints]
    chain=policy["chain_id"]
    from types import ModuleType
    needed(h(browser_source)==PORT,"stock browser verifier differs")
    browser=ModuleType("stock_browser")
    exec(compile(browser_source,"stock_browser.py","exec"),browser.__dict__)
    anchors=[]
    for i,bundle in enumerate(ww,1):
        a, keys=history.authenticate(policy,pin,bundle,backend=backend,
            at_unix=bundle["statement"]["issued_at"] if i<3 else int(clock()),
            previous=anchors[-1] if anchors else None)
        needed(a["height"]==i,"noncontiguous history")
        if i>=3:
            needed(bundle["statement"]["valid_until"]>stop and len(bundle["approvals"])==2
                   and a["block_id"]==expected[i-3].tip and
                   a["state_root"]==expected[i-3].state_commitment(),"wrong witnessed state")
        anchors.append(a)
    replay=NativeHistory(genesis,chain,lambda height:ss[height-1],backend=backend,witness_keys=keys)
    body=lambda index:ss[index-1]["native_block"]["body"]
    parts={"profile":canonical(dict(genesis=genesis,chain=chain,policy=policy,pin=pin)).decode(),**{k:[] for k in KINDS}}

    for i, (s,w,a) in enumerate(zip(ss,ww,anchors,strict=True),1):
        state,_=replay.advance(i,a["block_id"],checkpoint=a)
        needed(state.state_commitment()==a["state_root"],"replayed state differs")
        txs=body(i)["transactions"]
        needed(len(txs)==1,"scope allows exactly one certified operation per block")
        tx=txs[0]; txid=submission.transaction_id(tx); b=tx["body"]
        accounts=state.state["accounts"]
        needed(sum(x["balance"] for x in accounts.values())==10000,"TEST supply differs")
        if i==2:
            needed(accounts["sponsor"]["nonce"]==0 and accounts["sponsor"]["balance"]==9799
                   and tuple(accounts[n]["balance"] for n in ("alice","bob","fees"))==(89,93,18),
                   "certified H2 commissioning balance mismatch")
        if i==3:
            old=b["payload"].get("account")
            needed(old==funded["grant_account"] and b["kind"]=="sponsor_account" and b["actor"]=="sponsor" and b["nonce"]==0
                   and isinstance(old,str) and VISITOR.fullmatch(old)
                   and b["payload"].get("amount")==100 and b["payload"].get("fee")==14
                   and accounts[old]["balance"]==100,"grant exceeds exact approved scope")
        if i>=3:
            needed(state.tip==expected[i-3].tip and accounts[funded["grant_account"]]["balance"]==100
                   and accounts[funded["grant_account"]]["nonce"]==0,"original grant changed")
        if i>=4:
            needed(txid==(sponsor_id if i==4 else payment_id),"wrong new receipt")
        packet=submission.browser_settlement(state,w,body,txid,i,at_unix=a["issued_at"])
        parts["seals"].append(canonical(s,max_bytes=state.round_envelope_budget).decode())
        parts["receipts"].append(canonical([dict(certificate=s["native_block"]["certificate"],packet=packet)]).decode())
        parts["checkpoints"].append(canonical(w).decode())
    objects={}
    def put(raw):
        if isinstance(raw,str): raw=raw.encode()
        needed(len(raw)<=1048576,"private browser feed object exceeds the pinned reader wire format")
        k=cid(raw); objects[k]=raw; return k
    pcid=put(parts["profile"])
    manifest={"schema":"join-native-history-1","profile":pcid}
    previous=None
    for i in range(len(ss)):
        refs={k:put(parts[k][i]) for k in KINDS}
        if not i: manifest.update({k:[v] for k,v in refs.items()})
        previous=put(canonical(dict(schema="node-native-chunk-1",height=i+1,profile=pcid,previous=previous,**refs)))
    root=cid(canonical(manifest))
    def pins(index):
        return dict(chain=chain,pin=pin,cid=root,height=index,tip=anchors[index-1]["block_id"],
                    head=h(parts["checkpoints"][index-1].encode()))
    reader_pins,legacy_wallet_floor,final=pins(1),pins(2),pins(len(ss))
    # Preserve the historical H2 bytes and set the live wallet floor to
    # the already-funded H3 rather than the old registration floor.
    wallet_floor=pins(3) if len(ss)>=3 else legacy_wallet_floor
    rd=browser.Reader(browser.decode_parts(parts),final)
    needed(rd.rows[0]["receipt"]["block_hash"]==reader_pins["tip"],"stock reader H1 differs")
    needed(rd.rows[1]["receipt"]["block_hash"]==legacy_wallet_floor["tip"],"stock reader H2 differs")
    needed(prior["readerPins"]==reader_pins and prior["walletFloor"]==legacy_wallet_floor,
           "original H1 or H2 differs")
    needed(all(rd.rows[i]["receipt"]["block_hash"]==a["block_id"] for i,a in enumerate(anchors)),
           "stock reader and native replay disagree")
    if count==2:
        proof=browser.payment_receipt(parts,reader_pins,payment_id)
        needed(proof["height"]==5 and proof["to"]=="alice" and proof["sender"]==visitor
               and proof["amount"]==7 and proof["fee"]==9 and proof["signed"]>=3,"wrong browser payment")
    feed=canonical(dict(schema="node-native-feed-2",entries=[
        dict(chain=chain,height=len(ss),cid=previous,tip=final["tip"],ids=rd.rows[-1]["ids"])]))
    pins_payload=canonical(dict(readerPins=reader_pins,walletFloor=wallet_floor,
                            height=len(ss),fresh=True,latest=final,
                            witnessIssuedAt=ww[-1]['statement']['issued_at'],witnessValidUntil=ww[-1]['statement']['valid_until']))
    needed(int(clock())<stop,"expired before writing")
    out.mkdir(mode=0o700)
    (out/"objects").mkdir(mode=0o700)
    manifest={}
    for name,raw in [("feed.json",feed),("pins.json",pins_payload)]+[
        ("objects/"+key,data) for key,data in sorted(objects.items())]:
        (out/name).write_bytes(raw); manifest[name]=h(raw)
    (out/"SHA256SUMS").write_text("".join(f"{v}  {k}\n" for k,v in sorted(manifest.items())),encoding="ascii")
    needed(int(clock())<stop,"expired during staging")
    return dict(height=len(ss),snapshot=h((out/"SHA256SUMS").read_bytes()),
                walletFloor=wallet_floor,readerPins=reader_pins,activation=False)
