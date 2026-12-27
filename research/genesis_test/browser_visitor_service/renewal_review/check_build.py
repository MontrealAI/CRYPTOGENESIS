"""Reproduce twice, refuse unsafe inputs and verify all file hashes offline."""
from pathlib import Path
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
from build_candidate import build, names, need, sha

EXPECTED="d9ce1f50cb61c048bb8f28f35acbd64fc2c3fa62d0915e0514c1a891ed5c1d54"


def refused(source, output):
    try:
        build(source, output)
    except (OSError, ValueError):
        return
    raise AssertionError("Unexpected build acceptance")


def check(source, root):
    a,b=root/"a",root/"b"
    need(build(source,a)==build(source,b)==EXPECTED)
    raw=(a/"candidate.json").read_bytes()
    need(raw==(b/"candidate.json").read_bytes() and sha(raw)==EXPECTED)
    doc=json.loads(raw)
    need(doc["signing"] is False and doc["live"] is False)
    need(names(a/"overlay")==names(b/"overlay")==set(doc["files"]))
    for name,digest in doc["files"].items():
        content=(a/"overlay"/name).read_bytes()
        need(content==(b/"overlay"/name).read_bytes() and sha(content)==digest)
    refused(source,a)
    need((a/"candidate.json").read_bytes()==raw)
    fixture=root/"fixture"
    shutil.copytree(source,fixture)
    refused(fixture,fixture/"nested")
    extra=fixture/"extra"
    extra.touch()
    refused(fixture,root/"unknown")
    extra.unlink()
    target=fixture/"public"/"entrance.mjs"
    target.write_bytes(target.read_bytes()+b" ")
    refused(fixture,root/"changed")
    target.unlink()
    refused(fixture,root/"missing")
    target.symlink_to(source/"public"/"entrance.mjs")
    refused(fixture,root/"link")
    need(set(root.iterdir())=={a,b,fixture} and not (fixture/"nested").exists())
    print("PASS two identical 37-file builds and six refusals",EXPECTED)


if __name__=="__main__":
    os.umask(0o077)
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(sys.argv[1]).absolute(), Path(tmp))
