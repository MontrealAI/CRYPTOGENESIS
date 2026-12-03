"""Extract only registered public training objects from authenticated existing histories."""

import argparse
import gzip
from hashlib import file_digest, sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile, ZipInfo, ZIP_STORED


BASE = "c28c8b96ee8aed4569fa3cecbda7c47ef7e6b997"
DOMAIN = "13ae47e0ce2e97a3491e01eb6aeb9782db8e03e2"
DOMAIN_PATH = "docs/evidence/stellar-domain-escrow/"
ARCHIVE = "e1521fdc1b14d5e0a706a8cfe82d2217098eb7f8420ecb68c9c2d43e4b91ab13"
DOMAIN_ZIP = "a4de531a9ce7d2fd83cc98abd0ff7e9dd6c5b00109a9e394dd5ccd0b26f77610"


def h(raw):
    return sha256(raw).hexdigest()


def git(repo, revision, path):
    return subprocess.check_output(["git","-C",str(repo),"show",revision+":"+path])


def build(repo, populated, package, manifest):
    with populated.open("rb") as f:
        if file_digest(f,"sha256").hexdigest()!=ARCHIVE:
            raise ValueError("populated source archive differs from separately registered SHA-256")
    objects={}
    def add(ident, family, selector, raw):
        objects[ident]=(family,selector,raw)
    for path in ("ledger.jsonl","snapshot.json"):
        add("pages-"+path,"pages","explorer/"+path,git(repo,BASE,"explorer/"+path))
    body=git(repo,DOMAIN,DOMAIN_PATH+"history.zip")
    if h(body)!=DOMAIN_ZIP:raise ValueError("original public domain ZIP differs")
    with ZipFile(BytesIO(body)) as z:
        for name in ("genesis.json","head.json","authority.json","messages/lot-a-grant.json","seals/00000001.json","seals/00000002.json"):
            add("domain-"+name.replace("/","-"),"domain",name,z.read(name))
    for path in ("authority-pin.json","trace-pin.json"):
        add("domain-"+path,"domain","git:"+DOMAIN_PATH+path,git(repo,DOMAIN,DOMAIN_PATH+path))
    with ZipFile(populated) as z:
        for path in ("genesis.json","head.json","certification.json","recovery-pin.json","recovery-checkpoint.json"):
            add("populated-"+path,"populated",path,z.read(path))
        shard=sorted(n for n in z.namelist() if n.startswith("seals/") and n.endswith(".jsonl.gz"))[0]
        with z.open(shard) as stream, gzip.GzipFile(fileobj=stream) as decoded:
            for line in (1,2):
                item=decoded.readline(2*1024*1024)
                if not item.endswith(b"\n") or not json.loads(item):raise ValueError("source signed line absent or too large")
                add(f"populated-first-shard-line-{line}.jsonl","populated",f"{shard}#uncompressed-jsonl-line={line}",item)
    package.parent.mkdir(parents=True,exist_ok=True)
    with ZipFile(package,"w") as z:
        for ident,(_,_,raw) in sorted(objects.items()):
            info=ZipInfo(ident,(2026,12,3,0,0,0));info.compress_type=ZIP_STORED;info.external_attr=0o100644<<16
            z.writestr(info,raw)
    data={"schema":"civilization.genesis.public-training-objects.v1","scope":"Public engineering examples only. These items are already disclosed; the independent evaluator controls new receiver assignments, sources, constraints and protected cases.",
          "training_zip":{"bytes":package.stat().st_size,"sha256":h(package.read_bytes())},
          "sources":[{"id":"pages","repository":"https://github.com/MontrealAI/CRYPTOGENESIS","commit":BASE,
                      "independent_anchor":"explorer/snapshot.json in the enrolled Git commit; certified 2-block valueless native ledger"},
                     {"id":"domain","repository":"https://github.com/MontrealAI/CRYPTOGENESIS","commit":DOMAIN,"path":DOMAIN_PATH+"history.zip",
                      "sha256":DOMAIN_ZIP,"bytes":len(body),"independent_anchors":["authority-pin.json","trace-pin.json"]},
                     {"id":"populated","source_revision":"6209e9b5a2b7883633975c7bdce39370f7d3068f","independent_reader":"6461b5ac6910513cd8dedab99107b3037138f037",
                      "name":"SOVEREIGN_OMEGA_32776_Account_Funded_History.zip","bytes":populated.stat().st_size,"sha256":ARCHIVE,"regular_members":9070,
                      "head_sha256":"2845f13e1a6e05454fd8eee620cae52f660ee11d16bf406149fd3b5f327cc427","accounts":32776,"blocks":4719,
                      "custody":"Previously retained, independently verified original research archive, not the as-yet-unissued RC.7 release."}],
          "objects":[{"id":i,"source":f,"selector":s,"bytes":len(b),"sha256":h(b)} for i,(f,s,b) in sorted(objects.items())]}
    manifest.write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")
    print(len(objects),package.stat().st_size,data["training_zip"]["sha256"])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("repo","populated","package","manifest"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args();build(a.repo,a.populated,a.package,a.manifest)
