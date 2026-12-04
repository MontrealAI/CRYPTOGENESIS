"""Transfer a small native-rooted source projection and verify it without the 1.36 GB producer archive."""
import argparse
import json
from pathlib import Path
import shutil
import time
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from cryptogenesis import state_pages
from .catalogs import Sources, native_suffix
from .common import contract, digest, file_hash, require


def put(z, name, body):
    row=ZipInfo(name,(2026,12,3,0,0,0));row.compress_type=ZIP_DEFLATED;row.external_attr=0o100644<<16;z.writestr(row,body)


def pack(domain,full,folder):
    refs=contract()['public_inputs'];folder.mkdir(parents=True,exist_ok=True)
    require(file_hash(domain)==refs['domain_archive_sha256'] and file_hash(full)==refs['populated_archive_sha256'],'original full-source digests differ')
    shutil.copyfile(domain,folder/'domain-history.zip')
    with ZipFile(full) as z, ZipFile(folder/'populated-pages.zip','x') as out:
        head=z.read('head.json');mb=z.read('snapshot/manifest.json');m=json.loads(mb)
        require(digest(head)==refs['populated_head_sha256'] and m['head']==json.loads(head) and state_pages.root(m['index'])==m['head']['state_root'],'independent populated head mismatch')
        put(out,'head.json',head);put(out,'snapshot/manifest.json',mb)
        for ref in m['index']['pages']:
            name='snapshot/pages/'+ref.replace(':','-')+'.json';body=z.read(name)
            require(state_pages.object_digest(json.loads(body))==ref,'original populated page mismatch');put(out,name,body)


def open_projection(folder):
    started=time.perf_counter_ns();refs=contract()['public_inputs'];obj=Sources.__new__(Sources);obj.raw={};obj.paths={}
    domain=folder/'domain-history.zip';require(file_hash(domain)==refs['domain_archive_sha256'],'wrong complete signed five-block source')
    with ZipFile(domain) as z:
        for key,name in {'genesis':'genesis.json','checkpoint':'head.json',**{f'seal{i}':f'seals/{i:08}.json' for i in range(1,6)}}.items():
            obj.raw[key]=z.read(name);obj.paths[key]=['domain',name]
    require(digest(obj.raw['checkpoint'])==refs['domain_head_sha256'],'published native checkpoint changed');obj.native=native_suffix(obj.raw)
    with ZipFile(folder/'populated-pages.zip') as z:
        head=z.read('head.json');mb=z.read('snapshot/manifest.json');manifest=json.loads(mb);h=json.loads(head);m=manifest['index']
        require(digest(head)==refs['populated_head_sha256'] and manifest['head']==h and state_pages.root(m)==h['state_root'],'externally pinned populated root differs')
        names={'head.json','snapshot/manifest.json'};obj.pages=[]
        for n,ref in enumerate(m['pages']):
            name='snapshot/pages/'+ref.replace(':','-')+'.json';blob=z.read(name)
            require(state_pages.object_digest(json.loads(blob))==ref,'page differs from authenticated native commitment')
            key=f'state{n:02}';obj.pages.append(key);obj.raw[key]=blob;obj.paths[key]=['populated',name];names.add(name)
        require(len(z.namelist())==len(names) and set(z.namelist())==names,'unexpected projected archive member')
        obj.populated={'native_height':h['height'],'head_sha256':digest(head),'state_root':h['state_root'],'state_index_sha256':digest(mb),'native_hashes':len(obj.pages)}
    obj.setup_ns=time.perf_counter_ns()-started
    return obj


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--domain',required=True,type=Path);p.add_argument('--full',required=True,type=Path);p.add_argument('--folder',required=True,type=Path);a=p.parse_args();pack(a.domain,a.full,a.folder)
