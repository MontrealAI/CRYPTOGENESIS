"""Assemble an independent TEST viewing origin. Keep the operator outside dist."""
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'standing'))
import assemble


def update(source, old, new):
    if source.count(old) != 1:
        raise ValueError(old)
    return source.replace(old, new)


def build(kit, site, binding):
    if not re.fullmatch('[0-9a-f]{64}', binding):
        raise ValueError('Need the public binding digest')
    if not kit.exists():
        assemble.kit(kit)
    assemble.public(kit, site, binding)
    dist = site/'dist'
    client = dist/'client'
    room = client/'room.js'
    # Every shared URL pins its own session digest. The bare origin discovers
    # only the one-shot pointer, and never shows old rehearsals as live.
    src = room.read_text()
    src = 'let STANDING=null\n' + src[src.index('const hashID='):]
    room.write_text(src)
    watch = client/'watch.js'
    s = watch.read_text()
    s = s[:s.index('const pilotLink=')] + s[s.index('const actions='):]
    s = s[:s.index(' for(const [name,href]')] + s[s.index(" el('verify').onclick"):]
    s = update(s, ' current=route(location.hash)', (HERE/'enter.js').read_text())
    s = update(s, 'historical=room===PILOT', 'historical=false')
    s = update(s, " el('pilot').hidden=!live", " el('pilot').hidden=true")
    s = update(s, " if(current.room===PILOT)line(buttons,'a',t('Full preflight','Essai complet')).href=pilotLink", '')
    s = update(s, '[STANDING,PILOT].includes(x.room)', 'x.room===STANDING')
    s = update(s, '[STANDING,PILOT].includes(current.room)', 'current.room===STANDING')
    s = update(s, "current.root||(historical?PILOT_ROOT:(await jsonRead('/feed/'+room)).entries.at(-1).cid)", "current.root")
    s = update(s, "   const [pointer,f]=await Promise.all([jsonRead('/current'),jsonRead('/feed/'+room)])",
               "   const f=await jsonRead('/feed/'+room)")
    s = update(s, "pointer.room===room&&f.entries.length<=40", "f.entries.length<=40")
    s = update(s, "   lease=f", (HERE/'progress.js').read_text())
    s = update(s, "  if(tx)show(selected)", """  if(tx)show(selected)
  else text('tag',cfg.purpose==='pilot'?t('TEST · PREFLIGHT','TEST · ESSAI'):t('TEST · ROOM','TEST · SALLE'))""")
    s = update(s, "   const l=line(a,'span','#'+e.height+'  '+title(e));line(l,'small',detail(e))", """   const l=line(a,'span','#'+e.height+'  '+title(e));line(l,'small',detail(e))
   line(l,'small',when(e.issued*1000))
   if(!tx){a.target='_blank';a.rel='noopener noreferrer'}""")
    s = update(s, " const cfg=await validateSession(session,room)", """ const cfg=await validateSession(session,room)
 requireStream(cfg.providers.length===1&&cfg.providers[0]===location.origin,'Wrong provider')""")
    watch.write_text(s)
    html = client/'index.html'
    html.write_text(update(html.read_text(), '<article id="proof"', '<div id="progress" role="status" hidden></div><article id="proof"'))
    with (client/'watch.css').open('a') as f:
        f.write('#progress{font-weight:600;color:var(--ink);overflow-wrap:anywhere}#progress small{font-size:.9rem}footer{flex-wrap:wrap}\n')
    phone = client/'phone.js'
    phone.write_text(update(phone.read_text(), ' const lease=await jsonRead', """ const pointer=await jsonRead('/current')
 allow(cfg.purpose==='pilot'||pointer.room===scope)
 const lease=await jsonRead"""))
    sums = {str(p.relative_to(dist)):hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(dist.rglob('*')) if p.is_file()}
    (site/'build.json').write_text(json.dumps(sums,sort_keys=True,indent=2)+'\n')
    print('Window',hashlib.sha256((site/'build.json').read_bytes()).hexdigest())


if __name__ == '__main__':
    build(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
