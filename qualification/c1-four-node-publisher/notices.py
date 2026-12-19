#!/usr/bin/env python3
"""Generate the reproducible notice file from the selected TCP transport, offline."""
import hashlib
import html
import json
from pathlib import Path
import re
import sys
import tarfile

TRANSPORT = '1a582dfda9f9c4d21ac2f69a37bddbc35893bf712bec7cfa3452d59685d14191'
INVENTORY = 'a396cd22983deb7c7de5f4ea9c88aef94a9f2064aad4d539f620f1008c654969'
ROOT = 'Four-NODE-TEST/'
CHOICE = {'Apache-2.0 OR MIT':'Apache-2.0', '(BSD-3-Clause OR GPL-2.0)':'BSD-3-Clause',
          'WTFPL OR ISC':'ISC', '(WTFPL OR MIT)':'MIT'}
SINGLE = {'Apache-2.0','MIT','ISC','0BSD','BSD-3-Clause','BlueOak-1.0.0','WTFPL'}
EXCLUDED = ('node_modules/@libp2p/webrtc/', 'node_modules/node-datachannel/',
            'node_modules/@node-datachannel/')
PKG = re.compile(r'node_modules/(?:.+?/node_modules/)?(?:@[^/]+/)?[^/]+/package\.json')
LEGAL = re.compile(r'license|licence|copying|notice|copyright',re.I)

def need(ok, reason):
    if not ok:
        raise ValueError(reason)

def sha(b):
    return hashlib.sha256(b).hexdigest()

def generate(archive, index):
    raw = index.read_bytes()
    need(sha(raw) == INVENTORY,'unreviewed B2 inventory')
    inv = json.loads(raw)
    docs = {}
    with archive.open('rb') as f:
        need(hashlib.file_digest(f,'sha256').hexdigest() == TRANSPORT,'unreviewed transport')
        f.seek(0)
        with tarfile.open(fileobj=f,mode='r|gz') as t:
            for item in t:
                if not item.isfile():
                    continue
                need(item.name.startswith(ROOT),'root mismatch')
                p = item.name[len(ROOT):]
                need(not p.startswith(EXCLUDED) and not p.endswith('.node'),'unexpected npm binary')
                leaf = p.split('/')[-1]
                if PKG.fullmatch(p) or leaf.lower() == 'readme.md' or LEGAL.search(leaf) or p.startswith('licenses/'):
                    need(p not in docs,'duplicate path')
                    docs[p] = t.extractfile(item).read()
    # One copy per unique notice. The reference table identifies every location.
    texts = {}
    def record(data, expected=None):
        h = sha(data)
        need(not expected or h == expected,'notice input changed')
        texts[h] = data.decode('utf-8')
        return h
    result = ['SOVEREIGN Ω · Four-NODE private TCP TEST · Third-party notices / Avis de tiers',
              'Transport SHA-256 ' + TRANSPORT, 'B2 inventory SHA-256 ' + INVENTORY,
              'Use only with this transport. Preserve these notices with every copy.',
              'Conserver ces avis avec chaque copie de cette distribution TCP privée.',
              'Original notices and source headers remain in the shipped files.',
              'Browser minified assets and their maps, optional WebRTC and node-datachannel',
              'are omitted. No third-party npm source file in the selection was rewritten.',
              'The vendor notices below include the upstream Node.js component inventory.',
              'GossipSub and Denque are the vendored B2 adaptations. Retain their licenses.',
              'The upstream B2 inventory also lists excluded inputs. The installed list follows.', '']
    def vendor(p,h):
        result.append(p+'  '+record(docs[p],h))
    for p,h in sorted(inv['archived_first_level_vendor_notices'].items()):
        vendor(p.removeprefix('B1/'),h)
    packages = {p for p in docs if PKG.fullmatch(p)}
    versions = set()
    used = set()
    for entry in inv['components']:
        path = entry['path'].removeprefix('B1/')
        if path.startswith(EXCLUDED):
            continue
        packages.remove(path+'package.json')
        meta = json.loads(docs[path+'package.json'])
        name,ver,claim = meta['name'],meta['version'],meta['license']
        need((name,ver,claim) == (entry['name'],entry['version'],entry['metadata_license_claim']),
             'metadata change '+path)
        versions.add((name,ver))
        license_id = CHOICE.get(claim,claim)
        need(license_id in SINGLE,'unreviewed license')
        refs = []
        for leaf,h in sorted(entry['archived_top_level_notice_sha256'].items()):
            refs.append(record(docs[path+leaf],h))
            used.add(path+leaf)
        readme = docs.get(path+'README.md',b'')
        if license_id == 'Apache-2.0':
            need(refs or re.search(rb'apache.*2\.0',readme,re.I),'no Apache grant '+path)
            refs.append(record(docs['DENQUE-LICENSE']))
        elif name in ('agent-base','https-proxy-agent'):
            text = readme.decode()
            start = text.index('(The MIT License)')
            end = text.index('OTHER DEALINGS IN THE SOFTWARE.', start)
            refs.append(record(html.unescape(text[start:end+len('OTHER DEALINGS IN THE SOFTWARE.')]).encode()))
        elif name == 'err-code':
            need(meta['author'].startswith('IndigoUnited ') and b'MIT License' in readme,'err-code attribution')
            # Preserve the declared author, without inventing a copyright year.
            terms = docs['node_modules/abort-controller/LICENSE']
            refs.append(record(('err-code · Author as distributed: '+meta['author']+'\nMIT License\n\n').encode()
                               +terms[terms.index(b'Permission is hereby granted'):]))
        elif name == 'truncate-utf8-bytes':
            refs.append(record(docs['node_modules/utf8-byte-length/LICENSE.WTFPL.txt']))
        need(refs,'uncovered component '+path)
        result.extend(['',name+'@'+ver+'  '+license_id, path,
                       'Notices SHA-256  '+' '.join(sorted(set(refs)))])
    need(not packages and len(versions)==258 and len([p for p in docs if PKG.fullmatch(p)])==283,
         'incomplete installed inventory')
    for p,data in sorted(docs.items()):
        if p.startswith('node_modules/') and LEGAL.search(p.split('/')[-1]) and p not in used:
            result.extend(['',p+'  '+record(data)])
    result.extend(['','283 installed package instances · 258 distinct name/version pairs',
                   'Unmodified notice texts are indexed by SHA-256 of their original bytes.'])
    for h,txt in sorted(texts.items()):
        result.extend(['','---- '+h+' ----',txt])
    return ('\n'.join(result)+'\n').encode('utf-8')

if __name__ == '__main__':
    sys.stdout.buffer.write(generate(Path(sys.argv[1]),Path(sys.argv[2])))
