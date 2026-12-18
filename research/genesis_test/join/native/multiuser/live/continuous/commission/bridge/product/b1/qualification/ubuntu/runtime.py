"""Verify a second copy of the runtime against Node's signed distribution."""
import hashlib
import subprocess
import tarfile
import tempfile
from pathlib import Path

KEYS = 'aa9c60e03ede6da1e133786ee621a6083b3a5e71'
ACTIVE = ["5BE8A3F6C8A5C01D106C0AD820B1A390B168D356","DD792F5973C6DE52C432CBDAC77ABFA00DDBF2B7","F97B429D4DB00B9643F6A4C645D265CD0412B8B5","890C08DB8579162FEE0DF9DB8BEAB4DFCF555EF4","C82FA3AE1CBEDC6BE46B9360C43CEC45C17AB93C","108F52B48DB57BB0CC439B2997B01419BD92F80A","655F3B5C1FB3FA8D1A0CA6BDE4A7D232B936D2FD","A363A499291CBBC940DD62E41F10027AF002F8B0"]
BASE = 'https://nodejs.org/dist/v24.24.0/'
DIST = 'node-v24.24.0-linux-x64'

def download(url, target):
    subprocess.run(['curl','-fsS','--max-time','90','--retry','2','--max-filesize','100000000',
                    '-o',str(target),url], check=True)

def verify(binary):
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)
        for key in ACTIVE:
            download(f'https://raw.githubusercontent.com/nodejs/release-keys/{KEYS}/keys/{key}.asc',root/key)
        gpg=['gpg','--batch','--homedir',d,'--no-auto-key-retrieve']
        subprocess.run(gpg+['--import',*[str(root/k) for k in ACTIVE]],check=True)
        for f in ('SHASUMS256.txt','SHASUMS256.txt.sig',DIST+'.tar.xz'):
            download(BASE+f,root/f)
        status=subprocess.check_output(gpg+['--status-fd','1','--verify','SHASUMS256.txt.sig',
                                            'SHASUMS256.txt'],cwd=d,text=True)
        signed=[x.split()[-1] for x in status.splitlines() if x.startswith('[GNUPG:] VALIDSIG ')]
        if len(signed)!=1 or signed[0] not in ACTIVE or any(x in status for x in ('EXPKEYSIG','EXPSIG','REVKEYSIG')):
            raise ValueError('Untrusted Node release signer')
        archive=root/(DIST+'.tar.xz')
        expected=hashlib.sha256(archive.read_bytes()).hexdigest()+'  '+archive.name
        if expected not in (root/'SHASUMS256.txt').read_text().splitlines():
            raise ValueError('Distribution hash differs')
        with tarfile.open(archive,'r:xz') as tar:
            if tar.extractfile(DIST+'/bin/node').read()!=binary.read_bytes():
                raise ValueError('npm and signed Node release differ')
        print('Verified Node signer',signed[0],expected)
