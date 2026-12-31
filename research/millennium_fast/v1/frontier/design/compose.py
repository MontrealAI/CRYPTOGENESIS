"""Build the single 17-path atlas and its CENTURY view from checked monthly exports."""
import json,sys,hashlib,gzip,csv,base64,re
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parent
def load(name):return json.loads((root/name).read_text())
def pack(item):return json.dumps(item,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
src,trace,dest=map(Path,sys.argv[1:])
b=src.read_bytes()
assert hashlib.sha256(b).hexdigest()=='7c9ccd1daab81194c6de165e71738af1b93e4376085cbc57e5fa4d495e04669c'
page=b.decode()
def edit(old,new):
 global page
 if page.count(old)!=1:raise ValueError((old[:70],page.count(old)))
 page=page.replace(old,new)
def read(name):return (here/name).read_text()
def inline(name):return 'data:image/webp;base64,'+base64.b64encode((root/'art'/(name+'.webp')).read_bytes()).decode()
old=page.split('id="data">')[1].split('</script>')[0]
ids,paths=json.loads(gzip.decompress(base64.b64decode(old)))
def encode(items):
 prev=0
 pairs=[]
 for v in items:
  d=v-prev if v!=None else None
  prev=v or 0
  if pairs and pairs[-1][0]==d:pairs[-1][1]+=1
  else:pairs.append([d,1])
 return [d if n==1 else [d,n] for d,n in pairs]
r=load('engine/results.json')
peer=load('context/peer.json')
extra=[*r['stress'],peer]
for x in extra:
 name=x['id']
 f=trace/(name+'-millennium.csv.gz')
 assert hashlib.sha256(gzip.decompress(f.read_bytes())).hexdigest()==x['millennium']['sha256']
 with gzip.open(f,'rt') as z:rows=list(csv.DictReader(z))
 assert len(rows)==12000
 s={}
 for col in paths['fast']:
  if col=='events':s[col]={v['t']:v['event'] for v in rows if v['event']};continue
  if col=='reason':
   for v in rows:
    if v[col] not in ids:ids.append(v[col])
   vs=[ids.index(v[col]) for v in rows]
  else:vs=[int(v[col]) if v[col] else None for v in rows]
  assert all(n==None or abs(n)<2**53 for n in vs)
  s[col]=encode(vs)
 paths['study-'+name]=s
assert len(paths)==17
compressed=gzip.compress(json.dumps([ids,paths],separators=(',',':')).encode(),compresslevel=6,mtime=0)
edit(old,base64.b64encode(compressed).decode())
edit('Range of 12 paths|Étendue des 12 scénarios','Range of 17 paths|Étendue des 17 scénarios')
edit('the twelve scenarios','all seventeen scenarios')
edit('les douze scénarios','les dix-sept scénarios')
edit("key==='monthly'&&v('q')>=77","(key==='monthly'||key==='study-earlier-monthly')&&v('q')>=77")
names=load('design/labels.json')
for x in extra:
 k='study-'+x['id']
 edit('const naming={','const naming={'+pack(k)+':'+pack(names[x['id']][0])+',')
 edit('const desc={','const desc={'+pack(k)+':'+pack(names[x['id']][1])+',')
# Keep FAST as the first option.
edit('const naming={','const naming={fast:"Fast takeoff|Décollage rapide",')
edit("fast:'Fast takeoff|Décollage rapide',","")
edit('<a href="#library" data-t=', '<a href="#frontier" data-t="Observatory|Observatoire"></a><a href="#library" data-t=')
edit('<a href="#proof" data-t="Start at block 8|Voir le bloc 8">','<a href="#frontier" data-t="Living Observatory ↓|Observatoire vivant ↓">')
edit('<section class="section lab" id="lab">',read('leaf.html')+read('observatory.html')+'<section class="section lab" id="lab">')
edit('</style>',read('leaf.css')+read('observatory.css')+'</style>')
d=dict(tests=[r['live'],peer,*r['stress'],*r['frames']],base=r['baseline'],history=load('history.json'),notes=load('observations.json'),experiments=names,delivery=load('replays/results.json'),audit=load('context/checked.json'),ml=load('context/sources.json'),release=load('guard/release.json'))
for x in d['tests']:
 assert x['identity']['century']==x['identity']['millenniumPrefix']
 for end in ['century','millennium']:
  for k,v in d['audit']['results'][x['id']][end+'Delta'].items():assert v==x[end][k]-d['base'][end][k]
d['defaultHead']='1ad98778e4d71273cca4326973a819b797deda6f92a8d7cbceead2e8fb3c8a47'
assert d['history'][-1]['digest']==d['defaultHead']
edit('</body>', '<script type="application/json" id="observations">'+pack(d)+'</script><script>'+read('observatory.js')+'\n'+read('leaf.js')+'</script></body>')
edit('href="Millennium-12.html"', 'href="Millennium-Live.html"')
edit('<a href="Millennium-EN.pdf"', '''<a href="Frontier-EN.pdf" lang="en">Living Frontier · English PDF</a><a href="Frontier-FR.pdf" lang="fr-CA">Observatoire vivant · PDF en français</a>
<a href="Millennium-Frontier.zip" download data-t="Living calibration, new runs and artwork · ZIP|Étalonnage, nouvelles simulations et illustrations · ZIP"></a>
<a href="Millennium-EN.pdf"''')
# Replacing illustrations does not touch encoded observations.
matches=re.findall(r'data:image/[a-z]+;base64,[a-zA-Z0-9/+=]+',page)
print('illustrations',len(matches),[len(m) for m in matches])
for m,key2 in zip(matches,['keepsake','evidence','transit','orreries']):
 edit(m,inline(key2))
edit('A single drop on a violet leaf reflects an entire city|Une ville entière se reflète dans une goutte sur une feuille violette','A single ginkgo leaf preserved in violet glass|Une feuille de ginkgo préservée dans du verre violet')
edit('A high port above the lighted cities of a planet|Un port orbital surplombe les villes illuminées de la planète','A luminous railway connects the valley and its gardens|Un chemin de fer lumineux relie la vallée et ses jardins')
edit('Solar collectors seen from an orbital garden|Des capteurs solaires vus d’un jardin orbital','An imagined orbital habitat in the form of a ginkgo leaf|Un habitat orbital imaginaire en forme de feuille de ginkgo')
edit('<header class="hero" id="open">','<header class="hero" id="open"><span class="sr-fl" role="img" data-alt="A pearl automaton balances a city growing on one golden leaf.|Un automate de nacre tient en équilibre une ville qui pousse sur une feuille d’or."></span>')
edit('MILLENNIUM Ω × FAST TAKEOFF Ω · 2027 — 3027','MILLENNIUM Ω × FAST TAKEOFF Ω · FRONTIER Ω ALPHA')
edit('<a href="Frontier-EN.pdf" lang="en">Living Frontier · English PDF', '<a href="Millennium-Live-EN.pdf" lang="en">Illustrated study + Observatory · 22 pages · EN</a><a href="Millennium-Live-FR.pdf" lang="fr-CA">Étude illustrée et Observatoire · 22 pages · FR</a><a href="Frontier-EN.pdf" lang="en">Living Frontier · English PDF')
edit('<a href="#proof" data-t="The receipt|Le reçu"></a>','<a href="#proof" data-t="The receipt|Le reçu"></a><a href="#ginkgo" data-t="The leaf|La feuille"></a>')
edit('The collection link points to the outer archive.','The atlas combines the original study, the size test and the calibration supplement.')
edit('Le lien principal vise l’archive complète.','L’atlas réunit l’étude initiale, l’essai de taille et le supplément d’étalonnage.')
dest.write_bytes(page.encode())
print(len(page.encode()),'bytes')
