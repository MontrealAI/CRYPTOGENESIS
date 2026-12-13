"""Independently replay a stopped producer's sealed history and every adverse proof.

No signing, dispatch or successful receipt. Keep witnesses for a later height
outside the prefix collected by the operator, even if they are valid.
"""
from collections import defaultdict
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import failed_subsets
import ladder_index
import exact_duty
import rotation_readback
import reader_recovery as reg
from exact_ladder import require,geometry
from subset_replay import proofs, StandardNativeLedger, checkpoint, verify_certified, wallet, codec

INDEX="022e142335776467784495d3f7536f08f000004b79ab684dc77b10af6bee3723"


def digest(raw):
    return sha256(raw).hexdigest()


class Pages:
    """Index the authenticated stream by offset, including objects crossing parts."""
    def __init__(self,root,manifest):
        self.root=root
        self.width=manifest["target_bytes"]
        self.by_height=defaultdict(list)
        self.index={}
        self.pages={}
        offset=0
        for key,n in manifest["objects"]:
            self.index[key]=(offset,n)
            offset+=n
        require(offset==manifest["stored"] and not manifest["unavailable"],"missing evidence")
        for key in self.index:
            if key.startswith("manifest/"):
                raw=self.load(key)
                require(raw.endswith(b"\n"),"torn manifest")
                height=codec.loads(raw[:-1])["anchor"]["height"]
                require(type(height) is int and height>0,"bad anchor")
                self.by_height[height].append(key)
            elif key.startswith("page-index/"):
                data=self.load(key)
                refs=[data[i:i+32].hex() for i in range(0,len(data),32)]
                parts=[self.load(k) for k in refs]
                require(all(len(p)==proofs.PAIR_BYTES for p in parts),"invalid pair")
                self.pages[digest(b"".join(parts))]=refs

    def load(self,key):
        offset,size=self.index[key]
        buf=bytearray()
        while len(buf)<size:
            i,j=divmod(offset+len(buf),self.width)
            length=min(self.width-j,size-len(buf))
            with (self.root/f"{i:06}.bin").open("rb") as f:
                f.seek(j)
                data=f.read(length)
            require(len(data)==length,"truncated proof")
            buf.extend(data)
        require(digest(buf)==key.split("/")[-1],"proof hash drift")
        return bytes(buf)

    def page(self,key,limit):
        raw=self.load(key) if key in self.index else b"".join(self.load(k) for k in self.pages[key])
        require(len(raw)==limit and digest(raw)==key,"proof page mismatch")
        return raw

    def seal(self,key,anchor):
        return proofs.reconstruct(self.load(key)[:-1],self.page,"seal",anchor)["seal"]


def check_group(pages,parent,keys,target):
    anchor=proofs.anchor(parent)
    for key in keys:
        child=verify_certified(parent,pages.seal(key,anchor))
        require(checkpoint(child)==target,"adverse proof diverged")


def wait(workers):
    pid=workers.pop(0)
    require(os.waitpid(pid,0)==(pid,0),"independent subset replay failed")


def compare(pages,parent,keys,target,workers,width):
    # A child receives an immutable fork of this verified parent. Never send
    # keys or untrusted serialized Python objects between workers.
    if width==1:
        check_group(pages,parent,keys,target)
        return
    if len(workers)>=width-1:
        wait(workers)
    pid=os.fork()
    if pid==0:
        try:
            check_group(pages,parent,keys,target)
        except BaseException:
            import traceback
            traceback.print_exc()
            os._exit(1)
        os._exit(0)
    workers.append(pid)


def replay(public,width=1):
    require(1<=width<=len(os.sched_getaffinity(0)),"unavailable reader CPU allocation")
    require(ladder_index.index(public,INDEX)==INDEX,"wrong original inventory")
    rotation_readback.install(public)
    root=public/"stage-250/native"
    folder=root/"adverse-subsets"
    pin=exact_duty.read(public/"inventory.json")["stage-250/native/adverse-subsets/manifest.json"][1]
    audit=failed_subsets.readback(root,pin)
    pages=Pages(folder,exact_duty.read(folder/"manifest.json"))
    draw,(_,_,roles,_)=exact_duty.require_draw(root,geometry(250),reg.DRAW)
    chain=StandardNativeLedger(wallet.read_json(root/"genesis.json"))
    require(chain.committee_test and chain.chain_id==draw["chain_id"] and
            chain.genesis["native_asset"]["symbol"]=="TEST" and "financial_authority" not in chain.genesis,
            "different TEST chain")
    end=len(list((root/"seals").iterdir()))
    last=max(pages.by_height)
    require(end<=last<=end+1 and sorted(pages.by_height)==list(range(1,last+1)),"gapped witness stream")
    pids=None
    workers=[]
    total=0
    try:
        with (root/"local-runtime-samples.jsonl").open("rb") as samples:
            for h,raw in zip(range(1,end+1),samples,strict=True):
                seal=proofs.load(root/"seals"/f"{h:08}","seal",proofs.anchor(chain))["seal"]
                child=verify_certified(chain,seal)
                row=exact_duty.parse(raw)
                require(row["height"]==child.height==h and row["tip"]==child.tip,"sample drift")
                if h>=501:
                    pids=exact_duty.workers(row,dict(resulting=sorted(child._state["validators"])),roles,pids)
                keys=pages.by_height[h]
                compare(pages,chain,keys,checkpoint(child),workers,width)
                total+=len(keys)
                chain=child
                if h%100==0:
                    print("checked through",h,"pending readers",len(workers),file=sys.stderr,flush=True)
    finally:
        failures=[]
        for pid in workers:
            if os.waitpid(pid,0)!=(pid,0):
                failures.append(pid)
        require(not failures,"failed independent reader")
    extra=None
    if last>end:
        keys=pages.by_height[last]
        first=pages.seal(keys[0],proofs.anchor(chain))
        child=verify_certified(chain,first)
        check_group(pages,chain,keys[1:],checkpoint(child))
        extra=dict(checkpoint=checkpoint(child),manifests=len(keys),full_report=False)
        total+=len(keys)
    require(ladder_index.index(public,INDEX)==INDEX,"original inventory changed")
    return dict(inventory=INDEX,run=reg.RUN,source=reg.SOURCE,adverse=audit,
                collected=checkpoint(chain),outside_prefix=extra,all_verified_manifests=total,
                stable_runtimes_h501_to_end=len(pids or {}),decision="HOLD",qualification_credit=False)


if __name__=="__main__":
    require(sys.flags.isolated and __debug__,"isolated reader required")
    print(json.dumps(replay(Path(sys.argv[1]),int(sys.argv[2])),sort_keys=True))
