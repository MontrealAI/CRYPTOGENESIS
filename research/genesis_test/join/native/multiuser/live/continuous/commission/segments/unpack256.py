"""Extract only cryptographically pinned public TEST objects into private scratch."""
import hashlib
import json
from pathlib import Path
import tarfile
from segments import checked, key, require

EXPECTED = '5e42b7c3cd2cfa81bdd6369fd34a75ebe570316a16a2429269b03585be19128e'


def stage(path, tmp):
    folder = Path(tmp)/'h256'
    folder.mkdir(mode=0o700)
    index = None
    with open(path,'rb') as f:
        require(hashlib.file_digest(f,'sha256').hexdigest()==EXPECTED, 'Unexpected archive')
        f.seek(0)
        with tarfile.open(fileobj=f,mode='r|xz',bufsize=1<<20) as tar:
            for entry in tar:
                if not entry.isfile():
                    continue
                if entry.name == 'index.json':
                    index = json.load(tar.extractfile(entry))
                elif entry.name.startswith('blocks/'):
                    k = key(entry.name[7:])
                    b = checked(k, tar.extractfile(entry).read((1<<20)+1))
                    with (folder/k).open('xb') as out:
                        out.write(b)
    require(len(index)==256,'Wrong index')
    pins = {k:index[0][k] for k in ('height','tip','head','cid','chain','pin')}
    (Path(tmp)/'h256.json').write_text(json.dumps(dict(pins=pins, root=index[-1]['cid'])))
