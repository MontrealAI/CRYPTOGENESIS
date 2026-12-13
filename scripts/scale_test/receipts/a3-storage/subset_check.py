"""Keyless, adverse-only readback of #184 run 49030351092. No branch or run operations."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import monotonic, process_time
from cryptogenesis import codec, wallet
from qualification import proof_components as proofs
from qualification.consensus_scale_ramp import checkpoint
from qualification.unified_network import verify_certified
from qualification.unified_rules import StandardNativeLedger

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import exact_duty as duty
import failed_subsets
import ladder_index
import reader_recovery as reg
import rotation_readback as rotation
from local_scale_evidence import RuntimeRows

INDEX = "022e142335776467784495d3f7536f08f000004b79ab684dc77b10af6bee3723"
MANIFEST = "6d7a48335c87ff45d83f0f328d859ad41c86cdfe7530311439877b0e66ee2b27"


def bind(root):
    assert __debug__ and sys.flags.isolated
    assert ladder_index.index(root,INDEX)==INDEX
    rotation.install(root)
    stage = root/"stage-250"
    assert ladder_index.digest(root/"host.json")==ladder_index.digest(stage/"stage-plan.json")==reg.HOST
    assert (root/"source-tree.txt").read_text().split()==[reg.SOURCE,reg.TREE]
    plan = duty.read(root/"host.json")
    reg.exact.validate(plan,250,reg.SOURCE,reg.TREE)
    assert plan["host"]["run"]==reg.RUN
    return stage/"native",plan


def inspect(root):
    start, cpu = monotonic(), process_time()
    native, plan = bind(root)
    draw, (_, _, roles, _) = duty.require_draw(native, plan["stage"], reg.DRAW)
    summary = failed_subsets.readback(native,MANIFEST)
    assert summary["missing"]==0 and not summary["credit"]
    folder = native/failed_subsets.FOLDER
    data = duty.read(folder/"manifest.json")
    assert data["capacity"]==plan["runtime"]["public_proof_reservation_bytes"]
    offset = 0
    objects = {}
    for key,size in data["objects"]:
        objects[key] = offset,size
        offset += size
    assert len(objects)==summary["objects"] and offset==summary["stored"]

    def load(key):
        start, length = objects[key]
        content = bytearray()
        while len(content)<length:
            i,pos = divmod(start+len(content),data["target_bytes"])
            with (folder/f"{i:06d}.bin").open("rb") as f:
                f.seek(pos)
                chunk = f.read(length-len(content))
            assert chunk
            content.extend(chunk)
        assert sha256(content).hexdigest()==key.split("/")[-1]
        return bytes(content)

    def expand(key):
        row = load(key)
        return b"".join(load(row[k:k+32].hex()) for k in range(0,len(row),32))

    pages, manifests = {}, defaultdict(list)
    for key in objects:
        if key.startswith("page-index/"):
            pages[sha256(expand(key)).hexdigest()] = key
        elif key.startswith("manifest/"):
            raw = load(key)
            assert raw.endswith(b"\n")
            manifests[codec.loads(raw[:-1])["anchor"]["height"]].append(key)

    def read_page(identity, limit):
        raw = expand(pages[identity]) if identity in pages else load(identity)
        assert len(raw)==limit
        return raw

    parent = StandardNativeLedger(wallet.read_json(native/"genesis.json"))
    assert parent.committee_test and parent.genesis["native_asset"]["symbol"]=="TEST"
    assert parent.chain_id==draw["chain_id"] and "financial_authority" not in parent.genesis
    assert sorted(manifests)==list(range(1,708))
    assert sorted(p.name for p in (native/"seals").iterdir())==[f"{h:08}" for h in range(1,707)]
    history = RuntimeRows(native/"local-runtime-samples.jsonl",250)
    tips, counts = {}, []
    for h,row in zip(range(1,707),history,strict=True):
        anchor = proofs.anchor(parent)
        chosen = proofs.load(native/"seals"/f"{h:08}","seal",anchor)["seal"]
        child = verify_certified(parent,chosen)
        assert child.height==h==row["height"] and child.tip==row["tip"]
        if h==493:
            original = duty.workers(row,dict(resulting=draw["rotations"][0]["outgoing"]),roles,None)
        if h==494:
            motion = draw["rotations"][0]
            rotation_proof = rotation.signed(parent,child,chosen,motion)
            ready = rotation.observed(row,motion,roles,original)
        if h==500:
            assert checkpoint(child)==duty.read(native/"cold-proof-recovery.json")["checkpoint"]
        for key in manifests[h]:
            seal = proofs.reconstruct(load(key)[:-1],read_page,"seal",anchor)["seal"]
            assert checkpoint(verify_certified(parent,seal))==checkpoint(child)
        counts.append(len(manifests[h]))
        if h in (494,497,498,500,706):
            tips[h] = checkpoint(child)
        parent = child
        if h%100==0:
            print("Checked",h,sum(counts),file=sys.stderr,flush=True)
    candidates = set()
    for key in manifests[707]:
        seal = proofs.reconstruct(load(key)[:-1],read_page,"seal",proofs.anchor(parent))["seal"]
        candidate = verify_certified(parent,seal)
        assert candidate.height==707
        candidates.add(duty.fp(checkpoint(candidate)))
    assert len(candidates)==1
    assert ladder_index.index(root,INDEX)==INDEX
    return dict(credit=False,decision="HOLD",inventory=INDEX,run=reg.RUN,
                selected_through=parent.height,observed=tips,
                retained=summary,selected_history_subsets=sum(counts),
                beyond_prefix=dict(checkpoint=checkpoint(candidate),verified=len(manifests[707]),
                                   ready_report=False,duty_credit=False),
                h494=dict(proof=rotation_proof,report=ready),cpu_s=process_time()-cpu,elapsed_s=monotonic()-start)


if __name__=="__main__":
    if not __debug__ or not sys.flags.isolated:
        raise RuntimeError("isolated installed Python with assertions required")
    print(json.dumps(inspect(Path(sys.argv[1])),sort_keys=True,indent=2))
