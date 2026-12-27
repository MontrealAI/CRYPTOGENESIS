"""Inactive UI candidate over the exact idle-expiry revision."""
import json
import shutil
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"light_expiry"))
from compose import build as parent_build, names, need, read, sha

PARENT = "37350565d30c0f4d12563bdde1f295c1f8a194c5acb545714fd3f7f3428b4309"


def build(source,path):
    prior = path/"parent"
    prior.mkdir(mode=0o700)
    need(parent_build(source,prior)==PARENT)
    parent = json.loads(read(prior/"inactive.json",PARENT))
    dest = path/"overlay"
    shutil.copytree(prior/"overlay",dest)
    target = dest/"community_public_render.py"
    original = read(target,parent["files"][target.name]).decode()
    edits = [
        ("  async function read() {",(HERE/"immediate.js").read_text()+"  async function read() {"),
        ("      actionEpoch=pageEpoch","      contended=false\n      actionEpoch=pageEpoch"),
        ("        note.textContent=uncertain ? words.pending : t(",
         "        note.textContent=uncertain ? words.pending : contended ? contentionMessage() : t("),
        ("    await navigator.locks.request(key,async()=>{","    await immediate.request(key,async()=>{"),
        ("      signer:(secret,network,request)=>{","      locks:immediate,\n      signer:(secret,network,request)=>{")
    ]
    anchor = "    return ui\n"
    need(original.count(anchor)==1)
    additions = "".join("    edit("+repr(a)+","+repr(b)+")\n" for a,b in edits)
    updated = original.replace(anchor,additions+anchor)
    compile(updated,str(target),"exec")
    target.write_text(updated)
    pins = {name:sha((dest/name).read_bytes()) for name in sorted(names(dest))}
    need(set(pins)==set(parent["files"]) and len(pins)==37)
    need([n for n in pins if pins[n]!=parent["files"][n]]==[target.name])
    raw = json.dumps(dict(scope="LIGHT-preflight-lock/1",signing=False,live=False,
                          parent=PARENT,files=pins),sort_keys=True,separators=(",",":")).encode()
    with (path/"review.json").open("xb") as stream:
        stream.write(raw)
    for name,digest in pins.items():
        read(dest/name,digest)
    return sha(raw)
