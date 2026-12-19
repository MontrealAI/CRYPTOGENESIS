#!/usr/bin/env python3
"""Inventory redistribution inputs exactly. Metadata/assertions are not rights clearance."""
import hashlib,json,re,sys,tarfile
from collections import Counter
from pathlib import Path

B2='c88a8da4f89a7eade1762e124adaed100fa918ed9a7a2625dc7b5420de7a92c4'
P=re.compile(r'^B1/node_modules/(?:.+?/node_modules/)?(?:@[^/]+/)?[^/]+/package\.json$')
NOTICE=re.compile(r'license|licence|copying|notice|copyright',re.I)
p=Path(sys.argv[1])
with p.open('rb') as f:
    if hashlib.file_digest(f,'sha256').hexdigest()!=B2:raise SystemExit('HOLD: unpinned runtime')
pk={}; notices={}; files=set(); direct={}
with tarfile.open(p,'r|gz') as t:
    for m in t:
        if not m.isfile():continue
        name=m.name
        files.add(name)
        if P.fullmatch(name):
            j=json.load(t.extractfile(m))
            if isinstance(j.get('name'),str) and isinstance(j.get('version'),str):
                pk[name]=(j['name'],j['version'],j.get('license',j.get('licenses')))
        elif NOTICE.search(name.rsplit('/',1)[-1]) or name.startswith('B1/licenses/'):
            h=hashlib.sha256(t.extractfile(m).read()).hexdigest()
            notices[name]=h
            if not name.startswith('B1/node_modules/'):direct[name]=h
out=[]
for path,(name,ver,claim) in sorted(pk.items()):
    base=path.rsplit('/',1)[0]+'/'
    entries={f[len(base):]:h for f,h in notices.items() if f.startswith(base) and '/' not in f[len(base):]}
    out.append({'name':name,'version':ver,'path':base,'metadata_license_claim':claim,
        'public_notice_source':f'https://registry.npmjs.org/{name}/-/{name.split("/")[-1]}-{ver}.tgz',
        'archived_top_level_notice_sha256':entries})
if len(out)!=287 or len({(r['name'],r['version']) for r in out})!=261:
    raise SystemExit('HOLD: inventory mismatch')
counts=Counter(str(r['metadata_license_claim']) for r in out)
payload={'b2_sha256':B2,'scope':'observed component metadata and archived notice files; not permission',
         'installed_package_instances':len(out),'distinct_name_version':261,
         'missing_own_top_level_notice':sum(not r['archived_top_level_notice_sha256'] for r in out),
         'licence_metadata_claims_by_instance':dict(counts),'archived_first_level_vendor_notices':direct,
         'components':out}
print(json.dumps(payload,sort_keys=True,indent=2))
