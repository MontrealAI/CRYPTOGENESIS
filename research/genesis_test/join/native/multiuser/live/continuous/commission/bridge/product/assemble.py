"""Build a private, unsigned Linux x86-64 TEST archive. No service install."""
import gzip
from hashlib import sha256
from pathlib import Path
import shutil
import sys
import tarfile
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
BASE = '8777649bb4202817927237a28041a8bff0192ee78a9387d57eb149f55fcfd604'
DATA = '8a0c04ce239d7e96c66ed1b90e043dfad27a233819ca3871581dc1c070253583'
LICENSE = '0d3371e921ea91519c5fb046f169eb2fb3ac3a9cee53d06a7e87604425dc491b'
ENGINE = '48c961e7ebdbf7e3f0c375f87ab021c0a702e93ea2eefe2740abf1a0f7c1d196'


def insist(ok):
    if not ok:
        raise ValueError('Unexpected review input')


def digest(p):
    h = sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda: f.read(1048576), b''):
            h.update(chunk)
    return h.hexdigest()


def build(base, data, license_file, engine, vendor, output):
    folder = 'opt/sovereign-node-test-mirror/'
    index = base / folder / 'FILES.sha256'
    for item, pin in [(index, BASE), (data, DATA), (license_file, LICENSE), (engine, ENGINE)]:
        insist(digest(item) == pin)
    files = {}
    for line in index.read_text().splitlines():
        expected, name = line.split('  ', 1)
        if name == folder+'bin/node' or name.startswith(folder+'app/engine/node_modules/'):
            source = base/name
            insist(source.is_file() and not source.is_symlink() and digest(source) == expected)
            files['node' if name == folder+'bin/node'
                  else name.removeprefix(folder+'app/engine/')] = source
    insist(len(files) == 8532)
    files.update({'NODE-LICENSE': license_file, 'preserve-reader.mjs': engine,
                  'desktop.mjs': HERE/'desktop.mjs', 'HELP.html': HERE/'HELP.html'})
    for name in ('relay.mjs', 'gateway.py', 'check-relay.mjs', 'check_gateway.py', 'browser_check.py', 'ROLES.md', 'SETUP.html', 'roles.py', 'prepare-relay.mjs'):
        files[name] = HERE/name
    for name in ('mesh.mjs','heads.mjs','check-heads.mjs','check-mesh.mjs','check-start.py','relay-window.mjs','check-window.mjs','entrance.mjs','check-entrance.mjs','ENTRANCE.md','preflight.py'):
        files[name] = HERE/name
    modules = {f.relative_to(vendor).as_posix(): f for f in (vendor/'gossip').rglob('*') if f.is_file()}
    listing = ''.join(f'{digest(f)}  {n}\n' for n, f in sorted(modules.items()))
    insist(sha256(listing.encode()).hexdigest() == '4bb2123c4ddd522a9ddd51366afbaba742984124e77b5f6dfdcb84838de61c0a')
    files.update(modules)
    for name in ('GOSSIPSUB-LICENSE','DENQUE-LICENSE'):
        files[name] = vendor/name
    bridge = HERE.parent
    for mod in ('archive_window', 'entry_meter', 'one_origin', 'preserve_reader', 'wifi_origin',
                'read_only', 'node_https', 'check_placement'):
        files['bridge/'+mod+'.py'] = bridge/(mod+'.py')
    files['archive_trial/objects.json'] = bridge.parent/'archive_trial/objects.json'
    launchers = ['Open - Ouvrir', 'Preserve - Conserver', 'Recover - Restaurer']
    files.update({name: HERE/'launch' for name in launchers})
    launchers.append('Prepare - Préparer')
    files[launchers[-1]] = HERE/'prepare'
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        with ZipFile(data) as z:
            insist(len(z.namelist()) == 21)
            for name in z.namelist():
                insist(name.startswith('blocks/bafkrei') and len(Path(name).parts) == 2)
                files[name] = Path(z.extract(name, stage))
        program = stage/'PROGRAM.sha256'
        program.write_text(''.join(f'{digest(f)}  {n}\n' for n,f in sorted(files.items())
                                   if not n.startswith('blocks/')))
        files[program.name] = program
        with output.open('xb') as out, gzip.GzipFile(filename='', fileobj=out, mode='wb',
                compresslevel=4, mtime=0) as raw, tarfile.open(fileobj=raw, mode='w|') as archive:
            for name, path in sorted(files.items()):
                info = tarfile.TarInfo('SOVEREIGN-NODE-TEST/'+name)
                info.size = path.stat().st_size
                info.mode = 0o700 if name in launchers or name == 'node' else 0o600
                with path.open('rb') as f:
                    archive.addfile(info, f)
    print(len(files), output.stat().st_size, digest(output))


if __name__ == '__main__':
    build(*map(Path, sys.argv[1:]))
