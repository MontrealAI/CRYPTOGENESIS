"""SOVEREIGN Ω NODE ∞ · Offline archive reader · UNSIGNED TEST"""
import argparse
from contextlib import ExitStack
import ctypes
import fcntl
import hashlib
from importlib.metadata import version, PackageNotFoundError
import json
import lzma
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from zipfile import ZipFile

REL='research/genesis_test/join/native/multiuser/live/continuous/mesh'
BANNER=b'''<article aria-live="polite"><small id="label"></small>
<h2><strong id="replay"></strong></h2><p id="line"></p><b id="grant"></b>
<p><code style="overflow-wrap:anywhere;color:#8be5d7" id="cid"></code></p>
<p id="notice"></p></article>'''

def need(ok,why):
    if not ok:
        raise ValueError(why)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def runtime():
    need(sys.flags.isolated and sys.dont_write_bytecode and __debug__, 'Use python -I -B')
    need(os.getuid()!=0, 'Run without sudo / Sans sudo')
    info=platform.freedesktop_os_release()
    need((info['ID'],info['VERSION_ID']) in [('ubuntu','24.04'),('debian','13')]
         and platform.machine()=='x86_64','Ubuntu 24.04 or Debian 13, x86-64')
    need(sys.version_info[:3]==(3,12,16),'Python 3.12.16')
    node=subprocess.check_output(['node','-v'],text=True).strip()
    need(node in ('v24.22.3','v24.24.0'),'Node.js 24.22.3 or 24.24.0')
    ssl=subprocess.check_output(['openssl','version'],text=True).split()
    need(ssl[:2]==['OpenSSL','3.5.10'],'Select your dedicated OpenSSL 3.5.10 on PATH')
    ctypes.CDLL('libsodium.so.23')
    missing=[]
    for name,v in [('aiohttp','3.14.5'),('playwright','1.62.0'),('wasmtime','51.0.0')]:
        try:
            if version(name)==v:
                continue
        except PackageNotFoundError:
            pass
        missing.append(name+'=='+v)
    need(not missing,'Check the dedicated Python environment / Dépendances Python  '+' '.join(missing))
    return dict(system=info['PRETTY_NAME'],python=platform.python_version(),node=node,openssl=ssl[1])

def private(p):
    p.mkdir(mode=0o700,exist_ok=True)
    s=p.lstat()
    need(p.is_dir() and p.resolve()==p and s.st_uid==os.getuid() and not s.st_mode&0o077,
         'Private directory required / Dossier privé requis')

def unpack(app):
    with ZipFile(sys.argv[0]) as z:
        names=z.namelist()
        lines=z.read('CONTENTS.sha256').decode().splitlines()
        entries={k:h for h,k in (line.split('  ',1) for line in lines)}
        need(len(names)==len(entries)+1==len(lines)+1 and
             set(names)==set(entries)|{'CONTENTS.sha256'},'Inventory mismatch')
        for name,digest in entries.items():
            p=app/name
            need(not Path(name).is_absolute() and '..' not in Path(name).parts,'Invalid path')
            data=z.read(name)
            need(sha(data)==digest,'File mismatch '+name)
            p.parent.mkdir(parents=True,exist_ok=True)
            with p.open('xb') as f:
                f.write(data)

def prepare(app,source,archive):
    if archive:
        import prepare_fixture
        with archive.open('rb') as f:
            need(hashlib.file_digest(f,'sha256').hexdigest()==prepare_fixture.ZIP,
                 'Wrong 516-block archive / Mauvaise archive')
        prepare_fixture.extract(archive,source)
        (source/'target-516.json').rename(source/'target.json')
        spec=app/'mirror2.json'
        need(sha(spec.read_bytes())=='e7575d2ba559a6a4bde7f93561e41ea006ad1c6cfbd5bbf3a868080753669609','Statement')
        need(sha((app/'objects.json').read_bytes())=='e468ac6c13a0db13e75827c4b8188c04aa81f1a9c1821983cfc06b70d2e8a51d','Receipt')
        return [spec,app/'objects.json']
    import check_socket
    fixture=app/'h11.json.xz'
    source.mkdir()
    t,_,aliases,receipt=check_socket.prepare(fixture,source)
    pins=check_socket.raw(json.loads(lzma.decompress(fixture.read_bytes()))['pins'])
    need(sha(pins)=='c147004381cfa6ce1b568e38510c1fc822694e10ae070d0e42a648f08599a5d7' and
         sha(t)=='599620bd1f9acd6b04d2c3d1f4bd6e2c159a164b61fb1927f887964b323bd523','Sample pins')
    (source/'pins.json').write_bytes(pins)
    (source/'target.json').write_bytes(t)
    spec=source/'sample.json'
    spec.write_text(json.dumps(dict(pins_sha256=sha(pins),target_sha256=sha(t),receipt=receipt,link=aliases[0])))
    return [spec]

def dashboard(app,root,live,open_browser,scope):
    import panel
    class Offline(panel.Control):
        def view(self):
            v=super().view()
            v['archive']=dict(live)
            if live['phase']=='done':
                v['status'].update(verified=live['height'],disk=live['bytes'])
            return v
    class Page(panel.Panel):
        def respond(self,code,body=b'',kind='application/json'):
            if code==200 and self.path=='/':
                body=body.replace(b'<article id="setup">',BANNER+b'<article id="setup">')
                body=body.replace(b'<p data-word="intro"',b'<p id="introFix" data-word="intro"')
                body=body.replace(b'<span data-word="scope"',b'<span id="offlineScope" data-word="scope"')
            if code==200 and self.path=='/panel.js':
                body=body.replace(b' describe()\n}',b' describe()\n if(current) archived(current.archive,fr)\n}')
                body+=b'\n'+(app/'offline.js').read_bytes()
            super().respond(code,body,kind)
    ctl=Offline(root,'off')
    need(not ctl.prefs['enabled'],'Unexpected enabled preferences')
    server=panel.HTTPServer(('127.0.0.1',0),Page)
    scope.callback(server.server_close)
    server.control=ctl
    panel.ORIGIN='http://127.0.0.1:'+str(server.server_port)
    url=panel.ORIGIN+'/#'+ctl.key
    panel.atomic(root/'dashboard.url',(url+'\n').encode())
    scope.callback((root/'dashboard.url').unlink,missing_ok=True)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    scope.callback(server.shutdown)
    print('Private dashboard / Tableau de bord privé · Ctrl+C to stop\n'+url,flush=True)
    if open_browser:
        threading.Thread(target=webbrowser.open,args=(url,),daemon=True).start()

def replay(app,work,store,source,spec,live):
    base=app/'reader'
    mesh=base/REL
    paths=[app,mesh,mesh.parent,mesh.parents[1],mesh.parents[2],mesh.parents[3]/'web',base]
    env=dict(os.environ,BEACON_MESH=str(mesh),PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1',
             PYTHONPATH=os.pathsep.join(map(str,paths)),TMPDIR=str(work))
    # Bind storage.mjs's child "python" to the active dedicated environment.
    bindir=work/'bin'
    bindir.mkdir()
    (bindir/'python').symlink_to(sys.executable)
    if sys.prefix!=sys.base_prefix:
        # Preserve venv selection when Python resolves pyvenv.cfg.
        need((Path(sys.executable).parent/'python').samefile(sys.executable),'Activate the dedicated venv')
        bindir=Path(sys.executable).parent
    env.update(PATH=str(bindir)+os.pathsep+env['PATH'])
    cmd=['node',app/'offline.mjs',source,store,work,*spec]
    summary=None
    with subprocess.Popen(cmd,cwd=app,env=env,text=True,stdout=subprocess.PIPE) as proc:
        try:
            for line in proc.stdout:
                event=json.loads(line)
                if 'reads' in event:
                    live['reads']=event['reads']
                    if event['reads']%500==0:
                        print(event['reads'],'local reads / lectures locales',flush=True)
                else:
                    summary=event
            need(proc.wait()==0 and summary and summary['height']==live['goal'],'Native verification failed')
        finally:
            if proc.poll() is None:
                proc.terminate()
    if live['goal']==516:
        subprocess.run([sys.executable,'-P','-B',app/'verify_receipt.py',work/'receipt',source/'pins.json'],
                       env=env,cwd=app,check=True)
    return dict(**summary,phase='done',sharing=False,writes=False,current_balance=None)

def main():
    os.umask(0o077)
    for name in ('NODE_OPTIONS','NODE_PATH','PYTHONHOME','PYTHONPATH','MESH_TRACE','CRYPTOGENESIS_BUNDLED_LIBCRYPTO'):
        os.environ.pop(name,None)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path,help='Exact local 516-block proof ZIP. Default is the independent 11-block sample.')
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--check',action='store_true',help='Check runtime and stop')
    mode.add_argument('--audit',action='store_true',help='Replay without a dashboard')
    mode.add_argument('--open',action='store_true',help='Also open the private link in the default browser')
    args=parser.parse_args()
    print('SOVEREIGN Ω NODE ∞  ·  UNSIGNED TEST / TEST NON SIGNÉ  ·  OFFLINE',flush=True)
    info=runtime()
    print(json.dumps(info),flush=True)
    if args.check:
        return
    height=516 if args.archive else 11
    root=Path.home().resolve()/('SOVEREIGN-Offline-u1-h'+str(height))
    private(root)
    lock=os.open(root,os.O_DIRECTORY|os.O_NOFOLLOW)
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    store=root/'ipfs'
    private(store)
    need(shutil.disk_usage(root).free >= (1024 if args.archive else 300)*2**20,'Insufficient free space / Espace insuffisant')
    live=dict(phase='checking',goal=height,reads=0)
    with ExitStack() as scope:
        work=Path(scope.enter_context(tempfile.TemporaryDirectory(dir=root,prefix='.work-')))
        app=work/'app'
        app.mkdir()
        unpack(app)
        sys.path.insert(0,str(app))
        source=work/'proofs'
        spec=prepare(app,source,args.archive)
        if not args.audit:
            dashboard(app,root,live,args.open,scope)
        start=time.monotonic()
        print('Verifying / Vérification en cours ·',height,'blocks / blocs',flush=True)
        result=replay(app,work,store,source,spec,live)
        result.update(info,seconds=round(time.monotonic()-start,2))
        import panel
        panel.atomic(root/'last-success.json',(json.dumps(result,indent=2)+'\n').encode())
        live.update(result)
        print(json.dumps(result,ensure_ascii=False),flush=True)
        print('VERIFIED / VÉRIFIÉ ·',height,'· IPFS · Sharing off / Partage désactivé',flush=True)
        if not args.audit:
            while True:
                time.sleep(1)

if __name__=='__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('Stopped / Arrêté')
        sys.exit(130)
    except (OSError,ValueError,AssertionError,subprocess.CalledProcessError) as e:
        sys.exit('STOP · '+(str(e) or 'Verification failed / Échec de la vérification'))
