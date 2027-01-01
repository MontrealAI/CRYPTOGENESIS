"""Run with input = extracted Living-Frontier-v1 and a composed v1 reader."""
from pathlib import Path
import re,json,sys,hashlib
lib,src,dest=map(Path,sys.argv[1:]);root=Path(__file__).resolve().parent
def load(n):return (lib/n).read_bytes()
def local(n):return (root/n).read_text()
def data(n):return json.loads(load(n))
def pack(n):return json.dumps(n,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
def sha(b):return hashlib.sha256(b).hexdigest()
assert sha(load('SHA256SUMS.txt'))=='4dcfc3cbdfddb4860f14c0b4671400ec307b8b9bba4496da4f2149b3c8a7bc0c'
for row in load('SHA256SUMS.txt').decode().splitlines():
 h,name=row.split('  ');assert sha(load(name))==h
s=src.read_text()
def change(a,b):
 global s
 if s.count(a)!=1: raise RuntimeError(a[:64])
 s=s.replace(a,b)
stories={
'measured':'F2 · Recheck the signature limit every month. AGI in July 2027 and ASI in January 2030 are hypotheses on the FAST path. No efficiency gain was admitted from the watch.|F2 · Limite de taille vérifiée chaque mois. Dans le scénario rapide, on suppose l’intelligence générale en juillet 2027 et la superintelligence en janvier 2030. Aucun gain d’efficacité de la veille n’a été retenu.',
'v1':'F0 · Suppose a future format carries the certificate. The original century survives unchanged. This says nothing about deployment readiness.|F0 · On suppose un futur format capable de transmettre le certificat. Le siècle d’origine est préservé. La capacité de déploiement reste à établir.',
'screen':'F1 · A corrected supply date rules out the manufacturing gain. Direct validation wins its trial. No parameter moves from F0.|F1 · Une date d’offre corrigée écarte le gain industriel. La validation directe remporte son essai. Les paramètres de F0 demeurent inchangés.',
'slight':'H1 · Suppose the reported training result transfers to 1% of the task with 1% integration overhead. Both milestones slip a month.|H1 · Supposons un transfert du résultat d’entraînement à 1 % de la tâche avec un surcoût de 1 %. Les deux jalons reculent d’un mois.',
'overlap':'H2 · Assume 50% of work matches the faster training task for 36 months. ASI moves to October 2029. The time saving is hypothetical.|H2 · On suppose que la moitié du travail correspond à la tâche accélérée pendant 36 mois. La superintelligence passe à octobre 2029. Le gain de temps est hypothétique.',
'power':'H3 · Keep H2’s earlier ASI, cut energy by 30% and materials by 15%, then add four months to construction for the first three years. Net falls below F2.|H3 · On conserve la superintelligence hâtive de H2, on réduit l’énergie de 30 % et les matières de 15 %, puis on allonge les chantiers de quatre mois pendant trois ans. Le résultat net tombe sous celui de F2.',
'failure':'H4 · No new format after the first refusal. All subsequent verification stops by assumption.|H4 · Aucune refonte après le premier refus. On suppose alors que toute vérification cesse.',
'lab':'Lab · A fixed trial with 10% overlap and 1% overhead. The assumptions and explicit expenses are in the downloaded run.|Labo · Essai à paramètres fixes avec 10 % de chevauchement et 1 % de surcoût. Les hypothèses et les dépenses figurent dans le dossier téléchargeable.'}
bench=['F2 · FAST / Size check|F2 · Rapide / Taille vérifiée','F0 · Compatible format|F0 · Format compatible','F1 · Evidence review|F1 · Examen des preuves','H1 · 1% overlap|H1 · Transfert à 1 %','H2 · 50% overlap|H2 · Transfert à 50 %','H3 · H2 + physical delays|H3 · H2 + délais matériels','H4 · No redesign|H4 · Aucune refonte','Lab · 10% overlap|Labo · Transfert à 10 %']
rd=load('reader.js').decode().split('const labels=()=>tr(')[1].split(');')[0]
import ast
en,fr=ast.literal_eval('('+rd+')')
pairs=data('data/pairs.json')
names=bench+[a+'|'+b for a,b in zip(en[1:],fr[1:])]
assert len(pairs)==len(names)==36
labels={q['name']:t for q,t in zip(pairs,names)}
framing=root.parent/'framing'
manifest=(framing/'upstream.sha256').read_bytes()
assert sha(manifest)=='0e9e2cf283268df14c866e75a8116f468b334bc6ad347d2b9665135f65f7c799'
supplied={name:h for h,name in (row.split('  ') for row in manifest.decode().splitlines())}
files=(framing/'included.sha256').read_text().splitlines()
assert len(files)==len(set(files))==12
for line in files:
 h,k=line.split('  ')
 name='README.md' if k=='century-guide.txt' else k
 assert supplied[name]==h==sha((framing/k).read_bytes())
framed=[json.loads((framing/'data'/('fast-'+p+'.json')).read_text()) for p in ['framed','single']]
assert [p['full'] for p in framed]==[sha(__import__('gzip').decompress((framing/'data'/(p['name']+'.csv.gz')).read_bytes())) for p in framed]
pairs[1:1]=framed
labels={pairs[0]['name']:labels[pairs[0]['name']],'fast-framed':'H5 · Five frames, grouped|H5 · Cinq trames, avec regroupement','fast-single':'H6 · Five frames, single|H6 · Cinq trames, sans regroupement',**labels}
stories['framed']='H5 · Assume five frames can be used repeatedly at 77 of 115. Up to 64 transactions per block. Storage and verification are charged. Deployment cost and performance remain unknown.|H5 · On suppose que cinq trames peuvent servir à répétition au seuil de 77 sur 115. Au plus 64 transactions par bloc. Le stockage et la vérification sont facturés. Le coût du déploiement et le débit restent inconnus.'
stories['single']='H6 · Same five frames, one transaction per block at 77 of 115. No batching or netting at this threshold. Compare storage and service months below.|H6 · Les mêmes cinq trames, une transaction par bloc au seuil de 77 sur 115. Aucun regroupement ni compensation à ce seuil. Comparez le stockage et les mois de service ci-dessous.'
edition=data('history/editions.json'); snapshot=data('history/snapshot.json')
assert edition['ledger']==snapshot['ledger'] and snapshot['records']==319
d=dict(pairs=pairs,labels=labels,stories=stories,register=data('sources/register.json'),map=data('sources/map.json'),editions=edition,snapshot=snapshot)
assert d['register']['watch']==json.loads((root.parent/'history.json').read_text())[-1]['sha']
js=local('shared.js').replace('@engine@','\n'.join(load(n).decode() for n in ['long.js','review.js','calibrate.js']))
js=js.replace('@five@',(framing/'projection.js').read_text())
leaf=local('leaf.js')
updated=re.sub(r'words=\{fast:.*?\};','words=window.jointAtlas.names;',leaf, count=1)
updated=updated.replace("let chosen='fast',","let chosen=window.jointAtlas.selected,").replace('dataset[chosen].onchain','window.jointAtlas.rows.map(r=>r.onchain)')
updated=updated.replace("picker.onchange=()=>{chosen=picker.value;set()};","picker.onchange=()=>window.jointAtlas.change(picker.value);window.addEventListener('jointScenario',()=>{chosen=window.jointAtlas.selected;picker.value=chosen;set()});")
updated=updated.replace("if(typeof dataset==='undefined'||!dataset)","if(!window.jointAtlas)")
change(leaf,'if(window.jointAtlas){\n'+updated+'\n}')
change('<script type="application/json" id="observations">','<script type="application/json" id="j-params">'+pack(d)+'</script><script>'+js+'</script><script type="application/json" id="observations">')
change('<section class="folio-leaf"',local('shared.html')+'<section class="folio-leaf"')
change('</style>',local('shared.css')+'</style>')
s=s.replace('href="#lab"','href="#shared"')
change('<section id="shared"','<div id="century"></div><section id="shared"')
change('<div id="century" class="f-lab">','<div id="supplement" class="f-lab">')
s=s.replace("E('century')?.focus();$('century').scrollIntoView","$('supplement').scrollIntoView")
change('A faster mind.','A faster mind.')
change('<div class="f-duet">','''<p class="sub" data-t="The public ledger records 319 decisions. The three watches supply 170 dated references. Seven current leads remain under review. The original service indices above and the alternative physical model below start from the same century. Their later totals are separate.|Le registre public contient 319 décisions. Les trois veilles fournissent 170 références datées. Sept pistes actuelles demeurent à l’étude. Les indices de service ci-dessus et le modèle physique présenté plus bas partagent le même premier siècle. Leurs totaux ultérieurs demeurent distincts."></p>
<div class="f-links"><a href="#shared" data-t="Return to the 38 shared paths ↑|Revoir les 38 trajectoires communes ↑"></a><a href="#lab" data-t="Compare 17 physical variants ↓|Comparer 17 variantes physiques ↓"></a></div>
<div class="f-duet">''')
change('One experiment · two horizons|Une expérience · deux horizons','Physical extension · compare with F0 dates|Prolongement physique · dates de F0')
change('FAST · Adopted inputs|Rapide · Paramètres retenus','FAST · Physical reference|Rapide · Référence physique')
change('II  /  A conditional simulation · 12,000 months|II  /  Simulation conditionnelle · 12 000 mois','II  /  Physical extension · 17 paths|II  /  Prolongement physique · 17 trajectoires')
s=s.replace('22 pages ·','24 pages ·')
change('A measured change · Archive delivery','A measured change · Archive delivery')
change('Original study · English PDF','Archived ten-path edition · EN')
change('Étude initiale · PDF en français','Édition initiale à dix scénarios · FR')
change('<a href="Millennium-Live.html" download','<a href="Living-Frontier-v1.zip" download data-t="CENTURY · 36 shared paths, data and code|CENTURY · 36 trajectoires communes, données et code"></a><a href="Millennium-Live.html" download')
dest.write_text(s)
print(dest.name,dest.stat().st_size)
