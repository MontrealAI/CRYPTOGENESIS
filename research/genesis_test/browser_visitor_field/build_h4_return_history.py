"""Prepare the returning-wallet H3/H4 key-free browser feed for Community TEST 00001.

Reads only approved public Genesis/certificates/witnesses. No sockets, signing,
runtime activation, payment dispatch or key access. A historical rehearsal is
never a ready-to-serve snapshot. Use the authenticated original #295 runtime.
"""
from argparse import ArgumentParser
from base64 import b32encode
from hashlib import sha256
from importlib.util import spec_from_file_location, module_from_spec
import json
from pathlib import Path
import re
from time import time
from zipfile import ZipFile
from cryptogenesis import history, submission
from cryptogenesis.codec import canonical
from qualification.native_history import NativeHistory
from qualification.unified_network import StandardCrypto

GENESIS = "91a46050af0da613c3f6f7e885c7f58dcec8f7ee0c9f3992f70704af4b724a70"
H2_SEAL = "8825ef4705f0522c4ebd19ca8e70efcc5b73017214ad611b5a37d2ceede95d81"
H2_ARCHIVE_WITNESS = "0058d10ae1ec9b078eb8d60f3a8ec46b48d194d8454944d7e52e028782218ba2"
PORT = "d74455537cf926dfe975f53113b992e99c90f44ee765529fdc9428d352b21658"
KINDS = ("seals","receipts","checkpoints")
HEX = re.compile(r"[a-f0-9]{64}")
VISITOR = re.compile(r"wallet-[a-f0-9]{40}")

def needed(value, reason):
    if not value:
        raise ValueError(reason)

def h(data):
    return sha256(data).hexdigest()

def read(path):
    raw = path.read_bytes()
    needed(0 < len(raw) <= 4*1024*1024, "unexpected public proof size")
    return raw

def cid(raw):
    return "b"+b32encode(b"\x01\x55\x12\x20"+sha256(raw).digest()).decode("ascii").lower().rstrip("=")

def cp(raw):
    val=json.loads(raw)
    return val["checkpoint"] if "checkpoint" in val else val

def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--review",type=Path,required=True)
    parser.add_argument("--port",type=Path,required=True)
    parser.add_argument("--block",nargs=2,action="append",type=Path,required=True,metavar=("SEAL","WITNESSED"))
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--field-fresh",action="store_true")
    parser.add_argument("--grant-id")
    parser.add_argument("--payment-id")
    parser.add_argument("--prior-pins",type=Path,help="Original H1/H2 field pins, required for H3/H4")
    args=parser.parse_args()
    needed(2 <= len(args.block) <= 4, "scope is H2 through H4")
    needed(len(args.block)<3 or (args.grant_id and HEX.fullmatch(args.grant_id)), "require exact reserved grant ID")
    needed(len(args.block)<4 or (args.payment_id and HEX.fullmatch(args.payment_id)), "require exact reserved payment ID")
    needed(len(args.block)<3 or args.prior_pins is not None, "require previously served H1/H2 pins")
    with ZipFile(args.review) as z:
        g=z.read("candidate-genesis.json").removesuffix(b"\n")
        needed(h(g)==GENESIS, "approved Genesis differs")
        genesis=json.loads(g)
        policy=json.loads(z.read("history-witness-policy.json"))
    needed(h(read(args.port))==PORT, "stock browser verifier differs")
    spec=spec_from_file_location("stock_browser",args.port)
    browser=module_from_spec(spec)
    spec.loader.exec_module(browser)
    seals, witnesses=[], []
    for s,w in args.block:
        seals.append(read(s))
        witnesses.append(read(w))
    needed(h(seals[1])==H2_SEAL,"operational H2 seal differs")
    # A live renewed witness must authenticate under the same policy and H2 seal;
    # the archived raw envelope pin is required for the historical baseline input.
    if not args.field_fresh and len(args.block)==2:
        needed(h(witnesses[1])==H2_ARCHIVE_WITNESS,"retained archived H2 witness differs")
    ss=list(map(json.loads,seals))
    ww=list(map(cp,witnesses))
    chain=policy["chain_id"]
    pin=history.policy_digest(policy)
    backend=StandardCrypto()
    anchors=[]
    for bundle in ww:
        a, keys=history.authenticate(policy,pin,bundle,backend=backend,at_unix=bundle["statement"]["issued_at"],
                                       previous=anchors[-1] if anchors else None)
        anchors.append(a)
    needed([p["height"] for p in anchors]==list(range(1,len(ss)+1)),"noncontiguous witness history")
    if args.field_fresh:
        history.authenticate(policy,pin,ww[-1],backend=backend,at_unix=int(time()),minimum_height=len(ss))
    replay=NativeHistory(genesis,chain,lambda height:ss[height-1],backend=backend,witness_keys=keys)
    body=lambda index:ss[index-1]["native_block"]["body"]
    parts={"profile":canonical(dict(genesis=genesis,chain=chain,policy=policy,pin=pin)).decode(),**{k:[] for k in KINDS}}
    visitor=None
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
            visitor=b["payload"].get("account")
            needed(txid==args.grant_id and b["kind"]=="sponsor_account" and b["actor"]=="sponsor" and b["nonce"]==0
                   and isinstance(visitor,str) and VISITOR.fullmatch(visitor)
                   and b["payload"].get("amount")==100 and b["payload"].get("fee")==14
                   and accounts[visitor]["balance"]==100,"grant exceeds exact approved scope")
        if i==4:
            needed(txid==args.payment_id and b["kind"]=="transfer" and b["actor"]==visitor and b["nonce"]==0
                   and b["payload"]==dict(to="alice",amount=7,fee=9)
                   and accounts[visitor]["balance"]==84 and accounts["alice"]["balance"]==96
                   and accounts["fees"]["balance"]==41,"payment exceeds exact approved scope")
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
    if args.prior_pins is not None:
        before=json.loads(read(args.prior_pins))
        needed(before["readerPins"]==reader_pins and before["walletFloor"]==legacy_wallet_floor,
               "already published H1/H2 objects cannot be silently relabeled")
    if len(ss)>=3:
        needed(rd.rows[2]["receipt"]["block_hash"]==wallet_floor["tip"],"stock returning-wallet H3 differs")
    if len(ss)==4:
        proof=browser.payment_receipt(parts,reader_pins,args.payment_id)
        needed(proof["height"]==4 and proof["to"]=="alice" and proof["sender"]==visitor
               and proof["amount"]==7 and proof["fee"]==9 and proof["signed"]>=3,"stock browser payment differs")
    feed=canonical(dict(schema="node-native-feed-2",entries=[
        dict(chain=chain,height=len(ss),cid=previous,tip=final["tip"],ids=rd.rows[-1]["ids"])]))
    pins_payload=canonical(dict(readerPins=reader_pins,walletFloor=wallet_floor,
                            height=len(ss),fresh=args.field_fresh,latest=final,
                            witnessIssuedAt=ww[-1]['statement']['issued_at'],witnessValidUntil=ww[-1]['statement']['valid_until']))
    out=args.out
    out.mkdir(mode=0o700)
    (out/"objects").mkdir()
    manifest={}
    for name,raw in [("feed.json",feed),("pins.json",pins_payload)]+[
        ("objects/"+key,data) for key,data in sorted(objects.items())]:
        (out/name).write_bytes(raw); manifest[name]=h(raw)
    (out/"SHA256SUMS").write_text("".join(f"{v}  {k}\n" for k,v in sorted(manifest.items())),encoding="ascii")
    print(json.dumps(dict(result="verified-browser-feed",height=len(ss),fresh=args.field_fresh,objects=len(objects),
                     checksum_manifest=h((out/"SHA256SUMS").read_bytes()),activation=False),sort_keys=True))

if __name__=="__main__":
    main()
