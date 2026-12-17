"""SOVEREIGN Ω NODE ∞ · signed offline Ubuntu installation. No signing or sharing mode."""
import argparse
import base64
import ctypes
import hashlib
import importlib.metadata
import importlib.util
import io
import json
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import subprocess
import sys
import time
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ZIP = 'SOVEREIGN-NODE-TEST-mirror2-UNSIGNED.zip'
PROOFS = 'SOVEREIGN-TEST-browser-h516-proofs.zip'
CODE = '71c4b1cc86eee7e3cbdec895dabbbf70e5e934c33fce477656514baa8584b1b2'
ARCHIVE = 'a96c9ee1963c241003058d86978851bda27ef78089f660c1c45a4ff18ef589e0'
SCOPE = 'MontrealAI/CRYPTOGENESIS/TEST/mirror2/ubuntu-24.04/offline/1'
TOOLS = ('node_ubuntu.py', 'offline.mjs', 'release.py', 'mirror2.json', 'README.md')


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(path):
    require(path.is_file() and not path.is_symlink(), 'Missing or unsafe file · '+path.name)
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def module(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def preflight():
    require(sys.flags.isolated and sys.dont_write_bytecode and __debug__, 'Use python -I -B')
    require(os.geteuid()!=0, 'Use a dedicated unprivileged account')
    for key in ('NODE_OPTIONS','NODE_PATH','PYTHONPATH','PYTHONHOME','MESH_TRACE',
                'CRYPTOGENESIS_BUNDLED_LIBCRYPTO','OPENSSL_CONF','OPENSSL_MODULES'):
        os.environ.pop(key, None)
    os.environ.update(PYTHONNOUSERSITE='1', PYTHONDONTWRITEBYTECODE='1')
    osinfo = platform.freedesktop_os_release()
    runtime = {
        'OS': (osinfo.get('ID','')+' '+osinfo.get('VERSION_ID',''),'ubuntu 24.04'),
        'CPU': (platform.machine(),'x86_64'),
        'Python': (platform.python_version(),'3.12.16')
    }
    for name, cmd, pos, expected in [('Node',['node','--version'],0,'v24.22.3'),
                                    ('OpenSSL',['openssl','version'],1,'3.5.10')]:
        actual = subprocess.check_output(cmd,text=True).split()[pos] if shutil.which(cmd[0]) else 'missing'
        runtime[name] = (actual,expected)
    for package, expected in [('wasmtime','51.0.0'),('aiohttp','3.14.5'),('playwright','1.62.0')]:
        try:
            installed = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            installed = 'missing'
        runtime[package] = (installed, expected)
    for name,(value, expected) in runtime.items():
        print(name, value, 'OK' if value==expected else 'requires / requis · '+expected, flush=True)
    require(all(v==want for v,want in runtime.values()), 'Runtime mismatch / Environnement incompatible')
    require(shutil.which('python') and os.path.samefile(shutil.which('python'),sys.executable),
            'Activate the dedicated Python environment')
    require(ctypes.CDLL('libsodium.so.23').sodium_init() >= 0, 'libsodium.so.23 required')
    print('libsodium.so.23 OK · preflight only / configuration seulement',flush=True)


def manifest(folder, release):
    entries = {f:dict(sha256=digest(folder/f),bytes=(folder/f).stat().st_size) for f in TOOLS}
    entries[ZIP] = dict(sha256=release.SPEC['sha256'],bytes=release.SPEC['bytes'])
    entries[PROOFS] = dict(sha256=ARCHIVE,bytes=209555029)
    body = dict(scope=SCOPE,files=entries,sharing=False,validators=False,public_writes=False)
    return (json.dumps(body,sort_keys=True,indent=2)+'\n').encode()


def public_key(key, fingerprint):
    require(re.fullmatch('[a-zA-Z0-9_-]{43}',key), 'Expected unpadded public key in base64url')
    raw = base64.urlsafe_b64decode(key+'=')
    require(base64.urlsafe_b64encode(raw)[:-1].decode()==key and
            hashlib.sha256(raw).hexdigest()==fingerprint.lower(), 'Public key fingerprint mismatch')


def authenticate(key, fingerprint, action):
    public_key(key, fingerprint)
    require(digest(HERE/'release.py')==CODE,'Wrong release checker')
    release = module(HERE/'release.py')
    read = release.read
    body = read(HERE/'ubuntu.json',16384)
    release.authentication(key,read(HERE/'ubuntu.json.sig',64),body)
    require(body==manifest(HERE,release),'Signed inventory mismatch')
    require(read(HERE/'mirror2.json',8192)==release.statement(),'Wrong mirror2 statement')
    release.authentication(key,read(HERE/'mirror2.json.sig',64),release.statement())
    if action=='open':
        return release,None
    require(digest(HERE/PROOFS)==ARCHIVE,'Unexpected archive')
    return release,release.inspect(HERE/ZIP)


def private(path):
    s = path.lstat()
    require(path.resolve()==path and stat.S_ISDIR(s.st_mode) and s.st_uid==os.getuid()
            and not s.st_mode&0o077, 'Use a private directory without symlinks')


def unpack(release,data,root):
    require(len(data)==release.SPEC['bytes'] and release.sha(data)==release.SPEC['sha256'],
            'Unrecognized package')
    require(root.is_absolute() and root==root.resolve(), 'Use an absolute destination without symlinks')
    root.mkdir(mode=0o700)
    private(root)
    app = root/'app'
    app.mkdir(mode=0o700)
    with ZipFile(io.BytesIO(data)) as z:
        z.extractall(app)
    subprocess.run([sys.executable,'-I','-B','verify.py'],cwd=app,check=True)
    subprocess.run([sys.executable,'-I','-B','beacon/stream/install_stream.py',app/'native'],
                   cwd=app,check=True)
    require(release.readback(app)==8576,'Unexpected installation')
    for folder in ('state','state/ipfs','state/work'):
        (root/folder).mkdir(mode=0o700)


def replay(release,root,source=None):
    private(root)
    app, state = root/'app', root/'state'
    for d in (state,state/'ipfs',state/'work'):
        private(d)
    require(release.readback(app)==8576,'Installed files changed')
    for name, expected in [('pins.json','pins_sha256'),('target-516.json','target_sha256')]:
        if source is not None and not (state/name).exists():
            data = source.read(name)
            require(release.sha(data)==release.SPEC[expected], 'Wrong archive anchor')
            with (state/name).open('xb') as f:
                f.write(data)
        require(digest(state/name)==release.SPEC[expected], 'Changed anchor')
    base = app/'native/station1'
    mesh = base/'research/genesis_test/join/native/multiuser/live/continuous/mesh'
    paths = [app/'beacon',app/'native/stream2',mesh,mesh.parent,mesh.parents[1],
             mesh.parents[2],mesh.parents[3]/'web',base]
    env = dict(os.environ,BEACON_MESH=str(mesh),PYTHONPATH=os.pathsep.join(map(str,paths)))
    cmd = ['node','--max-old-space-size=192',HERE/'offline.mjs',app,state,
           'load' if source is not None else 'replay']
    print('Verifying 516 blocks locally / Vérification locale des 516 blocs…',flush=True)
    start = time.monotonic()
    result = None
    count = 0
    with subprocess.Popen(cmd,cwd=app,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
        try:
            for line in proc.stdout:
                require(result is None, 'Unexpected data after verification')
                if line.startswith(b'{'):
                    result = json.loads(line)
                    proc.stdin.close()
                    continue
                require(source is not None and re.fullmatch(rb'bafkrei[a-z2-7]{52}\n',line),
                        'Unexpected proof request')
                key = line.strip().decode()
                require(0 < source.getinfo(key).file_size <= 1048576, 'Invalid proof size')
                proc.stdin.write(base64.b64encode(source.read(key))+b'\n')
                proc.stdin.flush()
                count += 1
                if count%400==0:
                    print(count,'objects read / objets lus',flush=True)
            rc = proc.wait()
            require(rc==0,'Offline process exit '+str(rc))
            require(result and result['height']==516 and result['objects']==2066
                    and result['offline']==count and result['receipt']==release.SPEC['receipt']
                    and result['sharing'] is result['writes'] is False, 'Offline replay failed')
        finally:
            if proc.poll() is None:
                proc.terminate()
    print(json.dumps(result,sort_keys=True),flush=True)
    print('Verified / Vérifié · %.3f s' % (time.monotonic()-start),flush=True)
    return result


def panel(root,report):
    # The displayed height belongs to this process's completed replay only.
    ui = module(root/'app/panel.py')

    class Offline(ui.Control):
        def view(self):
            v = super().view()
            require(not v['authorized'] and not v['settings']['enabled'], 'Sharing must stay off')
            v['status'] = dict(phase='off',serving=False,verified=report['height'],disk=report['bytes'])
            return v

    ui.Control = Offline
    ui.main(root/'state','off')


def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=('check','verify','install','resume','open'))
    p.add_argument('root',nargs='?',type=Path)
    args = p.parse_args()
    preflight()
    if args.action=='check':
        return
    key = input('Independently authenticated public key / Clé publique vérifiée séparément > ').strip()
    fingerprint = input('Trusted SHA-256 of 32 public bytes / Empreinte publique indépendante > ').strip()
    release,data = authenticate(key,fingerprint,args.action)
    print('Signed statements verified / Déclarations signées vérifiées')
    if args.action=='verify':
        return
    require(args.root and args.root.is_absolute(), 'Choose an absolute destination')
    root = args.root
    if args.action=='install':
        unpack(release,data,root)
    del data
    if args.action in ('install','resume'):
        with ZipFile(HERE/PROOFS) as source:
            report = replay(release,root,source)
    else:
        report = replay(release,root)
    panel(root,report)


if __name__=='__main__':
    try:
        main()
    except (OSError,ValueError,EOFError,subprocess.SubprocessError) as exc:
        sys.exit('STOP · '+str(exc))
