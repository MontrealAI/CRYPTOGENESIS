"""Compile a strictly read-only document from the offline replay, removing all live paths."""
from pathlib import Path
import sys
from verify import expect
app=Path(sys.argv[1]).read_text()
def cut(a,b,replacement=""):
    global app
    i=app.index(a)
    app=app[:i]+replacement+app[app.index(b,i):]
cut('<div id="live"', '<section id="proof"')
cut('<button id="save"','</section>')
cut('<details id="admin"','</main>')
cut('async function fresh','function seats')
cut(' text("candidate"', ' if(!state)')
cut(' if(offline||!wallet)return','$("lang").onclick','}\n')
cut('function openDB','async function start')
cut('       for(const url','     })','       throw Error("offline")\n')
cut('   if(!offline){','   for(const b of history.blocks)')
cut('   if(!offline)cfg.relays','   metrics.joinMs')
cut('const configFrom','</script>',"""click("go",()=>start(window.SNAPSHOT.cfg))
draw()
""")
app=app.replace('$("live").hidden=offline','')
app=app.replace(' $("admin").hidden=offline','').replace('Join in browser|Rejoindre dans le navigateur','The continuity proof|La preuve de continuité')
app=app.replace('max-height:190px;overflow:auto','max-height:none')
app=app.replace(' if(!state){text',''' text("network",window.SNAPSHOT.cfg.anchor.cid)
 if(!state){text''')
app=app.replace('<html lang="en">',"""<html lang="en"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'">""")
expect(all(x not in app for x in ["subtle.sign","generateKey","new WebSocket","fetch(","indexedDB"]))
Path(sys.argv[2]).write_text(app)
