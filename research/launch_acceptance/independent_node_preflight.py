#!/usr/bin/env python3
"""Independent pre-execution integrity verifier for unsigned NODE native TEST.
Run from an independently trusted copy, never from the archive/install tree.
The archive SHA-256 or separately retained manifest SHA-256 is mandatory.
No authority, dependency security, trustworthy-publisher or safe-execution verdict inferred.
"""
import argparse, hashlib, io, json, os, pathlib, re, shlex, stat, sys, zipfile
M='NATIVE-TEST.json'
def need(ok,reason):
 if not ok:raise ValueError(reason)
def digest(x):return hashlib.sha256(x).hexdigest()
def pin(x):need(type(x) is str and re.fullmatch('[0-9a-f]{64}',x),'INVALID_PIN');return x
def parse(raw):
 def pairs(values):
  r={}
  for k,v in values:
   need(k not in r,'DUPLICATE_MANIFEST_KEY');r[k]=v
  return r
 return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _: (_ for _ in ()).throw(ValueError('INVALID_JSON')))
def name(x):
 need(type(x) is str and x.isascii() and x and not x.startswith('/') and '\\' not in x,'UNSAFE_NAME')
 p=pathlib.PurePosixPath(x)
 need(p.as_posix()==x and all(i not in ('.','..') and re.fullmatch('[A-Za-z0-9_][A-Za-z0-9_.-]*',i) for i in p.parts),'UNSAFE_NAME')
 return p
def manifest(raw,expected_source):
 x=parse(raw);need(type(x) is dict and set(x)=={'schema','source','upstream','signed','financial_authority','dependencies','files'},'MANIFEST_FIELDS')
 need(x['schema']=='omega.native.installation.v1' and x['source']==expected_source and x['upstream']=='https://github.com/MontrealAI/CRYPTOGENESIS' and x['signed'] is False and x['financial_authority'] is False,'SCOPE')
 need(type(x['dependencies']) is list and all(type(y) is str for y in x['dependencies']),'DEPENDENCIES')
 f=x['files'];need(type(f) is dict and {'install.py','launch.py','modules.json','README.md','app/service.py','app/follower.py','app/demo.py'}<=set(f) and not {M,'omega-follow'}&set(f),'INVENTORY')
 for k,v in f.items():name(k);pin(v)
 need(len({k.lower() for k in f})==len(f),'CASE_COLLISION')
 return x
def inspect_archive(raw,archive_pin,source):
 need(digest(raw)==pin(archive_pin),'ARCHIVE_PIN')
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  ns=z.namelist();need(len(ns)==len(set(ns))==len(set(a.lower() for a in ns)) and M in ns,'ZIP_INVENTORY')
  for item in z.infolist():
   name(item.filename)
   need(stat.S_IFMT(item.external_attr>>16)==stat.S_IFREG and not item.is_dir() and not item.flag_bits&1,'ZIP_ENTRY_TYPE')
  m=z.read(M);r=manifest(m,source)
  need(set(ns)==set(r['files'])|{M},'MANIFEST_ZIP_MISMATCH')
  for k,v in r['files'].items():need(digest(z.read(k))==v,'MEMBER_HASH')
 return {'status':'PASS_BYTES_ONLY','source':source,'archive_sha256':archive_pin,'manifest_sha256':digest(m),'files':len(ns),'runtime_trust':'HOLD','financial_authority':False}
def readfd(fd):
 with os.fdopen(fd,'rb') as f:
  a=os.fstat(f.fileno());need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_uid==os.geteuid() and not a.st_mode&0o022,'INSTALLED_FILE_METADATA')
  raw=f.read();b=os.fstat(f.fileno())
  need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns),'FILE_CHANGED_DURING_READ')
  return raw
def open_relative(rootfd,path):
 # Every path component is a separately opened, anchored, non-symlink descriptor.
 p=name(path);parent=os.dup(rootfd)
 try:
  for part in p.parts[:-1]:
   child=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=parent)
   os.close(parent);parent=child
  return os.open(p.parts[-1],os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=parent)
 finally:os.close(parent)
def read_pinned_manifest(fd,expected):
 # Hash the externally pinned manifest before loading a JSON document into memory.
 with os.fdopen(fd,'rb') as f:
  a=os.fstat(f.fileno());need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_uid==os.geteuid() and not a.st_mode&0o022,'INSTALLED_FILE_METADATA')
  need(hashlib.file_digest(f,'sha256').hexdigest()==pin(expected),'MANIFEST_PIN')
  f.seek(0);raw=f.read();b=os.fstat(f.fileno())
  need(digest(raw)==expected and (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)==(b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns),'MANIFEST_CHANGED_DURING_READ')
  return raw
def allowed_directories(files):
 return {p.as_posix() for k in files for p in pathlib.PurePosixPath(k).parents if p.as_posix()!='.'}
def scan_inventory(fd,files,dirs,prefix=''):
 # Scan metadata only. In particular, an untracked name is refused before open/stat of its content.
 seen=set()
 for k in os.listdir(fd):
  q=prefix+k;name(q)
  need(q in files or q in dirs,'INSTALLED_INVENTORY')
  st=os.stat(k,dir_fd=fd,follow_symlinks=False)
  need(st.st_uid==os.geteuid() and not st.st_mode&0o022,'INSTALLED_METADATA')
  if q in dirs:
   need(stat.S_ISDIR(st.st_mode),'INSTALLED_ENTRY_TYPE')
   ch=os.open(k,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
   try:seen.update(scan_inventory(ch,files,dirs,q+'/'))
   finally:os.close(ch)
  else:
   need(stat.S_ISREG(st.st_mode) and st.st_nlink==1,'INSTALLED_ENTRY_TYPE')
   seen.add(q)
 return seen
def read_allowlisted(fd,manifest_pin,source):
 # The only file read before external-pin authentication is the named manifest itself.
 raw=read_pinned_manifest(open_relative(fd,M),manifest_pin)
 r=manifest(raw,source);files=set(r['files'])|{M,'omega-follow'};dirs=allowed_directories(files)
 need(not files&dirs,'INSTALLED_INVENTORY')
 need(scan_inventory(fd,files,dirs)==files,'INSTALLED_INVENTORY')
 # Read only known expected names. Never open bytes belonging to any unexpected file.
 result={M:raw}
 for k in sorted(files-{M}):result[k]=readfd(open_relative(fd,k))
 # Detect inventory changes across the read; no claim of protection from concurrent root writers.
 need(scan_inventory(fd,files,dirs)==files,'INSTALLED_INVENTORY')
 need(read_pinned_manifest(open_relative(fd,M),manifest_pin)==raw,'MANIFEST_CHANGED_DURING_READ')
 return result
def inspect_installed_files(f,manifest_pin,source,launcher):
 need(M in f and digest(f[M])==pin(manifest_pin),'MANIFEST_PIN')
 r=manifest(f[M],source)
 need(set(f)==set(r['files'])|{M,'omega-follow'},'INSTALLED_INVENTORY')
 for k,v in r['files'].items():need(digest(f[k])==v,'INSTALLED_HASH')
 need(f['omega-follow']==launcher,'LAUNCHER_MISMATCH')
 return {'status':'PASS_BYTES_ONLY','manifest_sha256':manifest_pin,'source':source,'runtime_trust':'HOLD','financial_authority':False,'files':len(f),'installation_execution_not_attempted':True}
def directory(root,manifest_pin,source,trusted_python):
 # Root itself must be owner-only. OS and trusted caller must exclude concurrent writers.
 root=pathlib.Path(root).absolute();need(root.resolve()==root,'INSTALLED_ROOT_SYMLINK')
 fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
 try:
  a=os.fstat(fd);need(a.st_uid==os.geteuid() and not a.st_mode&0o077,'INSTALLED_ROOT_PERMISSIONS')
  f=read_allowlisted(fd,manifest_pin,source)
 finally:os.close(fd)
 p=pathlib.Path(trusted_python)
 need(p.is_absolute(),'TRUSTED_PYTHON_ABSOLUTE')
 launcher=('#!/bin/sh\nexec '+shlex.join([str(p),'-IB',str(root/'launch.py')])+' "$@"\n').encode('utf-8')
 return inspect_installed_files(f,manifest_pin,source,launcher)
def selftest():
 p='5be394da7b08ed262bf2d381026842e3790b1ccb';fs={k:b'fixture\n' for k in ['install.py','launch.py','modules.json','README.md','app/service.py','app/follower.py','app/demo.py']}
 x={'schema':'omega.native.installation.v1','source':p,'upstream':'https://github.com/MontrealAI/CRYPTOGENESIS','signed':False,'financial_authority':False,'dependencies':['Python fixture'],'files':{k:digest(v) for k,v in fs.items()}}
 def encode(x):return (json.dumps(x,sort_keys=True,indent=2)+'\n').encode()
 fs[M]=encode(x);m=digest(fs[M])
 def archive(f,extra=None,symlink=False):
  b=io.BytesIO()
  with zipfile.ZipFile(b,'w') as z:
   for k,v in sorted(f.items()):
    e=zipfile.ZipInfo(k);e.create_system=3;e.external_attr=(0o120777 if symlink and k=='app/service.py' else 0o100644)<<16;z.writestr(e,v)
   if extra:z.writestr(extra,b'harmful metadata only')
  return b.getvalue()
 a=archive(fs);a_pin=digest(a)
 need(inspect_archive(a,a_pin,p)['files']==8,'FIXTURE_ACCEPT')
 installed={**fs,'omega-follow':b'fixture trusted launcher'}
 need(inspect_installed_files(installed,m,p,b'fixture trusted launcher')['files']==9,'FIXTURE_INSTALL_ACCEPT')
 def refuse(f,why):
  try:f()
  except ValueError as e:need(str(e)==why,'WRONG_REFUSAL');print(why)
  else:raise ValueError('EXPECTED_REFUSAL')
 changed={**fs,'app/service.py':b'tampered fixture'};c=archive(changed)
 refuse(lambda:inspect_archive(c,a_pin,p),'ARCHIVE_PIN')
 refuse(lambda:inspect_archive(c,digest(c),p),'MEMBER_HASH')
 forged=dict(x);forged['files']={**x['files'],'app/service.py':digest(changed['app/service.py'])};changed[M]=encode(forged)
 refuse(lambda:inspect_installed_files({**changed,'omega-follow':installed['omega-follow']},m,p,installed['omega-follow']),'MANIFEST_PIN')
 a2=archive(fs,'../outside')
 refuse(lambda:inspect_archive(a2,digest(a2),p),'UNSAFE_NAME')
 a2=archive(fs,symlink=True)
 refuse(lambda:inspect_archive(a2,digest(a2),p),'ZIP_ENTRY_TYPE')
 refuse(lambda:inspect_installed_files({**installed,'omega-follow':b'altered'},m,p,installed['omega-follow']),'LAUNCHER_MISMATCH')
 refuse(lambda:inspect_installed_files({**installed,'app/untracked.py':b'x'},m,p,installed['omega-follow']),'INSTALLED_INVENTORY')
 refuse(lambda:inspect_archive(a,a_pin,'0'*40),'SCOPE')
 # Direct metadata/allowlist negative controls through read_allowlisted(), without creating test files.
 from unittest.mock import patch
 reads=[]
 def op(fd,k):reads.append(k);return k
 def readmanifest(fd,pin_value):
  need(fd==M and pin_value==m,'TEST_FIXTURE')
  return fs[M]
 def read_expected(fd):
  return installed[fd]
 with patch.object(sys.modules[__name__],'open_relative',side_effect=op), patch.object(sys.modules[__name__],'read_pinned_manifest',side_effect=readmanifest), patch.object(sys.modules[__name__],'scan_inventory',side_effect=ValueError('INSTALLED_INVENTORY')), patch.object(sys.modules[__name__],'readfd',side_effect=AssertionError('unexpected content read')):
  refuse(lambda:read_allowlisted(1,m,p),'INSTALLED_INVENTORY')
  need(reads==[M],'UNTRACKED_CONTENT_OPENED')
 reads.clear()
 with patch.object(sys.modules[__name__],'open_relative',side_effect=op), patch.object(sys.modules[__name__],'read_pinned_manifest',side_effect=ValueError('MANIFEST_PIN')), patch.object(sys.modules[__name__],'scan_inventory',side_effect=AssertionError('manifest unauthenticated')), patch.object(sys.modules[__name__],'readfd',side_effect=AssertionError('unexpected content read')):
  refuse(lambda:read_allowlisted(1,'0'*64,p),'MANIFEST_PIN')
  need(reads==[M],'UNAUTHENTICATED_CONTENT_OPENED')
 reads.clear()
 # Successful anchored scan allows exact authenticated inventory, then rereads pinned manifest.
 with patch.object(sys.modules[__name__],'open_relative',side_effect=op), patch.object(sys.modules[__name__],'read_pinned_manifest',side_effect=readmanifest), patch.object(sys.modules[__name__],'scan_inventory',return_value=set(installed)), patch.object(sys.modules[__name__],'readfd',side_effect=read_expected):
  need(read_allowlisted(1,m,p)==installed and reads[0]==reads[-1]==M and set(reads)==set(installed),'ALLOWLIST_READBACK')
 # Actual metadata scanner rejects untracked path before stat/open.
 with patch.object(os,'listdir',return_value=['untracked-secret']),patch.object(os,'stat',side_effect=AssertionError('untracked stat')),patch.object(os,'open',side_effect=AssertionError('untracked open')):
  refuse(lambda:scan_inventory(1,set(installed),allowed_directories(installed)),'INSTALLED_INVENTORY')
 print('14/14 local fixture/metadata ordering checks PASS; no native activation or dependency qualification')
def main():
 parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('--selftest',action='store_true');parser.add_argument('--source');parser.add_argument('--archive',type=pathlib.Path);parser.add_argument('--archive-sha256');parser.add_argument('--installed',type=pathlib.Path);parser.add_argument('--manifest-sha256');parser.add_argument('--trusted-python')
 args=parser.parse_args()
 if args.selftest:selftest();return
 try:
  need(type(args.source) is str and re.fullmatch('[0-9a-f]{40}',args.source),'SOURCE')
  need(bool(args.archive)^bool(args.installed),'ONE_INPUT')
  if args.archive:r=inspect_archive(args.archive.read_bytes(),args.archive_sha256,args.source)
  else:r=directory(args.installed,args.manifest_sha256,args.source,args.trusted_python)
  print(json.dumps(r,sort_keys=True))
 except (ValueError,KeyError,TypeError,OSError,zipfile.BadZipFile):
  print(json.dumps({'status':'HOLD_INTEGRITY_REFUSAL','financial_authority':False}));sys.exit(2)
if __name__=='__main__':main()
