"""Build a separately named accessible offline review edition. Frozen files remain read-only."""
from pathlib import Path
import hashlib,sys
here=Path(__file__).resolve().parent
src=here.parent/'base'/'Potential-Observatory-EN-FR.html'
s=src.read_text()
assert len(s)>40000 and s.count('</style>')==1
def change(a,b):
 global s
 assert s.count(a)==1,a
 s=s.replace(a,b)
change('</style>',"""
.split>*{min-width:0}html{scroll-padding:1rem}body{overflow-wrap:anywhere}
select,button,summary,input[type=range]{min-height:44px}
:focus-visible{outline:3px solid #ffdf9e;outline-offset:3px}
label span{flex-wrap:wrap}#view label output{margin-left:auto}
button,select{max-width:100%}table{font-variant-numeric:tabular-nums}
@media(max-width:380px){.panel{padding:12px}nav button{padding:6px;font-size:13px}h1{font-size:35px}}
@media(prefers-reduced-motion:reduce){*{scroll-behavior:auto}}
</style>""")
change("function render(){","function render(){\n document.title=T('Sovereign Ω · Financial choices · TEST','Sovereign Ω · Choix financiers · TEST');")
change('<input data-key=',"""<input aria-label="'+title+'" data-key=""")
change('<select data-key=',"""<select aria-label="'+title+'" data-key=""")
change("$('#out').innerHTML=a;", """$('#out').innerHTML=a;
 if(typeof document.querySelectorAll==='function'){
  $('nav').setAttribute('aria-label',T('Experiments','Expériences'));
  $('#out').setAttribute('aria-live','polite');
  document.querySelectorAll('.scroll').forEach(el=>{if(el.scrollWidth>el.clientWidth){el.tabIndex=0;el.setAttribute('role','region');el.setAttribute('aria-label',T('Scrollable table','Tableau à faire défiler'))}})
  document.querySelectorAll('svg').forEach(el=>el.setAttribute('aria-hidden','true'));
 }""")
change('tab=+d.tab;render()', '''tab=+d.tab;render();document.querySelector('nav button[aria-pressed="true"]')?.focus?.({preventScroll:true})''')
change('state[d.set]=+d.val;render()', '''state[d.set]=+d.val;render();document.querySelector('[data-set="'+d.set+'"][data-val="'+d.val+'"]')?.focus?.({preventScroll:true})''')
out=here/'Successor-Observatory-EN-FR.html'
if '--write' in sys.argv:out.write_text(s)
assert out.read_text()==s
print(out.name,hashlib.sha256(out.read_bytes()).hexdigest())
