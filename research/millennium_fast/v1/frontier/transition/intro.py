"""Print a comparison without running either model. Python 3.12, ReportLab.
Unzip Living-Frontier-v1.zip into living-451, then run python3 -IB intro.py path/to/living-451
Décompresser Living-Frontier-v1.zip dans living-451, puis lancer python3 -IB intro.py chemin/vers/living-451
The report checks the supplied observation files and uses the shared fonts in ../print/fonts.
Le rapport contrôle les relevés fournis et emploie les polices communes dans ../print/fonts.
"""
import gzip, hashlib
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor, linearlyInterpolatedColor
import sys, csv, json, math, re, os
P=Path(__file__).resolve().parent
fonts=P.parent/'print'/'fonts'
for label,name in zip('RIBS',['CormorantGaramond_400Regular','CormorantGaramond_400Regular_Italic','DMSans_700Bold','DMSans_400Regular']):
    fm.registerFont(TTFont(label,str(fonts/(name+'.ttf'))))
W,H=600,833
L,R=44,556
night='#15111f'; iv='#fcf9f2'; ash='#514859'; lil='#bca3ee'; grape='#644287'; am='#a480da'; honey='#edbd7e'; brass='#89561c'; pale='#e6ddcf'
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
    if stop and b>stop:raise ValueError(('OVERFLOW',fr,pg,s[:24],b-stop,'end',b))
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
    txt(78,44,'CENTURY Ω   ×   MILLENNIUM Ω',13.8,'R',ink)
    tag(R,43,title,accent,'right',9)
    line(L,62,R,62)
    line(L,787,R,787)
    txt(L,805,'MILLENNIUM Ω   ×   FAST TAKEOFF Ω',10.3,'R')
    tag(R,805,tr('Comparative study','Étude comparative')+'    /    '+('I' if n==1 else 'II'),quiet,'right',8)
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

def check(ok,label):
    if not ok: raise ValueError(label)

def digest(blob):
    return hashlib.sha256(blob).hexdigest()

src=Path(sys.argv[1]) if len(sys.argv)>1 else P.parent/'living-451'
raw=(src/'data/pairs.json').read_bytes()
check(digest(raw)=='ecb43b4bf26e6e645ab55b1b2266899c30085faa2b98e0e513fc457bab97558d','data/pairs.json')
records=json.loads(raw)
study=json.loads((P.parent/'engine/results.json').read_bytes())
monthly=next(x for x in study['frames'] if x['id']=='monthly')
legacy={'v1':study['baseline'],'measured':monthly,'failure':next(x for x in study['frames'] if x['id']=='persistent')}
check(len(records)==len(set(x['name'] for x in records))==36,'paths')
for record in records:
    full=gzip.decompress((src/'data'/(record['name']+'.csv.gz')).read_bytes())
    short=full.split(b'\n',1201)[:1201]
    check(full.count(b'\n')==12001 and digest(full)==record['full'],record['name'])
    check(digest(b'\n'.join(short)+b'\n')==record['short'] and record['shared']==1200,'prefix')
    if record['key']=='fast' and record['profile'] in legacy:
        old=legacy[record['profile']]['century']
        check(short[0].split(b',')[118]==b'control','column')
        projected=b''.join(b','.join(line.split(b',')[:119])+b'\n' for line in short)
        check(digest(projected)==old['sha256'],'shared first century')
        check(record['century']['net']==old['net'],'net')
profiles={x['profile']:x for x in records if x['key']=='fast'}
totals={name:{k:int(v) for k,v in row['totals'].items()} for name,row in profiles.items()}
check(totals['screen']==totals['v1'],'F1')
f=totals['measured']
compatible=totals['v1']
v=monthly['millennium']
check((v['net'],v['accepted'],v['verified'])==(5731469820543,677535943,2083),'monthly')
repo='https://github.com/MontrealAI/CRYPTOGENESIS/'
pin=repo+'blob/b5eaaa73ae66d8a4be88556f67571d004bcdb1aa/research/century_fast/living/'
URL={'pr':repo+'pull/451','reader':pin+'README.md','map':pin+'sources/map.json',
     'pairs':pin+'data/pairs.json','long':pin+'long.md','screen':pin+'sources/register.json',
     'elsa':'https://arxiv.org/abs/2612.28558v1',
     'v1':repo+'tree/2c553ece45f5c2dff5143faf92b51e552d0cbd41/research/millennium_fast/v1/research'}

def primary():
    start(1,tr('Primary source   /   31 December 2026','Source principale   /   31 décembre 2026'),True)
    headline(106,tr('What can 474 bytes','Que peuvent changer'),tr('change in a millennium?','474 octets en mille ans?'))
    para(L,176,512,tr(
        'F2 in study #451 is the new reference. It assumes general AI in July 2027 and superintelligence in January 2030. By December 2035 demand requires 77 signatures. The TEST signature map alone takes 2,097,626 bytes against a limit of 2,097,152.',
        'F2 de l’étude nº 451 sert désormais de référence. On y suppose l’IA générale en juillet 2027 et la superintelligence en janvier 2030. En décembre 2035, la demande exige 77 signatures. Leur table en TEST occupe à elle seule 2 097 626 octets pour une limite de 2 097 152.'),11.8,15.4,stop=225)
    tag(L,254,tr('Verified service   /   months out of 12,000','Service vérifié   /   mois sur 12 000'))
    for j,(lab,row) in enumerate([(tr('F0   Compatible format','F0   Format compatible'),compatible),(tr('F2   Monthly check','F2   Contrôle mensuel'),f)]):
        y=280+25*j
        txt(L,y,lab,10.4,'B')
        box(192,y-8,299,7,rule)
        box(192,y-8,299*row['verified']/12000,7,vio if not j else accent)
        txt(R,y,fmt(row['verified']),11.5,'B',vio if not j else accent,'right')
    para(L,333,512,tr(
        'F0 assumes a future format fits. F2 pauses both sales channels when the common verifier fails the size check. A smaller committee may restore service on a later check. A map that fits cannot guarantee that the full block will fit.',
        'F0 suppose un futur format compatible. F2 suspend les deux circuits de vente si la vérification commune échoue au contrôle de taille. Un comité réduit peut permettre une reprise lors d’un contrôle ultérieur. Une table admissible ne garantit pas la transmission du bloc entier.'),10.9,14.5,k=quiet,stop=378)
    tag(L,407,tr('Same model   /   cumulative net in simulated US dollars','Même modèle   /   résultat net cumulé en dollars américains simulés'))
    labels=[('F2',tr('Primary','Référence'),'measured'),('F0',tr('Compatible','Compatible'),'v1'),('F1',tr('After review','Après examen'),'screen'),('H4',tr('Permanent stop','Arrêt définitif'),'failure')]
    table(433,[L,214,366,R],[tr('Rule','Règle'),tr('Months¹','Mois¹'),tr('100 years','100 ans'),tr('1,000 years','1 000 ans')],
      [[a+'   '+b,fmt(profiles[k]['century']['service']),fmt(profiles[k]['century']['net']),fmt(totals[k]['net'])] for a,b,k in labels],23.5,10.55)
    para(L,558,512,tr(
        '¹ Service months in the first century. Net equals collections less operating costs and capital spending. It includes other beneficiaries’ shares. No actual sales or new signed history enter this table.',
        '¹ Mois de service au premier siècle. Le résultat net correspond aux encaissements moins les charges et les investissements. Il comprend les parts des autres bénéficiaires. Aucune vente réelle ni nouvel historique signé.'),10.3,13.3,k=quiet,stop=588)
    line(L,610,R,610)
    txt(L,639,tr('What the evidence rules out','Ce que les résultats écartent'),24.5,'R',accent)
    para(L,663,512,tr(
        'F1 leaves F0 unchanged. After correction, none of 24 supply routes changes. Direct validation passes all 12 tasks. The adapter passes none. No watch result justifies higher demand. H4 assumes the first refusal lasts. The zero-demand path loses US$363,265,892 over the millennium.',
        'F1 conserve les résultats de F0. Après correction, aucun des 24 circuits d’approvisionnement ne change. La validation directe réussit les 12 tâches. L’adaptateur n’en réussit aucune. La veille ne justifie aucune hausse de la demande. H4 maintient le premier refus. Sans demande, la perte atteint 363 265 892 $ US en mille ans.'),11,14.4,stop=723)
    txt(L,744,'#451   /   b5eaaa73ae66d8a4be88556f67571d004bcdb1aa',8.6,'B',quiet)
    links([('#451','pr'),(tr('Study','Étude'),'reader'),(tr('TEST measurement','Mesure TEST'),'map'),(tr('Decisions','Décisions'),'screen'),(tr('36 paths','36 trajectoires'),'pairs')])
    c.showPage()

def comparison():
    start(2,tr('Comparing assumptions','Comparaison des hypothèses'))
    headline(106,tr('Earlier intelligence,','Une IA plus précoce,'),tr('later construction','des chantiers plus longs'))
    para(L,176,512,tr(
        'Assume a 20.5% training time saving from ELSA applies to half the critical path, plus 1% overhead. H2 brings superintelligence forward three months to October 2029. H3 keeps that date, yet net falls below F2.',
        'Supposons que le gain de temps de 20,5 % tiré d’ELSA s’applique à la moitié du chemin critique, avec 1 % de temps en sus. H2 avance la superintelligence de trois mois, à octobre 2029. H3 garde cette date, mais le résultat net passe sous celui de F2.'),11.6,15.4,stop=223)
    tag(L,248,tr('Net at left   /   change from F2 in simulated US$ billions over 1,000 years','Net à gauche   /   écart avec F2 en milliards de dollars américains simulés sur mille ans'))
    center=394
    for i,(label,key) in enumerate([(tr('H1   1% matched','H1   1 % comparable'),'slight'),(tr('H2   50% matched','H2   50 % comparable'),'overlap'),(tr('H3   H2 + delays','H3   H2 + retards'),'power')]):
        y=273+i*24
        delta=(totals[key]['net']-f['net'])/1e9
        end=center+delta*1.36
        txt(L,y-3,label,10.2,'B')
        txt(L,y+7.5,('' if fr else 'US$')+fmt(totals[key]['net'])+(' $ US' if fr else ''),8.8,'S',quiet)
        line(190,y-4,481,y-4,rule)
        line(center,y-4,end,y-4,grape if delta>0 else brass,6)
        pt(end,y-4,3,grape if delta>0 else brass)
        txt(R,y,fmt(delta,3,True),10.6,'B',grape if delta>0 else brass,'right')
    line(center,255,center,330,ash,.6)
    txt(center,343,'0',9,'B',ash,'center')
    para(L,365,512,tr(
        'These are assumptions. For 36 months H3 cuts power by 30% and materials by 15% and adds four months to new builds. H1–H3 assume US$500,000 upfront and US$20,000 per funded month. A faster training step cannot guarantee earlier deployment.',
        'Ces hypothèses restent à éprouver. Durant 36 mois, H3 réduit l’énergie de 30 % et les matières de 15 %, et ajoute quatre mois aux nouveaux chantiers. H1 à H3 prévoient 500 000 $ US au départ et 20 000 $ US par mois financé. Un entraînement accéléré ne garantit aucun déploiement anticipé.'),10.5,13.7,k=quiet,stop=407)
    line(L,425,R,425)
    txt(L,454,tr('One century, two continuations','Un siècle, deux prolongements'),26,'R',vio)
    para(L,477,512,tr(
        'Each of the 36 paths matches its own 1,200-month run. Under monthly checks, F2 and the separate v1 extension also match across all 119 original fields through 2126. From 2127, #451 assumes no equipment depreciation, while v1 models retirement and orbital investment.',
        'Les 36 trajectoires reproduisent chacune leur simulation de 1 200 mois. Avec contrôle mensuel, F2 et le prolongement distinct de la v1 concordent aussi sur les 119 champs initiaux jusqu’en 2126. Dès 2127, l’étude nº 451 exclut la dépréciation des équipements. La v1 prévoit des retraits et des investissements orbitaux.'),10.55,13.7,stop=520)
    rows=[[tr('F2   Primary','F2   Référence'),*(fmt(f[k]) for k in ('verified','accepted','net'))],
          [tr('v1   Monthly check','v1   Contrôle mensuel'),*(fmt(v[k]) for k in ('verified','accepted','net'))],
          [tr('Difference','Écart'),*(fmt(f[k]-v[k],plus=True) for k in ('verified','accepted','net'))]]
    table(548,[L,241,377,R],[tr('1,000 years','1 000 ans'),tr('Service months','Mois de service'),tr('Accepted orders','Commandes acceptées'),tr('Net · simulated US$','Net · $ US simulés')],rows,22.7,10.5)
    para(L,647,512,tr(
        'This difference compares completed runs. Several rules change together. It cannot isolate one cause or transfer gains between models.',
        'L’écart compare deux simulations terminées. Plusieurs règles changent à la fois. On ne peut isoler une cause ni reporter les gains d’un modèle sur l’autre.'),10.6,13.5,k=quiet,stop=675)
    box(L,689,512,60,'#efe8de')
    para(L+12,707,487,tr(
        'The 17-page study preserves the ten original v1 paths. The five Observatory pages that follow test that separate extension. Use F2 here for the new primary comparison. No evidence here changes the 163 HOLDs or W28.',
        'Les 17 pages de l’étude conservent les dix trajectoires de la v1. Les cinq pages de l’Observatoire qui suivent évaluent ce prolongement distinct. F2 sert désormais de référence. Les 163 réserves et le statut distinct de W28 demeurent.'),10.25,13.0,stop=736)
    links([('ELSA · fig. 9','elsa'),(tr('Method','Méthode'),'long'),(tr('Matched paths','Trajectoires appariées'),'pairs'),(tr('Separate v1 extension','Prolongement distinct de la v1'),'v1')])
    c.showPage()

if __name__=='__main__':
    os.environ['SOURCE_DATE_EPOCH']='1798732560'
    for fr in (False,True):
        target=P/('Intro-'+tr('EN','FR')+'.pdf')
        c=canvas.Canvas(str(target),pagesize=(W,H),invariant=1,lang=tr('en-CA','fr-CA'),pageCompression=1)
        c.setTitle('CENTURY Ω × MILLENNIUM Ω · '+tr('Two continuations','Deux prolongements'))
        c.setAuthor('MONTREAL.AI')
        c.setCreator('MONTREAL.AI · #451 / 2026-12-31')
        primary()
        comparison()
        c.save()
        print(target.name,digest(target.read_bytes()))
