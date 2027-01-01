"""Generate the keyless observer and its portable delivery from exact local inputs."""
from base64 import b64encode
import json
from pathlib import Path
from test_y_portal import snapshot, canonical, digest, archive, HISTORY, HISTORY_PIN
from test_y_wallet import csp
SOURCE='docs/node-internet/'
def core(root,read):
    packed,table,net=snapshot(root,read)
    frame=[]
    pos=0
    for _,at,n,_ in table:
        frame.append([pos,b64encode(packed[pos:at]).decode()])
        pos=at+n
    frame.append([pos,b64encode(packed[pos:]).decode()])
    last=net['receipts'][-1]
    pin=dict(files=table,bytes=len(packed),sha256=HISTORY_PIN,chain=net['chain_id'],root=last['state_root'],tip=last['block'])
    proof=read(root,'docs/test-y/proof.js')
    if digest(proof)!='bd104f2def8e4b4683b66e220ceded2b6504244cc802e179f2ea20965d370bf7':
        raise ValueError('unreviewed history verifier')
    shared=b"'use strict';\nconst pin="+canonical(pin)+b',zipFrame='+canonical(frame)+b';\n'+proof+b'\n;\n'+read(root,'docs/node/check.js')+b'\n'+read(root,SOURCE+'transport.js')
    return shared,packed,net
NATIVE='Omega-Native-Follower-TEST.zip'
DESKTOP='Internet-Node.zip'
CLI='Internet-Headless.zip'
OFFLINE='Internet-Offline.html'
REPORTS=('Internet-EN.pdf','Internet-FR.pdf','Internet-Founder.pdf','register.json')
ART=('keeper.webp','mountain.webp')
FILES=(*ART,*REPORTS,NATIVE,DESKTOP,CLI,OFFLINE,'index.html','fr.html','SHA256SUMS','provenance.json','sbom.json')
def publish(root,read):
    from html import escape
    from zipfile import ZipFile
    from io import BytesIO
    seen={}
    def source(root,name):
        raw=read(root,name)
        seen[name]=digest(raw)
        return raw
    def get(n):return source(root,SOURCE+n)
    shared,packed,net=core(root,source)
    worker=shared+b'\n'+get('worker.js')
    cli=shared+b'\n'+get('run.js')
    native=get(NATIVE)
    if digest(native)!='561241860ae9cdd6c35a8a76d51d7af1466a9b9a56ec9703c93d6085614a63dd':raise ValueError('native package changed')
    notices=source(root,'docs/test-y/proof-notices.txt')
    sbom={'bomFormat':'CycloneDX','specVersion':'1.5','version':1,'components':[
        {'type':'library','name':n,'version':v,'licenses':[{'license':{'id':'MIT'}}]}
        for n,v in [('@noble/curves','2.4.0'),('@noble/hashes','2.4.0'),('@noble/post-quantum','0.7.1'),('@scure/bip39','2.4.0')]]}
    sbom['components']+=[{'type':'application','name':'Omega-Native-Follower-TEST','version':'8.8.8-test.1','hashes':[{'alg':'SHA-256','content':digest(native)}]},
        *[{'type':'library','name':n,'scope':'optional'} for n in ('Python 3.12','OpenSSL >=3.5','SQLite','cryptography >=42','libsodium','Node.js 24')]]
    assets={n:get(n) for n in ART}
    assets[NATIVE]=native
    assets['sbom.json']=canonical(sbom)+b'\n'
    shared_files={'Internet.cjs':cli,'START.md':get('START.md'),'proof-notices.txt':notices,'sbom.json':assets['sbom.json'],'Containerfile':get('Containerfile')}
    def pack(x):return archive({**x,'SHA256SUMS':checksums(x)})
    def checksums(x):return ''.join(digest(x[n])+'  '+n+'\n' for n in sorted(x)).encode()
    assets[CLI]=pack(shared_files)
    def page(mode,fr=False,links=None):
        imgs=[n if mode=='web' else 'data:image/webp;base64,'+b64encode(assets[n]).decode() for n in ART]
        config={'art':imgs,'fr':fr,'mode':mode,'bytes':len(packed),'genesis':net['genesis_sha256'],'id':net['receipts'][12]['id'],'downloads':links}
        offline='' if mode=='web' else b64encode(packed).decode()
        script=('const edition='+canonical(config).decode()+';const snapshot="'+offline+'";const verifier='+json.dumps(worker.decode())+';\n'+get('studio.js').decode())
        css=get('studio.css').decode()
        if '</script' in script.lower() or '</style' in css.lower() or '\r' in css+script: raise ValueError('delimiter')
        img="'self'" if mode=='web' else 'data:'
        connect=("'self' " if mode in ('local','web') else '')+'https://montrealai.github.io https://raw.githubusercontent.com'
        policy=("default-src 'none';base-uri 'none';object-src 'none';form-action 'none';worker-src blob:;img-src "+img+";style-src "+csp(css)+";script-src "+csp(script)+";connect-src "+connect)
        title='SOVEREIGN Ω NODE · '+('Édition Internet' if fr else 'Internet edition')
        summary='Vérifiez 31 pièces et 180 signatures. Retrouvez votre reçu TEST-Y sans renvoyer le paiement.' if fr else 'Check 31 records and 180 signatures. Recover your TEST-Y receipt without sending another payment.'
        meta='<meta name="description" content="'+summary+'">'
        if mode=='web':
            meta+='<meta property="og:image" content="https://montrealai.github.io/CRYPTOGENESIS/node-internet/keeper.webp"><meta name="twitter:card" content="summary_large_image"><meta property="og:title" content="'+title+'"><meta property="og:description" content="'+summary+'">'
        return ('<!doctype html><html lang="'+('fr-CA' if fr else 'en')+'"><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="'+policy+'"><meta name="referrer" content="no-referrer"><meta name="viewport" content="width=device-width,initial-scale=1">'+meta+'<title>'+title+'</title><style>'+css+'</style></head><body><div id="app">Enable JavaScript in a trusted browser. Activez JavaScript dans un navigateur de confiance.</div><details style-placeholder><summary>Licences · Notices</summary><pre>'+escape(notices.decode())+'</pre></details><script>'+script+'</script></body></html>').replace(' style-placeholder',' class="legal"').encode()
    assets[OFFLINE]=page('offline')
    assets[DESKTOP]=pack({'NODE.html':assets[OFFLINE],'Console.html':page('local'),NATIVE:native,**shared_files,**{n:get(n) for n in ('Install.py','Control.py','Watch.py')}})
    assets.update({n:get(n) for n in REPORTS})
    assets['provenance.json']=canonical({'original_candidate':'5be394da7b08ed262bf2d381026842e3790b1ccb','integrated_main':'8a623e57187ed3c087a936c7b879458dae6fcaf7','signed':False,'history':HISTORY_PIN,'build':'python3 -B scripts/internet_edition.py NEW_DIRECTORY','builder_sha256':digest(source(root,'scripts/internet_edition.py')),'inputs':{**seen,**{n:digest(read(root,n)) for n in ('scripts/test_y_portal.py','scripts/test_y_wallet.py')}},'outputs':{k:digest(v) for k,v in assets.items()}})+b'\n'
    links=[[k,len(assets[k]),digest(assets[k])] for k in (DESKTOP,NATIVE,CLI,OFFLINE,*REPORTS,'sbom.json','provenance.json')]
    for name in ('index.html','fr.html'):assets[name]=page('web',name=='fr.html',links)
    assets['SHA256SUMS']=checksums(assets)
    if set(assets)!=set(FILES):raise ValueError('inventory')
    return assets

if __name__=='__main__':
    import sys
    dest=Path(sys.argv[1])
    result=publish(Path(__file__).resolve().parents[1],lambda p,n:(p/n).read_bytes())
    dest.mkdir()
    for n,b in result.items():(dest/n).write_bytes(b)
