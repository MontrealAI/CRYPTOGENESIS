"""Check a separately pinned public transcript, then replay with signing disabled."""
from hashlib import sha256, sha384, sha3_384
from pathlib import Path
import json
import sys
import zipfile
from cryptogenesis import crypto, codec
from qualification.unified_rules import StandardNativeLedger
from qualification.unified_network import StandardCrypto
from qualification.chartered_controller import installed_host

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def refuse(*a, **kw):
    raise RuntimeError("private operations forbidden")

def canonical(value):
    return json.dumps(value, ensure_ascii=True, separators=(',', ':'), sort_keys=True).encode()

def both(raw):
    return sha384(raw).hexdigest()+":"+sha3_384(raw).hexdigest()

def digest(domain, value):
    return both(b"CRYPTOGENESIS/digest/v1\0"+domain.encode()+b"\0"+canonical(value))

def main(root, receipt, inputs):
    crypto.OpenSSLCrypto.sign = crypto.OpenSSLCrypto.generate = StandardCrypto.sign = refuse
    verify = StandardCrypto().verify
    def check(policy, signatures, message):
        require(set(signatures)=={"ml-dsa-65","slh-dsa-sha2-128f"} and policy["threshold"]==2,
                "require dual-family approval")
        for alg,sig in signatures.items():
            require(verify(alg,policy["keys"][alg],sig,message), "signature")
    def votes(roster, sigs, message):
        require(len(roster)==4 and len(sigs)==3 and sigs.keys() <= roster.keys(), "3 of 4")
        for name,sigs_by_alg in sigs.items():
            check(roster[name],sigs_by_alg,message)
    pin,tip,state = [s.split()[2:] for s in receipt.read_text().splitlines() if s.startswith("PASS ")][0]
    g=codec.loads((root/"origin").read_bytes())
    require(digest("genesis",g)==pin,"origin")
    cfg=g["opening_continuity"]
    p=cfg["panel_recovery"]
    spec=p["restoration"]
    require(cfg["admission_host"]==installed_host(), "different installed application")
    require(g["native_asset"]=={"symbol":"TEST","decimals":9},"wrong asset")
    require(g["accounts"]["founder"]["balance"]==52200000*10**9,"personal allocation")
    require(g["constitutional_test"]["parity_register_sha256"]==spec["pins"]["register"],"register")
    if inputs:
        pdf,audit,registry=inputs
        for name,path in (("pdf",pdf),("register",registry)):
            require(sha256(path.read_bytes()).hexdigest()==spec["pins"][name],name)
        require(sha256(audit.read_bytes()).hexdigest()=="848c78515f0623c80cf5778d623bb09f933df20537071e38d5fe3c9a87b38afa","archive")
        with zipfile.ZipFile(audit) as z:
            require(both(z.read("01-Constitution.md"))==cfg["candidate_text"],"Constitution")
            require(both(z.read("02-Dynasty-Charter.md"))==g["founder_authority"]["continuity_charter"],"Charter")
            require(sha256(z.read("supplement.md")).hexdigest()==spec["pins"]["supplement"],"supplement")
        print("PASS R2 PDF, supplement, register and both native documents")
    previous=pin
    blocks=[]
    office=g["founder_authority"]
    route=next(x for x in office["continuity_book"]["plans"] if x["mode"]=="recovery")
    groups={"governors":dict(g["governors"]), "reviewers":dict(p["review"]["authorities"])}
    for i in range(1,18):
        block=codec.loads((root/f"block-{i:02}").read_bytes())
        b=block["body"]
        require(b["chain_id"]==pin and b["height"]==i and b["parent_hash"]==previous,"ancestry")
        votes(g["validators"],block["certificate"],b"CRYPTOGENESIS/finality/v1\0"+canonical(b))
        tx,=b["transactions"]
        body=tx["body"]
        q=body["payload"]
        def message(role):
            return b"SOVEREIGN/TEST/panels/v1\0"+canonical([role,body])
        if i==3:
            check(office["policy"],tx["signatures"],message("pause"))
            check(office["policy"],tx["proof"]["restore"],message("restore"))
            votes(groups["governors"],tx["approvals"],message("governors"))
            votes(groups["reviewers"],tx["proof"]["reviewers"],message("reviewers"))
        if i in (4,5,9,10,11):
            for role in ("certification","confirmation"):
                votes(spec[role],tx["approvals"][role],message(role))
            check(route["witness_policy"],tx["signatures"],message("event"))
        if i in (5,10):
            notice=b["timestamp"]
        if i in (9,11):
            role=("governors" if i==9 else "reviewers")
            require(q["role"]==role and b["timestamp"]-notice>=14*86400,"order or notice")
            for court in ("hearing","appeal"):
                votes(p["adjudication"][court],tx["proof"][court],message("appointment-clear-"+court))
            old,new=q["appointment"]
            reserve=spec["reserves"][role]
            require(old==spec["order"][role][0] and new==reserve["name"],"ordered replacement")
            check(reserve["policy"],tx["proof"]["possession"],message("possession"))
            del groups[role][old]
            groups[role][new]=reserve["policy"]
        if i>=15:
            msg=b"SOVEREIGN/constitutional-founder/institutional-decision/v1\0"+canonical(body)
            check(route["policy"],tx["signatures"],msg)
            votes(groups["governors"],tx["approvals"],msg)
            for role,seats in (("reviewers",groups["reviewers"]),("participants",g["validators"])):
                votes(seats,tx["proof"][role],b"SOVEREIGN/continuity-amendment/v1\0"+canonical([role,body]))
            for role in groups:
                require(set(q["signers"][role])==set(spec["order"][role][2:])|{spec["reserves"][role]["name"]},
                        "retired or absent approval")
        previous=digest("block",b)
        blocks.append(block)
    require(previous==tip,"final pin")
    print("PASS independent ballot and ancestry checks through 17")
    chain=StandardNativeLedger(g,StandardCrypto())
    for i,block in enumerate(blocks,1):
        chain.commit(block)
        s=chain.state
        a=s["founder_authority"]
        c=a["continuity"]
        require(a["identity"]==office["identity"] and a["generation"]==(1 if i<13 else 2),"holder")
        require(s["accounts"]["founder"]==chain_at_zero if i>1 else True,"personal account")
        if i==1:
            chain_at_zero=s["accounts"]["founder"]
            veto=a["vetoes"]
            require(len(veto)==1,"veto")
        require(a["vetoes"]==veto and sum(v["balance"] for v in s["accounts"].values())==10**18,"invariants")
        if i==2:
            accounts=s["accounts"]
            mandates=a["reserve_mandates"]
            require(mandates["treasury"]["spent_atoms"]==109,"gross reserve debit")
        if i>2:
            require(s["accounts"]==accounts and a["reserve_mandates"]==mandates,"ownership and mandates")
        print(i,a["generation"],c["revision"],c.get("repaired",[]),chain.state_commitment())
    require(chain.tip==tip and chain.state_commitment()==state and c["revision"]==1 and not c["coverage_gap"],"end")
    print("PASS keyless replay",chain.height)
if __name__=="__main__":
    main(Path(sys.argv[1]),Path(sys.argv[2]),[Path(x) for x in sys.argv[3:]])
