"""Package only authenticated, synthetic TEST blocks and public audit inputs."""
import base64
import hashlib
import json
import sys
import zipfile
from pathlib import Path
from port import canonical, digest, replay
from cryptogenesis.codec import loads

def cid(raw):
    return 'b'+base64.b32encode(bytes([1,85,18,32])+hashlib.sha256(raw).digest()).decode().lower().rstrip('=')

def require(condition, error):
    if not condition:
        raise ValueError(error)

def load(p):
    return json.loads(p.read_bytes())

def write(path, obj):
    with path.open("x") as f:
        json.dump(obj,f,separators=(",",":"))

def pack(source, out, count):
    out.mkdir()
    roots=[load(source/f"h{i}.json")["cid"] for i in range(1,count+1)]
    names=set()
    def get(name):
        raw=(source/"blocks"/name).read_bytes()
        require(cid(raw)==name and len(raw)<=1048576,"invalid block")
        names.add(name)
        return loads(raw)
    for height,root in enumerate(roots,1):
        record=get(root)
        require(set(record)=={"schema","profile","receipts","seals","checkpoints"} and
                record["schema"]=="join-native-history-1","wrong manifest")
        profile=get(record["profile"])
        for k in ("seals","receipts","checkpoints"):
            require(len(record[k])==height,"truncated manifest")
            for key in record[k]:
                get(key)
    require(len(names)==4*count+1,"history is not one prefix chain")
    with zipfile.ZipFile(out/"blocks.zip","x") as z:
        for name in sorted(names):
            z.writestr(zipfile.ZipInfo(name),(source/"blocks"/name).read_bytes(),zipfile.ZIP_DEFLATED)
    tip=get(record["checkpoints"][20])["statement"]["block_id"]
    header=dict(anchor=load(source/"anchor.json"),roots=roots,genesis=digest(profile["genesis"]),tip21=tip,
                blocksSHA256=hashlib.sha256((out/"blocks.zip").read_bytes()).hexdigest())
    write(out/"continuity.json",header)
    if count==24:
        trial=load(source/"trial.json")
        write(out/"metadata.json",{k:trial[k] for k in ("checks","states","work")})
        write(out/"build.json",load(source/"build.json"))
        for name in ("first-report","followup-report"):
            write(out/(name+".json"),load(source/(name+".json")))

def restore(source,out):
    header=load(source/"continuity.json")
    require(hashlib.sha256((source/"blocks.zip").read_bytes()).hexdigest()==header["blocksSHA256"],"pack digest")
    out.mkdir()
    with zipfile.ZipFile(source/"blocks.zip") as z:
        def get(name):
            require(z.getinfo(name).file_size<=1048576,"size")
            raw=z.read(name)
            require(name==cid(raw),"raw digest")
            return loads(raw)
        roots=header["roots"]
        require(len(roots)==24,"wrong count")
        root=get(roots[-1])
        for i,key in enumerate(roots,1):
            require(get(key)=={k:v[:i] if isinstance(v,list) else v for k,v in root.items()},"fork")
        data=get(root["profile"])
        for k in ("seals","receipts","checkpoints"):
            data[k]=[get(name) for name in root[k]]
    pin=header["anchor"]
    require(pin["chain"]==data["chain"] and pin["pin"]==data["pin"] and pin["cid"]==roots[0]
            and pin["head"]==digest(data["checkpoints"][0]) and digest(data["genesis"])==header["genesis"],"pins")
    current,_,rows=replay(data,False,recover=True)
    require(rows[0]["receipt"]["block_hash"]==pin["tip"] and
            rows[20]["receipt"]["block_hash"]==header["tip21"],"tip")
    for name,h,key in [("first-report",6,"join-qualification"),("followup-report",16,"join-followup")]:
        from cryptogenesis.codec import digest as dual
        result=load(source/(name+".json"))
        txs=[s["native_block"]["body"]["transactions"][0]["body"] for s in data["seals"][:h]]
        grants=[t["payload"]["account"] for t in txs if t["kind"]=="sponsor_account"]
        computed=dict(grants=len(set(grants)),fees=sum(r["fees"] for r in rows[:h]),blocks=h,
                      sent=sum(t["payload"]["amount"] for t in txs if t["kind"]=="transfer" and t["actor"] in grants))
        spec=dict(chain=pin["chain"],root=roots[h-1],tip=rows[h-1]["receipt"]["block_hash"],
                  task="reconcile visitor grants, transfers and all ledger fees through the pinned tip")
        a=dual("join-check-spec-1",spec)
        b=dual("join-check-result-1",[a,computed])
        require(result==dict(spec=a,evidence=b,verdict=dual("join-review-1",[a,b,True]),report=computed),"artifact")
        job=current.state["compute"]["jobs"][key]
        require(all(result[k]==job[k] for k in ("spec","evidence","verdict")),"wrong settlement")
    write(out/"trial.json",dict(history=data,**load(source/"metadata.json")))
    write(out/"build.json",load(source/"build.json"))
    print(current.height,current.tip,digest(rows))

if __name__=="__main__":
    mode,source,out=sys.argv[1:]
    if mode=="pack":
        pack(Path(source),Path(out),24)
    elif mode=="restore":
        restore(Path(source),Path(out))
    else:
        raise ValueError("pack or restore")
