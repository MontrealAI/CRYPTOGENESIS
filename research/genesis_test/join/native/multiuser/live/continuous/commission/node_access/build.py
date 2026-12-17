"""Derive a private TEST static site. No downloads, profile, sockets or keys."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/'mesh/passage/adapter'))
import linked_front as linked

CLIENT = 'd9d0d2f97e43f2507b5388eea283be71fb0f62e5af449104a6d5846599687348'


def derive(source, dest):
    source = linked.directory(source)
    linked.verify_client(source, CLIENT)
    linked.require(dest.is_absolute() and not dest.resolve().is_relative_to(source), 'Separate output')
    dest.mkdir(mode=0o700)
    site = dest/'site'
    shutil.copytree(source, site)

    def edit(file, before, after, count=1):
        p = site/file
        text = p.read_text()
        linked.require(text.count(before) == count, 'Unexpected input in '+file)
        p.write_text(text.replace(before, after))

    # Keep the pinned descriptor and native worker identical. Only the signed transport
    # directory may select destinations. The UI origin is never an implicit gateway.
    edit('discovery.js', 'const networkPin=', """const siteRoot=new URL('./',location.href).href
const networkPin=""")
    edit('discovery.js', "request('/trust.json'", "request(siteRoot+'trust.json'")
    edit('discovery.js', 'ok(d.gateways.includes(location.origin)&&d.proofs.includes(location.origin))',
         """ok(location.protocol==='https:'&&[...d.gateways,...d.proofs,...d.signals]
    .every(url=>url.startsWith('https:')&&url!==location.origin))""")
    edit('discovery.js', 'const res=await fetch(url,', """const target=new URL(url)
  ok(target.protocol==='https:'&&(target.origin!==location.origin||url===siteRoot+'trust.json'))
  const res=await fetch(url,""")
    edit('discovery.js', "gateway===location.origin&&d.gateways.includes(gateway)",
         "gateway===turnBase&&turnVersion===d.version&&d.gateways.includes(turnBase)")
    edit('discovery.js', 'request(gateway+path,', 'request(turnBase+path,')
    edit('discovery.js', "lastProof=base.startsWith('https:')?'HTTPS':'HTTP · loopback'",
         "lastProof=new URL(base).host")
    edit('discovery.js', "info.textContent='v'+record.version",
         "info.textContent='NODE '+(gateway?new URL(gateway).host:'—')+' · v'+record.version")

    # Bind acquisition, one submit and release to one signed, ready NODE. On lost
    # acknowledgement the wallet's existing durable pending ID drives recovery.
    edit('phone.js', "let turn=''", "let turn='',turnBase=null,turnVersion=null")
    edit('phone.js', "const r=await fetch(location.origin+'/turn/'+scope", """const {gateway,version}=routes.status()
  allow(gateway&&gateway!==location.origin)
  const r=await fetch(gateway+'/turn/'+scope""")
    edit('phone.js', "turn=ticket", "turn=ticket;turnBase=gateway;turnVersion=version")
    edit('phone.js', 'turn&&routes.status().gateway===location.origin',
         'turn&&turnBase===routes.status().gateway&&turnVersion===routes.status().version')
    edit('phone.js', """const token=turn
 turn=''""", """const token=turn,base=turnBase
 turn='';turnBase=null;turnVersion=null""")
    edit('phone.js', "await fetch(location.origin+'/turn/'+scope", "await fetch(base+'/turn/'+scope")
    edit('phone.js', "href='/'+location.search", "href=siteRoot+location.search")
    edit('phone.js', "early.href='/?'", "early.href=siteRoot+'?'")
    edit('phone.js', "copy(location.origin+'/?net='", "copy(siteRoot+'?net='")
    edit('watch.js', 'location.origin+t(', 'siteRoot+t(', 2)
    edit('watch.js', "href='/wallet.html'", "href=siteRoot+'wallet.html'")
    edit('index.html', 'href="/"', 'href="./"', 2)
    edit('wallet.html', 'href="/"', 'href="./"')
    files = {str(p.relative_to(site)): sha256(p.read_bytes()).hexdigest()
             for p in site.rglob('*') if p.is_file()}
    inventory = linked.raw(dict(schema='node-static-test-1', passage=CLIENT, files=files))
    (dest/'STATIC.json').write_bytes(inventory)
    return sha256(inventory).hexdigest()


if __name__ == '__main__':
    print(derive(*map(Path, sys.argv[1:])))
