"""FRONTIER • reproducible EN and fr-CA print edition. Python 3.10+, ReportLab.
Usage: python3 -IB report.py [directory-with-v1-design-fonts]
"""
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor, linearlyInterpolatedColor
import sys, csv, json, math, re, os
P=Path(__file__).resolve().parent
fonts=Path(sys.argv[1]) if len(sys.argv)>1 else P/'fonts'
for label,name in zip('RIBS',['CormorantGaramond_400Regular','CormorantGaramond_400Regular_Italic','DMSans_700Bold','DMSans_400Regular']):
    fm.registerFont(TTFont(label,str(fonts/(name+'.ttf'))))
def get(name):return json.loads((P.parent/name).read_bytes())
E=get('engine/results.json')
A=get('context/checked.json')
V=get('replays/results.json')
watch=get('history.json')
assert len(watch)==7 and watch[-1]['observed']=='2026-12-31T06:59:34Z'
assert len(set(watch[-1]['streams']['possible-now'])-set(watch[-2]['streams']['possible-now']))==2
assert [len(watch[-1]['streams'][s]) for s in ('living-possibility-watch','possible-now','verified-invention-watch')]==[4,3,0]

F=E['baseline']
T={r['id']:r for r in [F,*E['frames'],*E['stress']]}
X=A['results']['xeon-offline-transfer']
Y=A['results']['xeon-current-peer']
with (P.parent/'context/benchmark.csv').open() as handle:
    B={(r['submitter'],r['version'],r['mode']):float(r['tokens_per_second']) for r in csv.DictReader(handle)}
assert not E['live']['changes'] and E['live']['millennium']==F['millennium']
assert A['traces']==9 and A['months']==108000
W,H=600,833
L,R=44,556
night='#15111f'; iv='#fcf9f2'; ash='#514859'; lil='#bca3ee'; grape='#644287'; am='#a480da'; honey='#edbd7e'; brass='#89561c'; pale='#e6ddcf'
al='https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/'
cg='https://github.com/MontrealAI/CRYPTOGENESIS/'
URL={
'watch':'https://montrealai.github.io/AGI-Alpha-Invention-Flywheel-Lab/frontier-omega-alpha/index.html',
'prusa':al+'commit/abc79ae1c30bb8cac7b10422159d0325196f1d23',
'qwen':al+'commit/b416a488b9bd803c8c8835c8871d751dd1830a0a',
'pages':al+'tree/ee2d08580578eef0b6042d8393e8376df99952f6/docs/research/frontier-omega-alpha/research-cases/stellar-horizons',
'repair':al+'tree/f14ddc4d0110e916ee79e786d70c0ee05dba3597/research/productive_economy/v1',
'testy':cg+'tree/e182f87cda44834c68e74d972fd1a9135703f575/docs/test-y/ledger',
'ml0':'https://github.com/mlcommons/inference_results_v6.0/blob/4d3916ac9cf474b679cdfcf492d43a0559418ad1/summary_results.json',
'ml1':'https://github.com/mlcommons/inference_results_v6.1/blob/6623c6c8bac460c46a8768ac261bc0889c9c7f13/summary.csv',
'model':cg+'tree/2c553ece45f5c2dff5143faf92b51e552d0cbd41/research/millennium_fast/v1/research',
'metr':'https://metr.org/blog/2026-11-20-q4-2026-capability-update/',
'futures':'https://blog.aifutures.org/p/q35-timelines-update-looks-like-the',
'iea':'https://www.iea.org/reports/global-energy-review-2026/electricity-demand',
'frame':cg+'blob/2af566cc87ff84e1c6da6277ca7d4a9d0d625882/research/century_fast/v1/Verification.md',
'original':cg+'issues/188#issuecomment-8242884956'}
def tr(en,ca):return ca if fr else en
def fmt(x,decimal=0,plus=False):
    s=f"{abs(x):,.{decimal}f}"
    return ('−' if x<0 else '+' if x>0 and plus else '') + (s.replace(',',' ').replace('.',',') if fr else s)
def color(x):return HexColor(x) if isinstance(x,str) else x
def fill(x):c.setFillColor(color(x))
def box(x,y,w,h,col):
    fill(col);c.rect(x,H-y-h,w,h,fill=1,stroke=0)
def line(x,y,x2,y2,col=None,w=.57,dash=None):
    c.setStrokeColor(color(col or rule));c.setLineWidth(w)
    if dash:c.setDash(dash)
    c.line(x,H-y,x2,H-y2)
    if dash:c.setDash([])
def pt(x,y,r,col):
    fill(col);c.circle(x,H-y,r,fill=1,stroke=0)
def wid(s,font,size):return fm.stringWidth(s,font,size)
def txt(x,y,s,z=11,f='S',k=None,a='left',mw=None):
    s=str(s)
    assert not {u for u in s if ord(u) not in fm.getFont(f).face.charToGlyph},(s,f)
    if mw and wid(s,f,z)>mw:
        z=mw*z/wid(s,f,z)
        if z<8: print('SMALL',fr,pg,s,z)
    dx={'left':0,'center':.5,'right':1}[a]*wid(s,f,z);x-=dx
    assert x>=1 and x+wid(s,f,z)<W-1,(pg,s,x)
    fill(k or ink);c.setFont(f,z);c.drawString(x,H-y,s)
    return x+wid(s,f,z)
def tag(x,y,s,k=None,a='left',z=8.4):
    return txt(x,y,s.upper(),z,'B',k or accent,a)
def para(x,y,w,s,z=11,lh=15.1,f='S',k=None,stop=None):
    if fr:
        s=re.sub(r'(?<=\d) (?=(?:\d{3}\b|%|\$ US))','\u00a0',s).replace('$ US','$\u00a0US')
    splits=s.split(' ');rows=[];row=''
    for unit in splits:
        trial=(row+' '+unit).strip()
        if row and wid(trial,f,z)>w:rows.append(row);row=unit
        else:row=trial
    rows.append(row)
    for n,u in enumerate(rows):txt(x,y+n*lh,u,z,f,k)
    b=y+(len(rows)-1)*lh
    if stop and b>stop:print('OVERFLOW',fr,pg,s[:24],b-stop,'end',b)
    return b
def link(x,y,s,slug,z=9.5):
    dx=txt(x,y,s,z,'B',vio)
    line(x,y+2,dx,y+2,vio,.44);c.linkURL(URL[slug],(x,H-y-4,dx,H-y+z+1),relative=0,thickness=0)
    return dx+17
def links(items,y=770):
    x=L
    for name,key in items:x=link(x,y,name,key)
    assert x<R+20,(pg,x)
def ribbon(x,y,r):
    # Non-data mark. Fine engraved orbital ellipse around a four-point star.
    c.saveState();c.translate(x,H-y);c.setLineWidth(.55)
    for tilt in (-36,36):
        c.saveState();c.rotate(tilt);c.setStrokeColor(color(vio))
        c.ellipse(-r,-r*.43,r,r*.43,stroke=1,fill=0);c.restoreState()
    c.setStrokeColor(color(accent));c.circle(0,0,.84*r,stroke=1);fill(accent)
    path=c.beginPath();path.moveTo(0,-r)
    for i in range(1,8):
        theta=i*math.pi/4;scale=r*(.18 if i%2 else (.65 if i%4 else 1))
        path.lineTo(math.sin(theta)*scale,-math.cos(theta)*scale)
    path.close();c.drawPath(path,stroke=0,fill=1);c.restoreState()
def start(n,title,dark=False):
    global pg,ink,base,vio,accent,rule,quiet
    pg=n;ink=iv if dark else night;base=night if dark else iv;vio=lil if dark else grape;accent=honey if dark else brass
    rule='#4a3c54' if dark else '#d5cbbf';quiet='#d6ccde' if dark else ash
    c.bookmarkPage('p'+str(n));c.addOutlineEntry(title,'p'+str(n),0)
    box(0,0,W,H,base);ribbon(55,39,11)
    txt(78,44,'FRONTIER Ω ALPHA',13.8,'R',ink)
    tag(R,43,title,accent,'right',9)
    line(L,62,R,62)
    line(L,787,R,787)
    txt(L,805,'MILLENNIUM Ω   ×   FAST TAKEOFF Ω',10.3,'R')
    tag(R,805,tr('Research supplement','Supplément de recherche')+'    /    0'+str(n)+'   —   05',quiet,'right',8)
def headline(y,t1,t2):
    txt(L,y,t1,38,'R',mw=506)
    txt(L,y+38,t2,39,'I',vio,mw=509)
def table(y,cols,heads,rows,sp=29,z=11.1):
    for i,(x,h) in enumerate(zip(cols,heads)):txt(x,y,h,9.3,'B',accent,'left' if i==0 else 'right')
    for j,row in enumerate(rows):
        line(L,y+9+j*sp,R,y+9+j*sp)
        for i,(x,v) in enumerate(zip(cols,row)):
            txt(x,y+(j+1)*sp,str(v),z,'S' if i==0 else 'B',ink if i==0 else vio,'left' if i==0 else 'right')
    line(L,y+9+sp*len(rows),R,y+9+sp*len(rows))
def cover():
    start(1,tr('Observatory   /   31 December 2026','Observatoire   /   31 décembre 2026'),True)
    txt(L,126,tr('What changes','Qu’est-ce qui fait'),54,'R')
    txt(L,178,tr('the next thousand years?','basculer le millénaire?'),52,'I',honey,mw=514)
    para(L,211,509,tr('Two of seven papers changed in the latest review. The simulation holds steady. A revision requires a measurable effect on the work itself, independently checked at comparable quality and cost.',
        'Deux des sept articles ont changé au dernier relevé. La simulation demeure inchangée. Toute révision exige un effet mesurable sur le travail visé, vérifié de façon indépendante à qualité et à coût comparables.'),13.2,17.2,k=quiet,stop=248)
    tag(L,278,tr('FAST   /   simulated annual orders in millions','FAST   /   commandes annuelles simulées en millions'),honey)
    series=F['series']
    x=lambda year:70+(year-2027)*(R-70)/999
    y=lambda value:482-174*value/650000000
    for val in (0,200,400,600):
        yy=y(val*1000000);line(70,yy,R,yy,rule,.47);txt(60,yy+3,str(val),8.6,'S',quiet,'right')
    for field,col in ((3,honey),(4,lil)):
        pts=[(x(r[0]),y(r[field])) for r in series]
        for a,b in pts:
            if a>=x(2126):line(a,b,a,482,'#635342' if field==3 else '#58456e',.53)
        path=c.beginPath();path.moveTo(pts[0][0],H-pts[0][1])
        for xx,yy in pts[1:]:path.lineTo(xx,H-yy)
        c.setStrokeColor(color(col));c.setLineWidth(1.45);c.drawPath(path)
        for xx,yy in pts[99::3]:pt(xx,yy,1.55,col)
    top=max(series,key=lambda v:v[3])
    for field,k in ((3,honey),(4,lil)):pt(x(top[0]),y(top[field]),3.0,k)
    txt(x(top[0]),y(top[3])-12,fmt(top[3]/1e6,1),10.5,'B',honey,'center')
    dip=next(r for r in series if r[0]==2736)
    xx,yy=x(dip[0]),y(dip[3])
    pt(xx,yy,2.5,honey)
    line(xx,yy-6,xx,yy-32,honey,.6);line(xx,yy-32,xx+13,yy-32,honey,.6)
    box(xx+13,yy-42,30,15,night);txt(xx+27,yy-30,'2736',9,'B',honey,'center')
    for year in (2027,2126,2346,2566,2796,3026):
        line(x(year),482,x(year),487,quiet,.55);txt(x(year),499,str(year),9.0,'S',quiet,'center' if year!=3026 else 'right')
    for a,label,k in [(L,tr('All accepted orders','Commandes acceptées'),honey),(245,tr('Of which settled on-chain','Dont celles réglées sur la chaîne'),lil)]:
        line(a,522,a+21,522,k,1.9);pt(a+11,522,2.3,k);txt(a+29,525,label,10.7,'B',k)
    para(L,546,511,tr('Each year through 2126, then every tenth year. A simulated power shortage cuts output in 2736. Page 5 tests the assumption that signatures fit.',
        'Chaque année jusqu’en 2126, puis tous les dix ans. Une pénurie d’électricité simulée fait chuter la production en 2736. La page 5 examine la taille des signatures.'),10.2,13.5,k=quiet,stop=576)
    line(L,586,R,586)
    tag(L,607,tr('Latest selection   /   31 December at 06:59 UTC','Dernière sélection   /   le 31 décembre à 6 h 59 UTC'))
    for i,(v,label) in enumerate([(4,tr('Unseen Advantage','Avantage insoupçonné')),(3,tr('Possible Now','Possibilités actuelles')),(0,tr('Verified Invention','Inventions vérifiées'))]):
        xx=[44,226,396][i];txt(xx,650,str(v),40,'I',honey);txt(xx+29,648,label,10.5,'B',iv)
    para(L,682,510,tr('Earlier comparisons overturned promising leads. An archived Prusa offer cut the number of changed choices from 7 out of 24 to zero. In a separate CPU trial, neither Qwen configuration completed an answer in 300 seconds. A direct validator passed all 12 cases.',
        'Deux essais antérieurs ont écarté des pistes prometteuses. Avec l’offre archivée de Prusa, le nombre de choix modifiés est passé de 7 sur 24 à zéro. Lors d’un essai sur processeur, aucune des deux configurations de Qwen n’a répondu en 300 secondes. Le validateur direct a réussi les 12 cas.'),11.25,15.2,k=quiet,stop=745)
    links([(tr('Public watches','Veilles publiques'),'watch'),('Prusa · 23 XI','prusa'),('Qwen · 22 XI','qwen'),(tr('Reference model','Modèle de référence'),'model')])
    c.showPage()
def measured():
    start(2,tr('01   /   Independent replay','01   /   Vérification indépendante'))
    headline(111,tr('Sixteen records,','Seize enregistrements,'),tr('two delivery costs','deux coûts de livraison'))
    para(L,183,509,tr('A batch of 16 records drawn from eight pages used 84.13% more bytes than the first 16 records, all on one page. Both samples came from the same 257-item index.',
        'Une demande de 16 enregistrements répartis sur huit pages a exigé 84,13 % plus d’octets que sur une seule page. Les deux groupes proviennent du même index de 257 éléments.'),13,17.8,stop=222)
    tag(L,255,tr('Compressed bytes   /   XZ','Octets comprimés   /   XZ'))
    for x,k,s in [(280,grape,tr('Ordinary batch','Lot ordinaire')),(411,brass,tr('Shared pages','Pages partagées'))]:
        box(x,247,9,8,k);txt(x+14,255,s,9.8,'B',k)
    rows=V['proof']['exploratory']
    pick=lambda n,s:next(u for u in rows if u['requests']==n and u['order']==s)
    axis=lambda v:169+317*v/80000
    for tick in range(0,80001,20000):
        line(axis(tick),285,axis(tick),475,rule,.55)
        txt(axis(tick),278,fmt(tick),8.8,'S',quiet,'center')
    for i,(n,order) in enumerate([(16,'published'),(16,'spread'),(64,'published'),(64,'spread'),(257,'published')]):
        rec=pick(n,order);y=294+39*i
        lab=tr(f'First {n}',f'{n} premiers') if order=='published' else tr(f'{n} spread',f'{n} répartis')
        txt(L,y+4,tr('All 257','Les 257') if n==257 else lab,11,'B')
        txt(L,y+17,str(rec['unique_pages'])+' page'+('s' if rec['unique_pages']!=1 else ''),9.0,'S',quiet)
        for j,(name,k) in enumerate([('xz_batch',grape),('xz_shared_pages',brass)]):
            val=rec[name]
            box(169,y-3+j*11,axis(val)-169,6.5,k)
            box(axis(val)+6,y-4.8+j*11,39,9,iv)
            txt(axis(val)+7,y+3+j*11,fmt(val),9.1,'B',k)
    para(L,501,511,tr('Sending each requested page once saves 4,736 bytes on the full ordered set. The 16 records from eight pages save just 452. Both reconstruct the original bytes. The independent reader checked 257 proofs at one supplied state and refused four invalid controls.',
        'Transmettre chaque page une seule fois économise 4 736 octets pour les 257 éléments en ordre et 452 pour les 16 éléments répartis. Les données sont restituées à l’identique. Le lecteur indépendant a vérifié 257 preuves pour un même état fourni et refusé quatre témoins invalides.'),10.7,14.1,k=quiet,stop=547)
    line(L,563,R,563)
    txt(L,598,tr('The price of offline recovery','Le coût de la récupération hors ligne'),27,'I',vio)
    recovery=V['repair'];archives=recovery['archives']
    assert archives['with_repair']-archives['bytes']==332287
    x2=L+512*archives['bytes']/archives['with_repair']
    box(L,617,512,12,brass);box(L,617,x2-L,12,grape)
    txt(L,646,tr('1,922,268 bytes · three tar.xz archives','1 922 268 octets · trois archives tar.xz'),10.0,'B',grape)
    txt(R,646,tr('+332,287 bytes  /  +17.29%','+332 287 octets  /  +17,29 %'),10.0,'B',brass,'right')
    para(L,674,510,tr('Across 31 public TEST-Y records, an intact recovery shard restored each individual deletion, corruption and truncation in 93 trials. Reviewers rejected 580 two-loss variants. The three archives alone saved 9,423 bytes against tar.gz. The added bytes buy offline recovery. These trials say nothing about revenue or network finality.',
        'Avec un fragment de secours intact, les 31 fichiers publics TEST-Y ont été restaurés un à un après suppression, altération ou troncature, soit 93 essais réussis. Les vérificateurs ont refusé 580 cas de double perte. Les archives seules économisent 9 423 octets par rapport à tar.gz. Le supplément permet la récupération hors ligne. Ces essais ne prouvent ni revenu ni finalité du réseau.'),11.1,14.8,stop=744)
    links([(tr('State proofs','Preuves d’état'),'pages'),('TEST-Y','testy'),(tr('Recovery programs','Programmes de récupération'),'repair')])
    c.showPage()
def inference():
    start(3,tr('02   /   Inference','02   /   Inférence'))
    headline(111,tr('Faster inference,','Une inférence accélérée,'),tr('measured against what?','mais par rapport à quoi?'))
    para(L,182,510,tr('Intel’s batch throughput rose 55.89% from the previous round. Against a second vendor in the same round, its lead was 4.51%.',
        'En traitement par lots, Intel a accru son débit de 55,89 % depuis l’essai précédent. Son avance sur un autre fournisseur à la même ronde était de 4,51 %.'),13.1,17.3,stop=221)
    tag(L,245,tr('MLPerf   /   Llama 3.1 8B   /   text tokens per second','MLPerf   /   Llama 3.1 8B   /   unités de texte par seconde'))
    for m,mode in enumerate(['Offline','Server']):
        a=L+268*m
        txt(a,275,tr('Batch','Par lots') if not m else tr('Server','Serveur'),18,'I',grape)
        txt(a+244,274,tr('2 × Xeon 6980P','2 × Xeon 6980P'),9,'S',quiet,'right')
        xbase=a+50;span=139
        for q in (0,1000,2000):
            y=423-q/2000*124
            line(xbase,y,xbase+span,y,rule,.5)
            txt(xbase+span/2,y-4,fmt(q),8.5,'S',quiet,'center')
        for v,k in [('Supermicro',brass),('Intel',grape)]:
            nums=[B[v,version,mode] for version in ('6.0','6.1')]
            yy=[423-u/2000*124 for u in nums]
            line(xbase,yy[0],xbase+span,yy[1],k,1.6)
            for j,p in enumerate(yy):
                xx=xbase+j*span
                if v=='Intel':pt(xx,p,2.5,k)
                else:box(xx-2.5,p-2.5,5,5,k)
                top=(v=='Intel')^(mode=='Server' and not j)
                off=-7 if top else 13
                xtext=xx+(-5 if j==0 else 6)
                txt(xtext,p+off,fmt(nums[j],3 if not j and m else 2),9.35,'B',k,'right' if not j else 'left')
        for j,year in enumerate(['6.0   /   01 IV','6.1   /   16 IX']):
            txt(xbase+j*span,442,year,9.4,'B',ink,'center')
    pt(48,465,3,grape);txt(57,468,'Intel',10,'B',grape)
    box(95,462,6,6,brass);txt(108,468,'Supermicro',10,'B',brass)
    txt(R,468,tr('April and September 2026','Avril et septembre 2026'),10,'S',quiet,'right')
    para(L,496,510,tr('An independent check matched eight valid logs to both public tables. The vendors ran the machines. Sample seeds changed between rounds. Intel’s batch ROUGE-1 score fell from 38.8062 to 38.6418. Power was not measured. The server test imposes different response constraints.',
        'Les huit journaux concordent avec les deux tableaux publics. Les fournisseurs ont effectué les essais. Les graines aléatoires ont changé. La note ROUGE-1 d’Intel en traitement par lots est passée de 38,8062 à 38,6418. La puissance n’a pas été mesurée. Le mode serveur impose d’autres délais de réponse.'),10.95,14.4,k=quiet,stop=545)
    line(L,567,R,567)
    txt(L,600,tr('What if a quarter of the work benefits?','Et si le quart du travail en profitait?'),27,'I',vio)
    para(L,624,510,tr('For 2027 only, suppose 25% of the time spent computing one order benefits from the batch speedup. Hold the text length fixed. The rest of the work is unchanged.',
        'Pour 2027 seulement, supposons qu’à longueur de texte constante, le gain s’applique à 25 % du temps de calcul d’une commande. Le reste du travail demeure inchangé.'),11,14.7,stop=656)
    txt(L,685,tr('Remaining load  =  75%  +  25%  ×  reference rate / Intel 6.1 rate','Charge résiduelle  =  75 %  +  25 %  ×  débit de référence / débit Intel 6.1'),12.35,'B',grape,mw=509)
    para(L,714,509,tr('Rounded up to a basis point, 91.04% remains against Intel 6.0 and 98.93% against Supermicro 6.1. Actual transfer is unknown. The live reference retains 100%.',
        'En arrondissant au point de base supérieur, il reste 91,04 % de la charge par rapport à Intel 6.0 et 98,93 % par rapport à Supermicro 6.1. Le transfert réel demeure inconnu. La référence conserve 100 % de la charge.'),10.8,14.4,stop=746)
    links([('MLPerf 6.0 · JSON','ml0'),('MLPerf 6.1 · CSV','ml1')])
    c.showPage()
def economy():
    start(4,tr('03   /   The productive economy','03   /   L’économie productive'))
    headline(111,tr('The same test,','Un même essai,'),tr('a smaller gain','un gain plus modeste'))
    para(L,183,509,tr('In 2027, FAST accepts 9,342 orders and settles 7,479 on-chain. Compute limits output for five months. Plant capacity limits it for six and demand for one.',
        'En 2027, FAST compte 9 342 commandes acceptées, dont 7 479 réglées sur la chaîne. Le calcul limite la production pendant cinq mois, les installations pendant six et la demande pendant un mois.'),12.9,17.0,stop=220)
    tag(L,248,tr('Extra orders in 2027   /   relative to unchanged FAST','Commandes de plus en 2027   /   écart par rapport à FAST'))
    x=lambda v:168+335*(v/450)
    for val in (0,100,200,300,400):
        line(x(val),277,x(val),364,rule,.45);txt(x(val),270,str(val),8.6,'S',quiet,'center')
    for i,(u,label) in enumerate([(X,'Intel 6.0'),(Y,'Supermicro 6.1')]):
        y=292+47*i
        txt(L,y+9,label,10.7,'B')
        for j,(key,k) in enumerate([('annualAccepted',grape),('annualOnchain',brass)]):
            qty=u['delta2027'][key]
            box(168,y+j*13-5,x(qty)-168,8,k)
            txt(x(qty)+6,y+2.3+j*13,fmt(qty,plus=True),10,'B',k)
    for x0,k,s in [(L,grape,tr('Accepted','Acceptées')),(215,brass,tr('Of which settled on-chain','Dont celles réglées sur la chaîne'))]:
        box(x0,380,9,8,k);txt(x0+15,388,s,10.2,'B',k)
    tag(L,424,tr('Change in modeled US dollars   /   cumulative','Écart cumulé en dollars américains simulés'))
    rows=[]
    for title,sub,key in [
      (tr('Investment · 2027','Investissements · 2027'),'delta2027','annualCapex'),
      (tr('Net · 2027','Résultat net · 2027'),'delta2027','annualNet'),
      (tr('Net · 100 years','Résultat net · 100 ans'),'centuryDelta','net'),
      (tr('Net · 1,000 years','Résultat net · 1 000 ans'),'millenniumDelta','net'),
      (tr('ALPHA retained · 1,000 years','Part d’ALPHA · 1 000 ans'),'millenniumDelta','alphaNet')]:
        rows.append([title]+[fmt(r[sub][key],plus=True) for r in (X,Y)])
    table(449,[L,405,R],[tr('Comparator','Référence'),'Intel 6.0','Supermicro 6.1'],rows,24.5,10.7)
    para(L,604,510,tr('Net deducts operating costs and investment from collections across both channels. ALPHA retains the balance after distributions. The one-year assumption expires, but existing investments and obligations remain. Long-run gains even change sign with the comparator.',
        'On déduit les coûts et les investissements des sommes reçues par les deux circuits. ALPHA conserve le solde après distribution. Les actifs et les obligations persistent après l’essai d’un an. À long terme, le signe de l’écart dépend de la référence.'),10.75,14.2,k=quiet,stop=650)
    line(L,668,R,668)
    tag(L,690,tr('An adverse test   /   energy','Un essai défavorable   /   énergie'))
    para(L,713,510,tr('A hypothetical 12% rise in energy per attempt through 2039 raises 2027 investment by US$1,742,400. Accepted volume holds steady. Cumulative net returns to the reference level by year 100 and matches it again at year 1,000.',
        'Une hausse hypothétique de 12 % de l’énergie par tentative jusqu’en 2039 augmente les investissements de 2027 de 1 742 400 $ US. Le volume accepté reste stable. L’écart net cumulé est nul après 100 ans et après 1 000 ans.'),10.65,14.0,stop=744)
    links([(tr('Model sources','Sources du modèle'),'model'),(tr('World electricity demand','Demande mondiale d’électricité'),'iea')])
    c.showPage()
def frames():
    start(5,tr('04   /   Network acceptance','04   /   Capacité du réseau'),True)
    headline(111,tr('One more signature.','Une signature de plus.'),tr('474 bytes too many.','474 octets de trop.'))
    para(L,182,510,tr('In December 2035 the simulated committee reaches 115 members. The quorum requires 77 signatures. Even with short labels, that collection alone exceeds the current object limit.',
      'En décembre 2035, le comité simulé compte 115 membres. Le quorum exige 77 signatures. Même avec des identifiants courts, ces seules signatures dépassent la taille maximale d’un objet.'),12.65,17.1,k=quiet,stop=219)
    tag(L,251,tr('Remaining bytes before the rest of the block','Octets disponibles avant l’ajout du reste du bloc'))
    x0=210
    for i,(q,sz) in enumerate([(75,2043142),(76,2070384),(77,2097626)]):
        val=2097152-sz;y=284+32*i
        txt(L,y+3.5,str(q)+tr(' signatures',' signatures'),10.6,'B')
        xx=x0+val*253/54010
        line(x0,y,xx,y,lil if val>0 else honey,7)
        pt(xx,y,3.6,lil if val>0 else honey)
        txt(R,y+3.5,fmt(val,plus=True),11.5,'B',lil if val>0 else honey,'right')
    line(x0,265,x0,361,iv,.75);txt(x0,375,'0',9,'S',quiet,'center')
    para(L,400,512,tr('The 77-signature object occupies 2,097,626 bytes. The limit is 2,097,152. Dropping a signature would violate quorum. A smaller object could still leave too little space for the rest of the block.',
        'Les 77 signatures occupent 2 097 626 octets. La limite est de 2 097 152. Retirer une signature enfreindrait le quorum. Même un objet plus petit pourrait laisser trop peu de place au reste du bloc.'),10.65,14.2,k=quiet,stop=430)
    tag(L,465,tr('Through December 3026   /   model outcomes','Jusqu’en décembre 3026   /   simulation'))
    rows=[]
    for name,label in [('baseline',tr('Compatible format assumed','Format compatible présumé')),('monthly',tr('Recheck every month','Contrôle mensuel')),('persistent',tr('Stop at first refusal','Arrêt au premier refus'))]:
        t=T[name]['millennium']
        rows.append([label,fmt(t['verified']),fmt(t['onchain'])])
    table(491,[L,387,R],[tr('Rule','Règle'),tr('Service months','Mois de service'),tr('On-chain orders','Commandes sur la chaîne')],rows,26.5,10.9)
    para(L,603,511,tr('With monthly checks, a drop in volume can shrink the committee enough for service to resume. Both channels require verification. Advancing general AI from July to February 2027 and superintelligence from January 2030 to March 2028 brings the first refusal forward five months.',
       'Une baisse du volume peut réduire le comité et permettre la reprise. Les deux circuits exigent une vérification. Avancer l’IA générale de juillet à février 2027 et la superintelligence de janvier 2030 à mars 2028 devance de cinq mois le premier refus.'),10.65,14.1,k=quiet,stop=649)
    line(L,666,R,666)
    tag(L,689,tr('Scope of review   /   2026-12-31.1','Portée de la vérification   /   2026-12-31.1'))
    para(L,711,511,tr('Nine paths, 108,000 monthly records checked. Each path reuses its exact first century. Dates remain hypotheses. No commercial receipts, operational change or new native history. The 163 HOLDs remain in force. W28 stays separate.',
        'Neuf trajectoires et 108 000 relevés mensuels vérifiés. Chacune reprend son premier siècle à l’identique. Les dates restent hypothétiques. Aucun encaissement commercial, changement opérationnel ou nouvel historique natif. Les 163 réserves demeurent. W28 reste distinct.'),10.45,13.7,k=quiet,stop=743)
    links([('CENTURY · 451','frame'),(tr('Original native TEST','Essai natif initial'),'original'),('METR','metr'),('AI Futures','futures')])
    c.showPage()
if __name__=='__main__':
    os.environ['SOURCE_DATE_EPOCH'] = '1798732560'
    for fr in (False,True):
        slug='Frontier-'+tr('EN','FR')+'.pdf'
        c=canvas.Canvas(str(P/slug),pagesize=(W,H),pageCompression=1,invariant=1,lang=tr('en-CA','fr-CA'))
        c.setTitle('FRONTIER Ω ALPHA × FAST TAKEOFF Ω  /  '+tr('Living Frontier Observatory','Observatoire des avancées'))
        c.setSubject(tr('Simulation evidence · December 2026','Données de simulation · Décembre 2026'))
        c.setAuthor('MONTREAL.AI')
        c.setCreator('MONTREAL.AI · FRONTIER / print edition 2026-12-31.1')
        for page in (cover, measured, inference, economy, frames):page()
        c.save()
        print(slug,(P/slug).stat().st_size)
