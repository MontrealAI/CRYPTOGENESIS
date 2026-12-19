#!/usr/bin/env python3
"""Deterministic protected-TEST packer. No service execution, secret inputs or publication."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import tarfile
import tempfile
import zipfile
import os

SOURCE_SHA = '5561e9c6d8d85562218807a9cf3d24bf219432152a29673cb5278d846ca0deae'
B2_SHA = 'c88a8da4f89a7eade1762e124adaed100fa918ed9a7a2625dc7b5420de7a92c4'
FULL_NAME = 'SOVEREIGN-C1-Four-NODE-TEST-Runtime.zip'
SOURCE_NAME = 'SOVEREIGN-C1-Four-NODE-Source-Bound-UNSIGNED.zip'
HEX = re.compile(r'^[0-9a-f]{64}$')
FILENAME = re.compile(r'^[A-Za-z0-9._-]{1,128}$')
REQUIRED_LICENSES = {'B1/NODE-LICENSE','B1/GOSSIPSUB-LICENSE','B1/DENQUE-LICENSE',
                     'B1/licenses/libsodium23','B1/licenses/libssl3t64','B1/licenses/openssl'}

def need(ok, msg):
    if not ok:
        raise ValueError(msg)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def lock(data):
    result = {}
    for line in data.decode('ascii').splitlines():
        h, name = line.split('  ', 1)
        need(HEX.fullmatch(h) and FILENAME.fullmatch(name) and name not in result
             and name not in {'..','.','FILES.sha256'}, 'Invalid source lock')
        result[name] = h
    need(len(result)==23 and list(result)==sorted(result), 'Unexpected source lock')
    return result

def write(output, rows, expected=None):
    """Compute and verify complete bytes before publishing a new local file."""
    with tempfile.TemporaryDirectory(prefix='.c1-pack-',dir=output.parent) as tmp:
        candidate=Path(tmp)/output.name
        with zipfile.ZipFile(candidate,'x',zipfile.ZIP_STORED) as z:
            for name,data in rows:
                i=zipfile.ZipInfo(name,(2026,1,1,0,0,0))
                i.create_system=3
                i.external_attr=0o100600<<16
                z.writestr(i,data)
        with zipfile.ZipFile(candidate) as z:
            need(z.testzip() is None and z.namelist()==[n for n,_ in rows], 'ZIP integrity or inventory differs')
        sha=digest(candidate.read_bytes())
        need(expected is None or expected==sha, 'Packed bytes differ from approved digest')
        os.link(candidate,output)
    print(sha,output.name)

def source(args):
    locked=args.lock.read_bytes()
    pins=lock(locked)
    need({p.name for p in args.files.iterdir()}==set(pins), 'Source directory contains missing/extra members')
    rows=[]
    for name,h in pins.items():
        path=args.files/name
        need(path.is_file() and not path.is_symlink(), 'Not regular reviewed source')
        data=path.read_bytes()
        need(digest(data)==h,'Reviewed source member differs: '+name)
        rows.append((name,data))
    # Match the exact original archive, including the exact inventory bytes/order.
    rows.append(('FILES.sha256',locked))
    write(args.out,rows,SOURCE_SHA)

def full(args):
    decision_bytes=args.decision.read_bytes(); decision=json.loads(decision_bytes)
    notice=args.notices.read_bytes()
    audited=args.license_inventory.read_bytes()
    coverage=json.loads(audited)
    need(coverage["b2_sha256"]==B2_SHA and coverage["distinct_name_version"]==261,"Reviewed B2 inventory differs")
    need(set(decision)=={'approved','review_ref','scope','source_sha256','runtime_input_sha256','notice_sha256','inventory_sha256'} and
         decision['approved'] is True and decision['scope']=='c1-test-runtime-redistribution' and
         decision['source_sha256']==SOURCE_SHA and decision['runtime_input_sha256']==B2_SHA and
         decision['notice_sha256']==digest(notice) and decision['inventory_sha256']==digest(audited) and len(notice)>=120 and
         isinstance(decision['review_ref'],str) and decision['review_ref'].startswith('https://github.com/MontrealAI/CRYPTOGENESIS/'),
         'No exact reviewed runtime redistribution decision and complete notices: HOLD')
    source_bytes=args.source.read_bytes()
    need(digest(source_bytes)==SOURCE_SHA,'Source subject differs')
    runtime=args.b2.read_bytes()
    need(digest(runtime)==B2_SHA,'B2 runtime input differs')
    with tarfile.open(args.b2,'r:gz') as t:
        actual={m.name for m in t if m.isfile()}
    need(REQUIRED_LICENSES<=actual,'B2 original license payload missing')
    need(re.fullmatch(r'[0-9a-f]{40}',args.commit),'Bad reviewed commit')
    need(args.ref=='refs/heads/test/four-node-operational-publisher','Wrong reviewed TEST branch')
    installer=args.installer.read_bytes()
    # Only canonical checked inputs; no timestamps, machine data, keys or runner identity.
    members=[(SOURCE_NAME,source_bytes),('B2.tar.gz',runtime),
             ('REDISTRIBUTION-DECISION.json',decision_bytes),('REDISTRIBUTION-NOTICES.txt',notice),
             ('B2-LICENSE-INVENTORY.json',audited),('prepare_four_node_runtime.py',installer)]
    manifest={'scope':'signer-free four-NODE TEST runtime; stage only','source_ref':args.ref,
              'source_commit':args.commit,'source_archive_sha256':SOURCE_SHA,
              'base_runtime_sha256':B2_SHA,
              'members':{n:digest(b) for n,b in members}}
    members.append(('MANIFEST.json',(json.dumps(manifest,sort_keys=True,separators=(',',':'))+'\n').encode()))
    write(args.out,members)

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    sub=cli.add_subparsers(dest='mode',required=True)
    s=sub.add_parser('source')
    for n in ('files','lock','out'):
        s.add_argument('--'+n,type=Path,required=True)
    f=sub.add_parser('full')
    for n in ('source','b2','decision','notices','license-inventory','installer','out'):
        f.add_argument('--'+n,type=Path,required=True)
    f.add_argument('--commit',required=True);f.add_argument('--ref',required=True)
    a=cli.parse_args()
    try:
        (source if a.mode=='source' else full)(a)
    except (ValueError, FileNotFoundError) as e:
        sys.exit('HOLD: '+str(e))
