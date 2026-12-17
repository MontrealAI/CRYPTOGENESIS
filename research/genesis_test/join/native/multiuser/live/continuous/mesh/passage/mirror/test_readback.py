"""Check the pinned release, then test the candidate on disposable public copies only."""
import hashlib
import json
import lzma
import os
from pathlib import Path
import sys
import tarfile
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[2]
ASSEMBLY='368e6225e2d1b5fbe39e0b7f3f2096c0d0fff0e10d97ca4f23de24afdb98141c'
H11='b76a2c72b78f316bb7a757aaaf0a5a5a21f2891833805738d070bb4f60e15974'


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def check_files(assets):
    lock=BASE/'commission/distribution/assembly.json'
    assert digest(lock)==ASSEMBLY
    spec=json.loads(lock.read_bytes())
    for folder,rows in [(BASE,spec['source_sha256']),(assets,spec['release_inputs'])]:
        for name,expected in rows.items():
            assert digest(folder/name)==expected, name
        print('SHA-256 matched',len(rows),'files',flush=True)
    fronts=BASE/'mesh/fronts/evidence/FRONTS.json'
    assert digest(fronts)==spec['fronts_sha256']
    assert json.loads(fronts.read_bytes())['files']['relay.py']==spec['shared_admission']['sha256']
    name='private/repo/research/genesis_test/join/native/multiuser/live/restart/exchange.py'
    with tarfile.open(assets/'Private-Linux-amd64.tar.gz',mode='r|gz') as release:
        matches=[]
        for entry in release:
            if entry.name==name:
                assert entry.isfile() and entry.size<65536
                matches.append(hashlib.sha256(release.extractfile(entry).read()).hexdigest())
        assert matches==[spec['publisher_sha256']]
    actual=digest(BASE.parent/'restart/exchange.py')
    assert actual==json.loads((HERE/'review.json').read_bytes())['separate_publisher_source']['exchange_sha256']
    assert actual!=matches[0]
    print('Published publisher',matches[0],'separate review source',actual,flush=True)


def projection(tmp):
    # Only exercise.raw/sha/cid are used. Leave its two optional browser imports
    # unbound to prevent this filesystem check from launching a browser or service.
    live=BASE.parent
    sys.path[:0]=[str(live/'restart'),str(live)]
    with patch.dict(sys.modules,{'aiohttp':SimpleNamespace(web=None),
                                'playwright.async_api':SimpleNamespace(async_playwright=None)}):
        from exchange import Exchange, raw, cid
    fixture=BASE/'mesh/beacon/evidence/h11.json.xz'
    assert digest(fixture)==H11
    h=json.loads(lzma.decompress(fixture.read_bytes()))
    parts=('receipts','seals','checkpoints')
    doc=dict(h['profile'],**{p:[r[p] for r in h['rows'][:2]] for p in parts})
    blocks={}
    def put(x):
        b=raw(x)
        k=cid(b)
        blocks[k]=b.decode()
        return k
    m=dict(profile=put(h['profile']),schema='join-native-history-1',**{p:[] for p in parts})
    for i in range(2):
        for p in parts:
            m[p].append(put(doc[p][i]))
        root=put(m)
    assert root=='bafkreigdckl6hlyckqthwcoiibc6znjg5shqh5vvvht7qxzmkzafymoalu'
    saved=dict(root=root,pins=h['pins'],manifest=m,doc=doc)
    spool,private=tmp/'spool',tmp/'reader'
    out=spool/'out'
    out.mkdir(parents=True)
    (spool/'in').mkdir()
    private.mkdir()
    (private/'reader.json').write_bytes(raw(dict(root=root,pins=h['pins'],blocks=blocks)))
    def write(path,b):
        temp=path.with_suffix('.new')
        temp.write_bytes(b)
        temp.replace(path)
    def cold():
        return Exchange(spool,private,write)
    cold().certified(saved)
    first,second=(out/k for k in m['receipts'])
    before={k:(out/k).stat().st_ino for k in blocks}
    first.write_bytes(first.read_bytes()[:-1])
    second.write_bytes(b'!'+second.read_bytes()[1:])
    cold().certified(saved)
    for k,b in blocks.items():
        assert (out/k).read_bytes()==b.encode()
        if k not in m['receipts']:
            assert (out/k).stat().st_ino==before[k]
    first.unlink()
    second.chmod(0o600)
    cold().certified(saved)
    assert first.read_bytes()==blocks[first.name].encode() and second.stat().st_mode&0o777==0o640
    first.unlink()
    for link in (first.symlink_to,first.hardlink_to):
        link(second)
        test=cold()
        try:
            test.certified(saved)
        except ValueError:
            assert test.head is test.pulse is None
        else:
            raise AssertionError('indirect proof accepted')
        first.unlink()
    def fail(path,data):
        raise OSError('interrupted write')
    test=Exchange(spool,private,fail)
    boundary=(out/'certified').read_bytes()
    try:
        test.certified(saved)
    except OSError:
        assert test.head is test.pulse is None and (out/'certified').read_bytes()==boundary
    else:
        raise AssertionError('interruption ignored')
    print('Cold projection passed. Truncation, changed bytes, missing copy, permissions, links and interrupted write. No signer.')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Run without optimization')
    os.umask(0o077)
    check_files(Path(sys.argv[1]))
    with tempfile.TemporaryDirectory() as tmp:
        projection(Path(tmp))
