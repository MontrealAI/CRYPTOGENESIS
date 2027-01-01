"""Verify an extracted MILLENNIUM edition with no imports from the packager.
Run in a new directory containing just the ZIP and its detached manifest.
"""
from pathlib import Path, PurePosixPath
from hashlib import sha256, file_digest
from zipfile import ZipFile
import gzip
import json
import re
import sys


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def safe(name):
    p = PurePosixPath(name)
    check(not p.is_absolute() and '..' not in p.parts and p.as_posix() == name
          and '\\' not in name and name not in ('', '.'), 'unsafe name ' + name)


def listing(folder, name):
    entries = {}
    for row in (folder / name).read_text(encoding='utf-8').splitlines():
        match = re.fullmatch(r'([a-f0-9]{64})  (.+)', row)
        check(match, 'malformed checksum ' + name)
        h, k = match.groups()
        safe(k)
        check(k not in entries, 'duplicate ' + k)
        with (folder / k).open('rb') as f:
            check(file_digest(f, 'sha256').hexdigest() == h, 'digest ' + k)
        entries[k] = h
    check(entries, 'empty manifest ' + name)
    print(name, len(entries), 'PASS', flush=True)
    return entries


def unpack(src, destination):
    with ZipFile(src) as z:
        names = z.namelist()
        check(len(set(names)) == len(names), 'duplicate ZIP entry')
        for info in z.infolist():
            safe(info.filename)
            check((info.external_attr >> 28) != 10, 'symbolic link')
        z.extractall(destination)
        return set(names)


def audit(root):
    name = 'Millennium-Collection.zip'
    members = unpack(root / name, root)
    external = listing(root, 'Collection-SHA256.txt')
    check(set(external) == members | {name}, 'external coverage')
    inner = listing(root, 'Collection-files.sha256')
    check(set(inner) == members - {'Collection-files.sha256'}, 'archive coverage')
    alias = listing(root, 'Frontier-SHA256.txt')
    check(alias == listing(root, 'SHA256SUMS.txt'), 'manifest disagreement')
    check(set(alias) == set(inner) - {'SHA256SUMS.txt', 'Frontier-SHA256.txt'}, 'alias coverage')
    required = set("""Audit-EN-FR.md Frontier-EN.pdf Frontier-FR.pdf Frontier-SHA256.txt
        Living-Frontier-v1.zip Millennium-12.html Millennium-EN.pdf Millennium-FR.pdf
        Millennium-Frames.zip Millennium-Frontier.zip Millennium-Live-EN.pdf
        Millennium-Live-FR.pdf Millennium-Live.html Millennium-Omega.html
        Millennium-V5-Native-Supplement.json Millennium-v1.zip proof.zip summary.csv
        Millennium-Gallery.html index.html fr.html""".split())
    check(required <= members, 'missing historical or bilingual files')
    reader = (root / 'Millennium-Live.html').read_bytes()
    check(sha256(reader).hexdigest() == alias['Millennium-Live.html'], 'standalone digest')
    for entry in ('index.html', 'fr.html'):
        route = (root / entry).read_text(encoding='utf-8')
        check(route.count('name="reader-sha256" content="' + sha256(reader).hexdigest() + '"') == 1
              and "new URL('Millennium-Live.html',location.href)" in route
              and 'reader.hash=location.hash' in route, 'wrong reader ' + entry)
    check((root / 'fr.html').read_bytes() == (root / 'index.html').read_bytes().replace(
        b'<html lang="en">', b'<html lang="fr-CA">', 1), 'reader parity')
    for kit, target in [('Millennium-v1', 'v1'), ('Millennium-Frames', 'frames-kit'),
                        ('Living-Frontier-v1', 'living-451'), ('Millennium-Frontier', 'frontier'),
                        ('Edition-source', 'edition')]:
        folder = root / target
        files = unpack(root / (kit + '.zip'), folder)
        inventory = listing(folder, 'SHA256SUMS.txt')
        check(set(inventory) == files - {'SHA256SUMS.txt'}, 'nested coverage ' + kit)
    template = root / 'edition/research/millennium_fast/v1/edition/entry.html'
    check(template.read_bytes().replace(b'@digest@', sha256(reader).hexdigest().encode())
          == (root / 'index.html').read_bytes(), 'entry template mismatch')
    listing(root / 'frontier/framing', 'included.sha256')
    living = root / 'living-451/data'
    frames = root / 'frontier/framing/data'
    pairs = json.loads((living / 'pairs.json').read_bytes())
    pairs.extend(json.loads((frames / ('fast-' + kind + '.json')).read_bytes())
                 for kind in ('framed', 'single'))
    check(len(set(p['name'] for p in pairs)) == len(pairs) == 38, 'scenario count')
    count = 0
    for p in pairs:
        data = (frames if p['profile'] in ('framed', 'single') else living) / (p['name'] + '.csv.gz')
        raw = gzip.decompress(data.read_bytes())
        rows = raw.splitlines(keepends=True)
        check(len(rows) == 12001 and sha256(raw).hexdigest() == p['full'], 'full ' + p['name'])
        check(sha256(b''.join(rows[:1201])).hexdigest() == p['short'], 'prefix ' + p['name'])
        count += len(rows) - 1
    print('38 CENTURY prefixes and', count, 'monthly rows PASS', flush=True)
    return external[name]


if __name__ == '__main__':
    print(audit(Path(sys.argv[1]).resolve()), 'Millennium-Collection.zip')
