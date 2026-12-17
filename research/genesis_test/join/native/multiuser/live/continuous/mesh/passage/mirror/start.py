"""Local review only. Upgrade an authenticated mirror1 ZIP into a new, offline tree."""
from hashlib import file_digest, sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parent
BASE='731c63357d93b994d008b6eac6e597037df30ecaa3c3c661da0f26e3aa0feaea'
NAME='SOVEREIGN-NODE-TEST-mirror2-UNSIGNED.zip'


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def inputs():
    manifest=json.loads((ROOT/'review.json').read_bytes())
    check(manifest['base_sha256']==BASE and manifest['status']=='UNSIGNED TEST HOLD','Review scope')
    for name,expected in manifest['overlay'].items():
        file=ROOT/name
        check(file.parent==ROOT and not file.is_symlink() and
              sha256(file.read_bytes()).hexdigest()==expected,'Input mismatch / Fichier différent')
    code=runpy.run_path(str(ROOT/'build.py'))
    check(set(manifest['overlay'])==set(code['FILES'])|{'build.py','start.py'},'Incomplete overlay')
    return code


def update(source,output):
    code=inputs()
    with source.open('rb') as f:
        check(file_digest(f,'sha256').hexdigest()==BASE,'Expected original mirror1 / Archive mirror1 requise')
        f.seek(0)
        with ZipFile(f) as z:
            files={k:z.read(k) for k in z.namelist() if k not in ('MIRROR.sha256','inventory.json')}
    for name in code['FILES']:
        files[name]=(ROOT/name).read_bytes()
    code['package'](files,output)


def main(source,destination):
    os.umask(0o077)
    check(sys.version_info[:3]==(3,12,16),'Python 3.12.16')
    check(subprocess.check_output(['node','--version']).strip()==b'v24.24.0','Node 24.24.0')
    for name,wanted in [('wasmtime','51.0.0'),('aiohttp','3.14.5'),('playwright','1.62.0')]:
        check(version(name)==wanted,name+' '+wanted)
    check(not destination.exists() and not destination.is_symlink(),'Choose a new folder / Choisir un nouveau dossier')
    destination.mkdir(mode=0o700)
    archive=destination/NAME
    print('1 / 3   Checking inputs · Vérification des fichiers',flush=True)
    update(source,archive)
    app=destination/'app'
    state=destination/'state'
    app.mkdir(mode=0o700)
    state.mkdir(mode=0o700)
    with ZipFile(archive) as z:
        z.extractall(app)
    print('2 / 3   Verifying installation · Vérification de l’installation',flush=True)
    subprocess.run(['sh','run.sh','install'],cwd=app,check=True)
    subprocess.run([sys.executable,'-I','-B','verify.py'],cwd=app,check=True)
    print('3 / 3   OFF · Open the local link in state/dashboard.url on this machine.')
    print('        HORS LIGNE · Ouvrez le lien de state/dashboard.url sur cet ordinateur.')
    print('Ctrl+C to stop · Ctrl+C pour arrêter',flush=True)
    os.chdir(app)
    os.execlp('sh','sh','run.sh','panel',str(state),'off')


if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit('python -I -B start.py MIRROR1.zip NEW_FOLDER')
    main(Path(sys.argv[1]).absolute(),Path(sys.argv[2]).absolute())
