"""Build the retired TEST reader from independently verified, keyless public records."""
import json
import lzma
import sys
from pathlib import Path
from hashlib import sha256

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / 'window')]
from recover import verify, LIMIT
from window.build import build, update

ROOM = 'de26b7c66b902a963454ce3c52a9e0f5dfd4debaa57a2829bc28e322209221a8'
LAST = 'bafkreihbr2knjdmplkm4pp75wv7jmjweci4hshs5pob4ds66faejsgieai'


def recover():
    report=json.loads((HERE/'evidence/room5.json').read_bytes())
    with lzma.open(HERE/'evidence/room5.json.xz') as f:
        payload=f.read(LIMIT+1)
    if len(payload)>LIMIT or not __debug__:
        raise ValueError('Size or interpreter')
    proof=json.loads(payload)
    if report['room']!=ROOM or report['height']!=5 or report['events'][-1]['root']!=LAST:
        raise ValueError('Unrecognized history')
    blocks=verify(proof['session'], proof['blocks'], report)
    return proof['session'], blocks


def package(kit, site):
    session, blocks = recover()
    if json.loads(session)['source']!='e555d866a85fbebf918fcf0761ec62bbf0dba388':
        raise ValueError('Profile pin')
    manifest=json.loads((HERE.parent/'window/evidence/kit.json').read_bytes())
    if manifest!={str(p.relative_to(kit)):sha256(p.read_bytes()).hexdigest()
                 for p in kit.rglob('*') if p.is_file()}:
        raise ValueError('Reader kit mismatch')
    build(kit,site,'0'*64)
    dist=site/'dist'
    client=dist/'client'
    # Preserve the preflight and the existing API, remove the entire write surface.
    server=dist/'server/index.js'
    source=server.read_text()
    server.write_text(source[source.index('const id='):source.index('const hash=')]+
                      source[source.index('const headers='):source.index(" if(req.method!=='POST'")]+
                      " return no(405)\n }catch{return no(503)}\n}}\n")
    for name in ['phone.js','phone.css','wallet.html']:
        (client/name).unlink()
    retained=client/'certified'
    retained.mkdir()
    (retained/(ROOM+'.json')).write_text(session)
    for key,value in blocks.items():
        (retained/(key+'.json')).write_bytes(value)
    stream=client/'stream.js'
    s=stream.read_text()
    s=update(s,'async function blockText(base,cid,stats){',"""async function blockText(base,cid,stats){
 try{return await readCID(base,cid,stats,false)}
 catch{return readCID(base,cid,stats,true)}
}
async function readCID(base,cid,stats,alternate){""")
    s=update(s,"endpoint(base)+'/ipfs/'+cid+'?format=raw'",
             "alternate?'/certified/'+cid+'.json':endpoint(base)+'/ipfs/'+cid+'?format=raw'")
    stream.write_text(s)
    watch=client/'watch.js'
    s=watch.read_text()
    s=update(s,"function disable(){","function disable(){\n if(!el('join'))return")
    s=s[:s.index('function renderStatus()')]+s[s.index('function stamp('):]
    s=s[:s.index(' if(!current.room)')]+f"""
 if(!current.room)current={{room:'{ROOM}'}}
 STANDING=current.room
 el('watch').href=el('brand').href=base+'#room/'+STANDING
 const {{room,tx}}=current,live=false
 disable()
 el('join').remove()
 text('watch',t('History','Historique'))
 text('tag',t('TEST · READ ONLY','TEST · LECTURE SEULE'))
 text('heading',t('Certified history','Historique certifié'))
 text('info',t('Signing ended. This history is read-only. You can verify and save receipts. Never resend pending payments.',
  'La signature a pris fin. Cet historique est en lecture seule. Vous pouvez vérifier et enregistrer vos reçus. Ne renvoyez aucun paiement en attente.'))
 const response=await fetch(room==='{ROOM}'?'/certified/'+room+'.json':'/session/'+room,{{cache:'no-store',credentials:'omit',redirect:'error',signal:AbortSignal.timeout(15000)}})
"""+s[s.index(" requireStream(response.ok,'Unavailable')"):]
    s=s[:s.index("  else text('tag',cfg.purpose")]+s[s.index("  const rows=[]"):]
    s=s[:s.index(' if(!live){\n  try{')]+f"""
 try{{
  const root=current.root||(room==='{ROOM}'?'{LAST}':(await jsonRead('/feed/'+room)).entries.at(-1).cid)
  await check(root)
  status(t('Verified history','Historique vérifié'),true)
 }}finally{{release()}}
}}
"""+s[s.index('\ninit()'):]
    s=update(s,"cfg.providers[0]===location.origin",f"(room==='{ROOM}'||cfg.providers[0]===location.origin)")
    watch.write_text(s)
    html=client/'index.html'
    html.write_text(html.read_text().replace('Watch live','History').replace('Join with a wallet',''))
    sums={str(p.relative_to(dist)):sha256(p.read_bytes()).hexdigest()
          for p in sorted(dist.rglob('*')) if p.is_file()}
    (site/'build.json').write_text(json.dumps(sums,sort_keys=True,indent=2)+'\n')
    print('Read-only',len(blocks),sha256((site/'build.json').read_bytes()).hexdigest())


if __name__=='__main__':
    if len(sys.argv)==1:
        print('Verified objects',len(recover()[1]))
    else:
        package(*map(Path,sys.argv[1:]))
