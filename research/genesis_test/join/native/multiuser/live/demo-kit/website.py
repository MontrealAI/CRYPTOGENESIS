"""Only transport and offline routing differ from the qualified wallet."""
def website(site,room,last):
    def edit(name,*changes):
        f=site/name
        s=f.read_text()
        for before,after in changes:
            if before not in s: raise ValueError(before)
            s=s.replace(before,after)
        f.write_text(s)
    (site/'config.js').write_text("const BACKEND='https://localhost:8765'\n")
    (site/'route.js').write_text("""
const archiveRoom='"""+room+"""'
const sample=location.hash.startsWith('#receipt/'+archiveRoom+'/')
const api=sample?location.origin:BACKEND
if(new URL(BACKEND).origin!==BACKEND||!BACKEND.startsWith('https://'))throw Error('HTTPS origin required')
""")
    for name in ['index.html','wallet.html']:
        edit(name,('<head>','<head><script src="config.js"></script><script src="route.js"></script>'))
    edit('index.html',('<p id="info">','<p><a href="?en#receipt/'+room+'/'+last['root']+'/'+last['tx']+'" id="sample">Read-only · Verify sample #13 / Lecture seule · Vérifier le reçu nº 13</a></p><p id="info">'))
    edit('network.js',("fetch(path,","fetch(api+path,"),("fetch('/submit/","fetch(api+'/submit/"))
    edit('room.js',("fetch('/ipfs/","fetch(api+'/ipfs/"))
    edit('phone.js',("fetch('/session/","fetch(api+'/session/"),('===location.origin','===api'))
    edit('watch.js',("fetch('/session/","fetch(api+'/session/"),("blockText(location.origin,","blockText(api,"),
         ("cfg.providers[0]===location.origin","cfg.providers[0]===(sample?'https://localhost:8765':api)"),
         ('cfg.providers=[location.origin]','cfg.providers=[api]'),
         ('current=route(location.hash)',"""current=route(location.hash)
 el('sample').href=el('sample').href.replace('?en',t('?en','?fr'))
 if(!current.room){
  try{const saved=localStorage.getItem('room:'+api);if(hashID(saved))STANDING=saved}catch{}
 }"""),
         ('STANDING=current.room',"""STANDING=current.room
 if(!current.tx){try{localStorage.setItem('room:'+api,STANDING)}catch{}}"""),
         ("el('pilot').hidden=true","if(sample)el('watch').href=el('brand').href=base\n el('pilot').hidden=true"),
         ("const response=await fetch(api+'/session/'","if(!tx)status(paused)\n const response=await fetch(api+'/session/'"))
    # The bundled relay owns /session and /ipfs. Never ask the live room
    # for the historical sample, including on the default shared origin.
    archive=site/'archive'
    archive.mkdir()
    for folder in ('session','ipfs'):
        (site/folder).rename(archive/folder)
    edit('watch.js',("fetch(api+'/session/'","fetch(api+(sample?'/archive/session/':'/session/')"))
    edit('stream.js',("endpoint(base)+'/ipfs/'","endpoint(base)+(sample?'/archive/ipfs/':'/ipfs/')"))
    # Expose only the verification stage. Keep every signature and freshness check.
    for before,stage in [
        ("const candidate=(await jsonRead('/current')).room",'discovery'),
        ("const response=await fetch(api+(sample?",'session'),
        ("const cfg=await validateSession(session,room)",'anchor'),
        ("const f=await jsonRead('/feed/'+room)",'feed'),
        ("await check(f.entries.at(-1).cid,f)",'history'),
        ("deadline=1000*await w('renew_room'",'renewal'),
        ("lease=f\n",'health')]:
        edit('watch.js',(before,"document.documentElement.dataset.joinCheck='"+stage+"';"+before))
