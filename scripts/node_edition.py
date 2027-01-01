"""Build a closed, portable, keyless TEST-Y observer from the original public bytes."""
import json
from base64 import b64encode
from html import escape
from pathlib import Path
from test_y_portal import snapshot, canonical, digest, archive, HISTORY, HISTORY_PIN
from test_y_wallet import csp

SOURCE = 'docs/node/'
BASE = 'e182f87cda44834c68e74d972fd1a9135703f575'
KIT = 'Sovereign-Node-H15.zip'
CLI = 'Node-Headless-H15.zip'
READER = 'Node-Offline.html'
ART = ('dawn.webp', 'bridges.webp', 'keepsake.webp')
REPORTS = ('Node-EN.pdf','Node-FR.pdf','Node-Founder.pdf','acceptance.json')
FILES = (*ART,*REPORTS,KIT,CLI,READER,'index.html','fr.html','SHA256SUMS','provenance.json','sbom.json')

def build(root, read):
    def get(n):
        return read(root, SOURCE+n)
    packed, table, net = snapshot(root,read)
    proof = read(root, 'docs/test-y/proof.js')
    if digest(proof) != 'bd104f2def8e4b4683b66e220ceded2b6504244cc802e179f2ea20965d370bf7':
        raise ValueError('review the changed verifier before updating NODE')
    notices = read(root,'docs/test-y/proof-notices.txt')
    last = net['receipts'][-1]
    parts = [(i,len(packed[i:i+262144]),digest(packed[i:i+262144])) for i in range(0,len(packed),262144)]
    pin = dict(files=table, parts=parts, bytes=len(packed),sha256=HISTORY_PIN,chain=net['chain_id'],
               root=last['state_root'],tip=last['block'])
    shared = b"'use strict';\nconst pin="+canonical(pin)+b';\n'+proof+b'\n;\n'+get('check.js')
    cli = b'#!/usr/bin/env node\n'+shared+b'\n'+get('cli.js')
    sbom = {'bomFormat':'CycloneDX','specVersion':'1.5','version':1,'components':[
        {'type':'library','name':n,'version':v,'licenses':[{'license':{'id':'MIT'}}]}
        for n,v in [('@noble/curves','2.4.0'),('@noble/hashes','2.4.0'),('@noble/post-quantum','0.7.1'),('@scure/bip39','2.4.0')]]}
    base = {'observer.cjs':cli,HISTORY:packed,'START.md':get('START.md'),'Containerfile':get('Containerfile'),
            'proof-notices.txt':notices,'sbom.json':canonical(sbom)+b'\n'}
    def pack(items):
        sums = ''.join(digest(raw)+'  '+k+'\n' for k,raw in sorted(items.items()))
        return archive({**items,'SHA256SUMS':sums.encode()})
    files = {'sbom.json':base['sbom.json'], CLI:pack(base)}
    def page(lang,offline):
        imgs = ['data:image/webp;base64,'+b64encode(get(n)).decode() if offline else n for n in ART]
        css = get('node.css').decode()
        data = dict(lang=lang,offline=offline,art=imgs,bytes=len(packed),sha256=HISTORY_PIN,
                    example=net['receipts'][12]['id'],genesis=table[0][3],book=json.loads(get('book.json')),
                    downloads={} if offline else {n:[len(files[n]),digest(files[n])] for n in (KIT,CLI,READER,*REPORTS)})
        js = ('const edition='+canonical(data).decode()+';\nconst embedded="'+
              (b64encode(packed).decode() if offline else '')+'";\nconst verifier='+
              json.dumps((shared+b'\n'+get('worker.js')).decode())+';\n'+get('app.js').decode())
        if '</script' in js.lower() or '</style' in css.lower() or '\r' in js+css:
            raise ValueError('unexpected delimiter')
        policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; object-src 'none'; "
                  "worker-src blob:; img-src "+("data:" if offline else "'self'")+"; connect-src "+
                  ("'none'" if offline else "'self'")+"; style-src "+csp(css)+"; script-src "+csp(js))
        return (f'<!doctype html><html lang="{lang}"><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{policy}">'
              '<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer">'
              '<title>SOVEREIGN Ω NODE v8.8.8 ∞ · TEST-Y</title><style>'+css+'</style><body><div id="app">'
              'Enable JavaScript in a trusted browser. Activez JavaScript dans un navigateur de confiance.</div>'
              '<details class="legal"><summary>Licences · Notices</summary><pre>'+escape(notices.decode())+
              '</pre></details><script>'+js+'</script></body></html>').encode()
    files[READER] = page('en',True)
    files[KIT] = pack({'NODE.html':files[READER],**base})
    return files, page

def publish(root,read):
    files,page = build(root,read)
    files.update({n:read(root,SOURCE+n) for n in (*ART,*REPORTS)})
    files.update({'index.html':page('en',False),'fr.html':page('fr-CA',False)})
    files['provenance.json'] = canonical(dict(source_baseline=BASE,archive=HISTORY_PIN,scope='TEST-Y H15',
        signed=False,build='python3 scripts/node_edition.py NEW_DIRECTORY',
        inputs={p:digest(read(root,p)) for p in ['scripts/node_edition.py','scripts/test_y_portal.py',
            'scripts/test_y_wallet.py','docs/test-y/proof.js','docs/test-y/proof-notices.txt']+
            [SOURCE+n for n in ('node.css','app.js','check.js','worker.js','cli.js','book.json','Containerfile','START.md',*ART,*REPORTS)]},
        outputs={n:digest(data) for n,data in files.items()}))+b'\n'
    files['SHA256SUMS'] = ''.join(digest(files[n])+'  '+n+'\n' for n in sorted(files)).encode()
    if set(files)!=set(FILES):
        raise ValueError('NODE inventory')
    return files

if __name__=='__main__':
    import sys
    dest = Path(sys.argv[1])
    files = publish(Path(__file__).resolve().parents[1],lambda base,path:(base/path).read_bytes())
    dest.mkdir(exist_ok=False)
    for name,data in files.items():
        (dest/name).write_bytes(data)
