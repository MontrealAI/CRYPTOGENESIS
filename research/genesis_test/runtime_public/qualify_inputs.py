"""Verify public input content; never run downloaded code."""
import hashlib,json,pathlib,subprocess,sys,tarfile
root=pathlib.Path(__file__).resolve().parent
lock=json.loads((root/'input-lock.json').read_text())
work=pathlib.Path(sys.argv[1]); work.mkdir()
def check(ok,message):
    if not ok: raise SystemExit(message)
def sha(b): return hashlib.sha256(b).hexdigest()
def fetch(r,path):
    check(r['url'].startswith(('https://github.com/astral-sh/python-build-standalone/releases/download/20261208/','https://security.debian.org/debian-security/pool/','https://deb.debian.org/debian/pool/')),'input URL')
    subprocess.run(['curl','--proto','=https','--proto-redir','=https','--tlsv1.2','-fLsS','--retry','2','--max-time','90',r['url'],'-o',str(path)],check=True)
    with path.open('rb') as v: check(hashlib.file_digest(v,'sha256').hexdigest()==r['sha256'],'archive hash')
matched=None
# Both #284 hosted copies matched the generic stripped December 8 asset.
# Keep the historical search intact for independent review, but try the match first.
for r in sorted(lock['python_candidates'],key=lambda p:p['id']!=852848282):
    a=work/'py.tgz'; fetch(r,a)
    with tarfile.open(a,'r:gz') as t:
        m=t.getmember('python/bin/python3.12')
        check(m.isfile(),'interpreter archive object')
        exe=sha(t.extractfile(m).read())
        if exe!=lock['python_executable_sha256']: continue
        notices={m.name:sha(t.extractfile(m).read()) for m in t.getmembers() if m.isfile() and 'license' in pathlib.PurePosixPath(m.name).name.lower()}
        check(notices,'missing redistribution notices')
        matched={'asset_id':r['id'],'archive_sha256':r['sha256'],'executable_sha256':exe,'notice_hashes':notices}
        break
check(matched,'no exact interpreter asset matched')
native={}
for r in lock['packages']:
    a=work/(r['name']+'.deb'); fetch(r,a)
    check(subprocess.check_output(['dpkg-deb','-f',str(a),'Architecture'],text=True).strip()=='amd64','dependency ABI')
    d=work/r['name'];subprocess.run(['dpkg-deb','-x',str(a),str(d)],check=True)
    for name,pin in r['members'].items():
        f=d/'usr/lib/x86_64-linux-gnu'/name
        check(f.is_file() and sha(f.read_bytes())==pin,'library byte pin: '+name)
    f=d/'usr/share/doc'/r['name']/'copyright'
    check(f.is_file() and f.resolve().is_relative_to(d.resolve()),'dependency copyright file')
    native[r['name']]={'archive_sha256':r['sha256'],'members':r['members'],'copyright_sha256':sha(f.read_bytes()),'depends':subprocess.check_output(['dpkg-deb','-f',str(a),'Depends'],text=True).strip()}
(work/'qualification.json').write_text(json.dumps({'scope':'public input identity only','python':matched,'debian':native,'activation_authorized':False},sort_keys=True,separators=(',',':'))+'\n')
