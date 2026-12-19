"""Collect relevant license texts from pinned source extracts. No network or glob."""
import hashlib
import json
from pathlib import Path
import shutil

SOURCE = Path(__file__).resolve().parent
INDEX = 'e9ae6b7075290deffbdc06ad48666d47d6285b2970b280072ab834f5ca1dcde9'
PARTS = (
    'c6f458f4e5d07e4e40c9437a5e6f5de480ffa7d06c5de6abb397005fa6b10623',
    '1a681b9f912501a96fbe9206300630d5ea6b9f3a09a03eef60cfa0c853930733',
    '1d1ec3ed983e5408d004b6662660bfccd0d50f1658acc4e279d81e752065307a',
    'bb449fc0edc4f79991113ee38fecc52dcfc43a9af40a5ea910ddf2b59883f309',
)
PACKAGES = {'@noble/post-quantum': '0.5.4', '@noble/curves': '2.0.1',
            '@noble/hashes': '2.0.1', 'pyodide': '0.27.7'}
NOTICE_SET = 'locked-software-notices/1'


def sha(b):
    return hashlib.sha256(b).hexdigest()


def check(ok, message):
    if not ok:
        raise ValueError(message)


def collect(root):
    lock = (SOURCE/'notice-lock.json').read_bytes()
    check(sha(lock) == INDEX, 'wrong notice index')
    rows = json.loads(lock)
    check(len(rows) == len({r['name'] for r in rows}) == 29, 'notice count')
    packages = json.loads((root/'candidate/package-lock.json').read_bytes())['packages']
    check(all(packages['node_modules/'+n]['version'] == v for n, v in PACKAGES.items()), 'npm version')
    check({r['name'] for r in rows} >= {k.replace('@noble/', 'noble-') for k in PACKAGES},
          'npm notices')
    check(not list((root/'python').rglob('_dbm*.so')), 'unexpected Berkeley DB')
    target = root/'notices'
    target.mkdir()
    (target/'notice-lock.json').write_bytes(lock)
    shutil.copyfile(SOURCE/'SOURCES.md', target/'SOURCES.md')
    parts = []
    for n, digest in enumerate(PARTS, 1):
        name = f'NOTICES-{n}.txt'
        part = (SOURCE/name).read_bytes()
        check(sha(part) == digest, 'notice part ' + name)
        (target/name).write_bytes(part)
        parts.append(part)
    for row in rows:
        data = parts[row['part']-1]
        i = row['offset']
        check(sha(data[i:i+row['bytes']]) == row['sha256'], 'changed source ' + row['name'])
    return dict(scope=NOTICE_SET, sources=len(rows), index_sha256=INDEX, parts=list(PARTS),
                npm_browser=PACKAGES, host_libraries_redistributed=False)
