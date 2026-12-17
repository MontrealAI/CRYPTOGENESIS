"""Check one historic TEST receipt via two disjoint Helia stores. Intercept all browser requests."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from playwright.sync_api import sync_playwright

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'entry'),str(HERE.parent/'route')]
from gate import Gate, SITE
from stage import stage
from check import identity,link,digest,raw

def main(source,pages,static,chromium,tools):
    blocks=json.loads((HERE/'evidence/height13.json').read_bytes())['blocks']
    session=identity(source,blocks)
    room=digest(raw(session))
    payment=blocks[3]
    hosts=['a.invalid','b.invalid']
    base=SITE+'/CRYPTOGENESIS/'
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as pw:
        work=Path(temp)
        archive=work/'public'
        archive.mkdir()
        (archive/'head').write_bytes(raw(dict(root=blocks[7]['root'])))
        for key in source.glob('bafkrei*'):
            (archive/key.name).write_bytes(key.read_bytes())
        for name in ('a','b'):
            out=subprocess.check_output(['node',tools/'pin_history.mjs','pin',work/name,archive])
            print(out.decode().strip())
            link.require(json.loads(out)['objects']==33,'Wrong prefix')
        gate=Gate(work/'db',hosts[0],session,room,Ed25519PrivateKey.generate(),mirrors=hosts[1:])
        gate.initialize(20,1<<20)
        gate.mode('read')
        (work/'trust').write_bytes(gate.trust)
        site=work/'site'
        stage(pages,site,static,work/'trust',gate.pin,room)
        browser=pw.chromium.launch(executable_path=str(chromium),args=['--disable-background-networking'])
        signed=gate.reserve(None,16384,False,True)[1]
        targets=[]
        for index,name in enumerate(('a','b')):
            hits=set()
            misses=[]
            with subprocess.Popen(['node',tools/'read.mjs',work/name],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as child:
                def serve(route):
                    url=route.request.url
                    u=urlsplit(url)
                    if route.request.method!='GET':
                        return route.abort()
                    if url.startswith(base):
                        rel=u.path.removeprefix('/CRYPTOGENESIS/')
                        file=site/(rel+'index.html' if rel.endswith('/') else rel)
                        if file.resolve().is_relative_to(site) and file.is_file():
                            return route.fulfill(path=file)
                    if u.hostname!=hosts[index]:
                        misses.append(u.hostname)
                        return route.abort()
                    if u.path=='/routes.json':
                        body=signed
                    elif u.path.startswith('/ipfs/') and link.CID.fullmatch(u.path[6:]):
                        key=u.path[6:]
                        child.stdin.write(key.encode()+b'\n')
                        child.stdin.flush()
                        size=int.from_bytes(child.stdout.read(4),'big')
                        link.require(0<size<=1048576,'Missing proof')
                        body=child.stdout.read(size)
                        link.require(link.cid(body)==key,'Wrong proof')
                        hits.add(key)
                    else:
                        return route.abort()
                    route.fulfill(body=body,headers={'Access-Control-Allow-Origin':SITE})
                page=browser.new_page(service_workers='block')
                page.context.route('**/*',serve)
                lang=('en','fr')[index]
                url=base+'community/?'+lang+'&net='+gate.pin+'#receipt/'+room+'/'+payment['root']+'/'+payment['txid']
                page.goto(url)
                try:
                    page.wait_for_function("expected=>document.querySelector('#status').textContent===expected",
                            arg=('Verified history','Historique vérifié')[index],timeout=80000)
                    link.require(not page.get_attribute('#join','href') and payment['txid'] in page.inner_text('#proof'),
                                 'Receipt or access mismatch')
                    link.require(payment['root'] in hits and session['pins']['cid'] in hits and
                                 (not index or hosts[0] in misses),'Source bypass')
                    targets.append(hits)
                    print(lang,name,'verified',len(hits),'distinct CIDs, writes disabled')
                finally:
                    page.context.close()
                    child.stdin.close()
                    link.require(child.wait(timeout=15)==0,'Reader exit')
        browser.close()
        link.require(targets[0]==targets[1],'Different proof sets')
        print('PASS identical historical payment',payment['txid'],'first reader stopped before second')

if __name__=='__main__':
    os.umask(0o077)
    main(*(Path(arg).resolve() for arg in sys.argv[1:]))
