"""Build or cold-read a portable bilingual Civilization Genesis evidence edition."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import tempfile
import zipfile
from contextlib import contextmanager

from .civilization_console_catalog import (COMPARISONS, COSTS, DELIVERABLES, GATES, SCHEMA, STANDARD, VERDICTS, bi)
from .civilization_console_model import Invalid, check, digest, encode, member, parse, pathparts, require, sha
from .civilization_console_pages import render

BLOCK = 1024 * 1024
MODULES = ('civilization_console.py','civilization_console_catalog.py','civilization_console_model.py','civilization_console_pages.py')
ENTRY = b'''"""Cold reader for a SHA-256-pinned public edition. Python 3.10+, stdlib only."""\nimport sys\nfrom pathlib import Path\nsys.path.insert(0, str(Path(__file__).resolve().parent / 'reader'))\nfrom qualification.civilization_console import main\nraise SystemExit(main(['verify', *sys.argv[1:]]))\n'''
LIMIT = 2 * 1024 ** 3


@contextmanager
def evidence_file(root, rel):
    """Open each component beneath the authorized root without following symlinks."""
    parts = pathparts(rel)
    require(not root.is_symlink() and root.is_dir(), 'public input root must be a real directory')
    # Windows lacks openat; reject redirections throughout the path before opening.
    if os.open not in os.supports_dir_fd or not hasattr(os,'O_NOFOLLOW'):
        current = root
        for part in parts:
            current = current / part
            attributes = current.lstat()
            require(not stat.S_ISLNK(attributes.st_mode) and not (getattr(attributes,'st_file_attributes',0) & getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0)), 'input path contains a redirection')
        with current.open('rb') as stream:
            require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode), 'input is not regular')
            yield stream
        return
    flags = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY
    fd = os.open(root,flags)
    try:
        for part in parts[:-1]:
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd); fd=child
        data=os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | getattr(os,'O_NONBLOCK',0), dir_fd=fd)
        with os.fdopen(data, 'rb') as stream:
            require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode), 'input is not regular')
            yield stream
    finally:
        os.close(fd)


def bounded(stream, limit):
    raw=stream.read(limit+1); require(len(raw)<=limit,'inspection size budget exceeded'); return raw


def clone(stream, sink=None, limit=LIMIT):
    total=0; digestor=hashlib.sha256()
    while data:=stream.read(BLOCK):
        total+=len(data);require(total<=limit,'file exceeds its declared size or read budget');digestor.update(data)
        if sink is not None: sink.write(data)
    return digestor.hexdigest(),total


def trusted_sources():
    folder=Path(__file__).parent
    return {'verify.py':ENTRY,'reader/qualification/__init__.py':b'\n',**{'reader/qualification/'+name:(folder/name).read_bytes() for name in MODULES}}


def manifest_bytes(inventory):
    return ''.join(value+'  '+name+'\n' for name,value in sorted(inventory.items())).encode('ascii')


def file_info(name, method=zipfile.ZIP_DEFLATED):
    info=zipfile.ZipInfo(name, (1980,1,1,0,0,0)); info.create_system=3;info.external_attr=(stat.S_IFREG|0o644)<<16;info.compress_type=method
    return info


def verify(archive, expected):
    digest(expected)
    with archive.open('rb') as original:
        actual,size=clone(original,limit=LIMIT)
        require(actual==expected,'independent outer SHA-256 mismatch')
        original.seek(0)
        with zipfile.ZipFile(original) as z:
            entries=z.infolist();names={e.filename for e in entries}
            require(len(entries)==len(names) and len(names)<=35000 and sum(e.file_size for e in entries)<=LIMIT,'ambiguous or oversized archive')
            for e in entries:
                pathparts(e.filename)
                require(stat.S_ISREG(e.external_attr>>16) and e.compress_type in (zipfile.ZIP_DEFLATED,zipfile.ZIP_STORED) and not (e.flag_bits&1), 'unsupported ZIP member')
            def get(name, maximum):
                require(name in names and z.getinfo(name).file_size<=maximum,'required bounded member missing')
                with z.open(name) as f:return bounded(f, maximum)
            record=parse(get('campaign.json',32*BLOCK))
            def read(key): return get(member(record['files'][key]),32*BLOCK)
            standard=check(record,read)
            fixed={'campaign.json':encode(record), **render(record,standard), **trusted_sources()}
            expected_files={n:sha(data) for n,data in fixed.items()}
            for f in record['files'].values():
                n=member(f);require(n in names and z.getinfo(n).file_size==f['bytes'],'original member length differs');expected_files[n]=f['sha256']
            require(set(expected_files)|{'SHA256SUMS'}==names,'unregistered member or missing file')
            require(get('SHA256SUMS',8*BLOCK)==manifest_bytes(expected_files),'checksum register does not close')
            for n,wanted in expected_files.items():
                with z.open(n) as opened: value,_=clone(opened,limit=z.getinfo(n).file_size)
                require(value==wanted,'member SHA-256 differs for '+n)
    return {'schema':'civilization.console.cold.v1','campaign':record['campaign'],'source':record['source'], 'sha256':actual,'bytes':size,
            'members':len(names),'public_files':len(record['files']),'observations':len(record['observations']),
            'gate_ids':list(GATES),'passed_gates':[k for k in GATES if record['gates'][k]['status']=='pass'],
            'deliverables':len(DELIVERABLES),'additional_verdicts':len(VERDICTS),'edition2_originals':len(standard),
            'edition2_domains':len({r['domain'] for r in standard}), 'scope':'original byte identity, typed field equality and reproduced bilingual presentation'}


def materialize(archive, expected, destination):
    """Restore only digest-verified public inputs at their registered relative paths."""
    result=verify(archive, expected)
    require(not destination.exists() and not destination.is_symlink(), 'public recovery needs a fresh directory')
    destination.parent.mkdir(parents=True,exist_ok=True)
    destination.mkdir(mode=0o700,exist_ok=False)
    try:
        with archive.open('rb') as src:
            require(clone(src)[0]==expected,'archive changed before public recovery')
            src.seek(0)
            with zipfile.ZipFile(src) as z:
                record=parse(z.read('campaign.json'))
                restored={}
                for f in record['files'].values():
                    rel=f['path']
                    if rel in restored:
                        require(restored[rel]==f['sha256'],'two originals claim the same destination')
                        continue
                    target=destination.joinpath(*pathparts(rel)); target.parent.mkdir(parents=True,exist_ok=True)
                    with z.open(member(f)) as source, target.open('xb') as writer:
                        require(clone(source,writer,limit=f['bytes'])==(f['sha256'],f['bytes']),'restored public bytes differ')
                    restored[rel]=f['sha256']
        return {**result,'restored_public_files':len(restored)}
    except BaseException:
        shutil.rmtree(destination)
        raise


def build(record_path, inputs, output):
    with record_path.open('rb') as f:record=parse(bounded(f,32*BLOCK))
    def read(key):
        with evidence_file(inputs,record['files'][key]['path']) as f:return bounded(f,32*BLOCK)
    standard=check(record,read)
    fixed={'campaign.json':encode(record), **render(record,standard), **trusted_sources()}
    sums={n:sha(value) for n,value in fixed.items()}
    paths={}
    for key,f in record['files'].items():
        require(f['bytes']<=LIMIT,'single artifact exceeds edition budget')
        name=member(f)
        # Each alias is checked at its declared path, even if another file has the same hash.
        paths.setdefault(name,[]).append(f)
        sums[name]=f['sha256']
    require(sum(items[0]['bytes'] for items in paths.values())+sum(len(data) for data in fixed.values())<=LIMIT,'expanded edition exceeds read budget')
    fixed['SHA256SUMS']=manifest_bytes(sums)
    output.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=output.parent,prefix='.civilization-console-');os.close(fd);temporary=Path(tmp)
    try:
        with zipfile.ZipFile(temporary,'w',allowZip64=True) as z:
            for n in sorted(set(fixed)|set(paths)):
                if n in fixed:
                    z.writestr(file_info(n),fixed[n]);continue
                for i,f in enumerate(paths[n]):
                    with evidence_file(inputs,f['path']) as source:
                        if i==0:
                            method=zipfile.ZIP_STORED if n.endswith(('.zip','.xz','.gz','.whl','.zst','.png','.pdf')) else zipfile.ZIP_DEFLATED
                            with z.open(file_info(n,method),'w',force_zip64=True) as out: result=clone(source,out,limit=f['bytes'])
                        else: result=clone(source,limit=f['bytes'])
                    require(result==(f['sha256'],f['bytes']),'original evidence differs for '+f['path'])
        with temporary.open('rb') as stream:outer,_=clone(stream)
        receipt=verify(temporary,outer)
        # Existing editions remain immutable. A byte-identical repeat succeeds idempotently.
        try:os.link(temporary,output)
        except FileExistsError:
            with output.open('rb') as old:require(clone(old)[0]==outer,'output already holds a different edition')
        return receipt
    finally:temporary.unlink(missing_ok=True)


def baseline(inputs, campaign, revision, scope, stamp):
    """An explicitly open register. Identified historical evidence does not award new gates."""
    def pending(en,fr):return {'status':'open','reason':bi(en,fr),'observations':[]}
    files={}
    for key,n,title in [('edition2-register','acceptance_register(1).csv',bi('Edition 2 original acceptance register','Registre d’acceptation original de l’édition 2')),
                        ('edition2-spec','SOVEREIGN_OMEGA_Technical_Specification_v2.md',bi('Edition 2 original specification','Spécification originale de l’édition 2'))]:
        rel='standard/'+n
        with evidence_file(inputs,rel) as f:result=clone(f)
        require(result==STANDARD[key],'original Edition 2 input differs')
        files[key]={'path':rel,'sha256':result[0],'bytes':result[1],'kind':'reference','origin':'reference','title':title}
    def open_rows(catalog):return {k:pending('A scoped, independently reviewable result is pending.','Un résultat documenté et vérifiable dans ce périmètre est attendu.') for k in catalog}
    return {'schema':SCHEMA,'campaign':campaign,'source':{'revision':revision,'scope':scope},'as_of':stamp,
        'title':bi('Proof of productive compounding','Preuve du réinvestissement productif'),
        'summary':bi('This register follows an opportunity from the funded contribution through the productive asset and its successor. Each finding links to the original record.','Ce registre suit une occasion depuis la contribution financée jusqu’à l’actif productif et à son successeur. Chaque constat renvoie à sa preuve originale.'),
        'files':files,'observations':{},'gates':open_rows(GATES),'deliverables':open_rows(DELIVERABLES),'verdicts':open_rows(VERDICTS),
        'comparisons':open_rows(COMPARISONS),'lineage':[],'replay':[],
        'costs':{k:{'status':'unavailable','note':bi('No measured or modeled amount is registered for this category.','Aucun montant mesuré ou modélisé n’est enregistré pour ce poste.'),'observations':[],'values':[]} for k in COSTS}}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='command',required=True)
    prep=s.add_parser('prepare');prep.add_argument('--inputs',required=True,type=Path);prep.add_argument('--campaign',required=True);prep.add_argument('--source',required=True);prep.add_argument('--scope',required=True,choices=['proposal','canonical','issued','working']);prep.add_argument('--as-of',required=True);prep.add_argument('--record',required=True,type=Path)
    make=s.add_parser('build');make.add_argument('--record',required=True,type=Path);make.add_argument('--inputs',required=True,type=Path);make.add_argument('--output',required=True,type=Path)
    cold=s.add_parser('verify');cold.add_argument('archive',type=Path);cold.add_argument('--sha256',required=True);cold.add_argument('--materialize',type=Path,metavar='FRESH_PUBLIC_DIRECTORY')
    args=p.parse_args(argv)
    try:
        if args.command=='prepare':
            payload=baseline(args.inputs,args.campaign,args.source,args.scope,args.as_of)
            with args.record.open('xb') as out:out.write(encode(payload))
            result={'record':str(args.record),'gates':len(GATES),'deliverables':len(DELIVERABLES)}
        elif args.command=='build':result=build(args.record,args.inputs,args.output)
        else:result=materialize(args.archive,args.sha256,args.materialize) if args.materialize else verify(args.archive,args.sha256)
    except (OSError,ValueError,KeyError,TypeError,IndexError,zipfile.BadZipFile) as exc:
        print(f'civilization console: {exc}',file=sys.stderr);return 2
    print(json.dumps(result,ensure_ascii=False,sort_keys=True));return 0

if __name__=='__main__':raise SystemExit(main())
