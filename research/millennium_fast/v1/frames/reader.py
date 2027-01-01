"""Build a portable, bilingual 12-path reader without changing the 10-path edition."""
from pathlib import Path
import json,base64,csv,gzip,sys,hashlib
src,d,output=map(Path,sys.argv[1:])
raw=(src/'Millennium-Omega.html').read_bytes()
assert hashlib.sha256(raw).hexdigest()==json.loads(Path(__file__).with_name('pins.json').read_text())['kit/Millennium-Omega.html']
page=raw.decode()
def edit(a,b):
 global page
 if page.count(a)!=1: raise ValueError((a[:38],page.count(a)))
 page=page.replace(a,b)
data=page.split('id="data">')[1].split('</script>')[0]
ids,paths=json.loads(gzip.decompress(base64.b64decode(data)))
def encode(vs):
 current=0; pairs=[]
 for v in vs:
  delta=v-current if v is not None else None
  current=v or 0
  if pairs and delta==pairs[-1][0]:pairs[-1][1]+=1
  else:pairs.append([delta,1])
 return [d if k==1 else [d,k] for d,k in pairs]
for key in ['monthly','persistent']:
 with gzip.open(d/key/'fast.csv.gz','rt') as f:rows=list(csv.DictReader(f))
 assert len(rows)==12000
 series={}
 for col in paths['fast']:
  if col=='events':series[col]={r['t']:r['event'] for r in rows if r['event']};continue
  if col=='reason':
   for r in rows:
    if r[col] not in ids:ids.append(r[col])
   values=[ids.index(r[col]) for r in rows]
  else:values=[int(r[col]) if r[col] else None for r in rows]
  assert all(v is None or abs(v)<2**53 for v in values)
  series[col]=encode(values)
 paths[key]=series
edit(data,base64.b64encode(gzip.compress(json.dumps([ids,paths],separators=(',',':')).encode(),compresslevel=6,mtime=0)).decode())
edit("fast:'Fast takeoff|Décollage rapide',","""fast:'Fast takeoff|Décollage rapide',monthly:'FAST · Check the size each month|Rapide · Taille vérifiée chaque mois',persistent:'FAST · No redesign|Rapide · Aucune refonte',""")
edit("const desc={","""const desc={
 monthly:'FAST with the current size limit. Both channels require the same service. A smaller eligible committee can reopen it.|Décollage rapide avec la limite actuelle. Les deux voies dépendent du même service. Un comité admissible plus petit peut le rétablir.',
 persistent:'After the first oversized signature map, service stays closed by assumption. No funded redesign arrives.|Dès le premier dépassement, le service demeure fermé par hypothèse. Aucune refonte financée ne voit le jour.',""")
edit("Capability must still be funded, built and tested.","A compatible future certificate format is assumed. Each capability still needs funding and testing.")
edit("Chaque capacité doit être financée, mise en service et éprouvée.","On suppose un format de certificat compatible. Chaque capacité exige encore du financement et des essais.")
edit("Range of 10 paths|Étendue des 10 scénarios","Range of 12 paths|Étendue des 12 scénarios")
edit('the ten scenarios','the twelve scenarios')
edit('les dix scénarios','les douze scénarios')
edit("36:'2030',480","36:'2030',107:'12 · 2035',480")
edit(" const e=(d.events",""" const wire=(key==='monthly'&&v('q')>=77)||(key==='persistent'&&t>=107);
 if(wire)put('constraint',state+' · '+tr('Limit / Signature encoding|Contrainte / Encodage des signatures'));
 const e=(d.events""")
edit("put('story',e||","put('story',(wire?tr('The current format blocks verification. No work is accepted on either route.|Le format actuel empêche la vérification. Aucune prestation n’est acceptée, quelle que soit la voie choisie.'):e)||")
edit('<div id="status"', '''<aside class="frame-study" aria-labelledby="study-title"><div class="k" data-t="New test   /   December 2035|Nouvel essai   /   Décembre 2035"></div><h3 id="study-title" data-t="Can 474 bytes stop an economy?|474 octets peuvent-ils paralyser une économie?"></h3>
<p data-t="The 77 required signatures alone took 2,097,626 bytes in a separate TEST. The encoder stops at 2,097,152. FAST assumes a future format that fits. Keep today’s limit and both sales channels lose their shared verification service whenever the signatures exceed it.|Dans un essai TEST distinct, les 77 signatures requises occupent à elles seules 2 097 626 octets. La limite est de 2 097 152. Le scénario rapide suppose un futur format compatible. Avec la limite actuelle, les deux voies de vente perdent leur service commun de vérification dès que les signatures la dépassent."></p>
<div class="wire-totals"><div><strong data-t="11,990|11 990"></strong><span data-t="months of service · FAST|mois de service · scénario rapide"></span></div><div><strong data-t="2,083|2 083"></strong><span data-t="monthly size check|contrôle mensuel"></span></div><div><strong>107</strong><span data-t="no redesign after refusal|sans refonte après le refus"></span></div></div>
<p class="note" data-t="The monthly rule cuts cumulative net by 99.82% in this model. Service can resume as demand falls and the eligible committee shrinks. The rule keeps the required quorum. Passing a size check alone cannot qualify a full block.|Dans ce modèle, le contrôle mensuel réduit le résultat net cumulé de 99,82 %. Le service peut reprendre quand la baisse de la demande permet de former un comité admissible plus petit. Le quorum requis demeure intact. Le respect de la limite ne suffit pas à qualifier un bloc complet."></p>
<button class="pill" id="wire-go" data-t="Compare the first refusal ↓|Comparer le premier refus ↓"></button> <a class="wire-link" href="https://github.com/MontrealAI/CRYPTOGENESIS/blob/2af566cc87ff84e1c6da6277ca7d4a9d0d625882/research/century_fast/v1/Verification.md" data-t="See the measurement ↗|Consulter la mesure ↗"></a></aside>
<div id="status"''')
edit("</style>", """.frame-study{margin:2.2rem 0 2.7rem;border-left:2px solid #edbf79;padding:clamp(18px,3vw,38px);background:linear-gradient(110deg,#332439,#191624);border-radius:0 1rem 1rem 0;color:#f3eadf}.frame-study h3{margin:.65em 0 .45em}.frame-study p{max-width:80ch;margin:.95em 0;line-height:1.55}.frame-study .note{color:#d7cce0}.wire-totals{display:flex;flex-wrap:wrap;gap:1rem;margin:1.6rem 0}.wire-totals div{flex:1 0 11rem}.wire-totals strong{font:400 2.75rem/1.15 Display,serif;color:#f7ce8a;display:block}.wire-totals span{font-size:.88rem}.wire-link{display:inline-block;color:#f8d899;text-decoration:underline;margin:1em .5em;font-size:.93rem}.frame-study .pill{white-space:normal;height:auto;min-height:44px;text-align:left;padding:12px 17px}</style>""")
edit("$('loss').onclick=", """$('wire-go').onclick=()=>{key='monthly';compare='fast';metric='onchain';t=107;span=120;translate();$('scenario').focus({preventScroll:true});$('status').nextElementSibling.scrollIntoView({block:'start'})};
$('loss').onclick=""")
edit('href="Millennium-Omega.html"','href="Millennium-12.html"')
edit('All files, data and replay kit · ZIP|Dossier complet, données et outils de rejeu · ZIP','Original ten paths and verification kit · ZIP|Dix scénarios initiaux et outils de vérification · ZIP')
edit('<a href="Audit-EN-FR.md"', '''<a href="Millennium-Frames.zip" download data-t="Signature limits · 20 additional runs, code and checks|Limite de taille · 20 simulations supplémentaires, code et vérifications"></a><a href="Audit-EN-FR.md"''')
edit('>Illustrated report · English PDF','>Original study · English PDF')
edit('>Rapport illustré · PDF en français','>Étude initiale · PDF en français')
edit('if(location.protocol===\'file:\'){\n for(const [name,path] of [[\'proof.zip\',\'native/proof.zip\'],[\'summary.csv\',\'research/data/summary.csv\']]){\n  document.querySelector(\'a[href="\'+name+\'"]\').setAttribute(\'href\',path);\n }\n}',"""if(location.protocol==='file:'){
 const folder=location.pathname.split('/').at(-2);
 if(['frames-kit','frontier','frontier-kit'].includes(folder)){
  const sibling={'proof.zip':'native/proof.zip','summary.csv':'research/data/summary.csv',
    'Millennium-EN.pdf':'Millennium-EN.pdf','Millennium-FR.pdf':'Millennium-FR.pdf','Audit-EN-FR.md':'Audit-EN-FR.md'};
  const kits=['Millennium-v1.zip','Millennium-Frames.zip','Millennium-Frontier.zip','Living-Frontier-v1.zip'];
  for(const link of document.querySelectorAll('a[href]')){
   const name=link.getAttribute('href');
   if(Object.hasOwn(sibling,name))link.setAttribute('href','../v1/'+sibling[name]);
   else if(kits.includes(name))link.setAttribute('href','../'+name);
  }
 }
}""")
output.write_text(page)
print('bytes',output.stat().st_size)
