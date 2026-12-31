"""Regenerate the paired executive editions with ReportLab 4 and embedded fonts."""
import json, math, random, sys, os
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.pdfmetrics import registerFont, stringWidth
from reportlab.lib.utils import simpleSplit
D=Path(__file__).resolve().parent
P=D.parent/'product'
if not P.exists():P=D.parent
import argparse, hashlib, re
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--run',type=Path,default=P/'run')
parser.add_argument('--audit',type=Path,default=P/'reconciled.json')
parser.add_argument('--preview',action='store_true')
args=parser.parse_args()
if not __debug__:raise RuntimeError('Run with assertions enabled')
if not args.preview:
 res=json.loads((args.run/'results.json').read_text())
 assert hashlib.sha256((args.run/'pin.json').read_bytes()).hexdigest()=='6a33879eeb190b6b80e3ce59b5d631a5fb2a36619271b4f311796c5ef5e9e8b2'
 pin=json.loads((args.run/'pin.json').read_text())
 assert pin==res['pin'] and pin['height']==42
 assert len(res['orders'])==3 and len(res['capital'])==2
 seals=[json.loads((args.run/'seals'/f'{k:08d}.json').read_bytes())['native_block']['body']['transactions'][0]['body'] for k in range(1,43)]
 supply=sum(v['balance'] for v in json.loads((args.run/'genesis.json').read_bytes())['accounts'].values())
 assert supply==int(res['supply'])==240547
 assert sum(tx['payload'].get('fee',0) for tx in seals)==res['fees']==6169
 assert [i['free_before'] for i in res['capital']]==[745,3036]
 assert [o['payment']['height'] for o in res['orders']]==[5,16,29]
 assert sum(tx['payload'].get('fee',0) for tx in seals if tx['actor']=='worker-0')==1273
 assert [int(item['allocation']['unallocated_units']) for item in res['capital']]==[1042,2294]
 assert [o['agreement']['amount'] for o in res['orders']]==[2000,3500,3500]
 assert len(res['adverse'])==24 and res['holdbacks']==1100
 if not args.preview:
  audit=json.loads(args.audit.read_text())
  assert audit['status']=='PASS' and res['pin']==audit['pin']
  assert audit['outstanding']==0 and audit['final']['worker-0']==6430
  assert audit['totals']['job_refunds']==165 and audit['totals']['fees']==6169
  assert audit['totals']['declared_expenses']==700 and audit['totals']['declared_reserve']==400
  assert audit['totals']['committed_from_sales']==7000 and audit['totals']['licence_sales']==12800
  assert audit['totals']['settled']==9000 and audit['free_after_holdbacks']['worker-0']==5330
  timed=json.loads((args.run/'timing.json').read_text())
  assert [round(timed[k]/1e9,2) for k in ('wall_ns','cpu_ns','children_cpu_ns')]==[244.43,58.28,16.46]
F=Path(os.environ.get('FONTS','/usr/share/fonts/truetype'))
for name,path in {'R':'artifacts/dm-sans/DMSans_400Regular.ttf','B':'artifacts/dm-sans/DMSans_700Bold.ttf','I':'artifacts/bodoni-moda/BodoniModa_400Regular_Italic.ttf','T':'artifacts/bodoni-moda/BodoniModa_400Regular.ttf','M':'artifacts/dm-mono/DMMono_400Regular.ttf','G':'dejavu/DejaVuSans.ttf'}.items():
 registerFont(TTFont(name,str(F/path)))
NAVY='#0A1C2C';INK='#102D3E';TEAL='#086E6A';MINT='#77E3CF';GOLD='#EBD49C';IVORY='#F9F8F3';FADE='#ABC4CB';MUTED='#486575';GRID='#CCD7D7';RED='#A73C29'
W,H=612,792
cx=306
L=45;R=W-L;WIDTH=R-L
gbase='https://github.com/MontrealAI/'
fly=gbase+'AGI-Alpha-Invention-Flywheel-Lab/'
sov=gbase+'CRYPTOGENESIS/'
def load(f): return json.loads((P/f).read_text())
files=load('work.json');h15=load('historical-check.json')
hist=load('connected014-replay.json')
study=load('economics/summary.json')
sense=load('economics/sensitivity.json')['cases'];check=load('economics/checks.json')
cases=load('economics/scaling.json')['cases'];dev=load('economics/deviations.json')
def t(en,frc): return frc if fr else en
def num(n,d=0):
 s=f'{n:,.{d}f}'.replace('-','−')
 return s.replace(',',' ').replace('.',',') if fr else s
def txt(x,y,s,size=11,face='R',color=INK,align='left',maxw=0):
 s=str(s)
 if maxw: size=min(size,maxw*size/max(.001,stringWidth(s,face,size)))
 c.setFont(face,size);c.setFillColor(HexColor(color))
 {'left':c.drawString,'center':c.drawCentredString,'right':c.drawRightString}[align](x,H-y,s)
def rule(x,y,x2,y2,color=GRID,lw=.65):
 c.setLineWidth(lw);c.setStrokeColor(HexColor(color));c.line(x,H-y,x2,H-y2)
def box(x,y,w,h,color):
 c.setFillColor(HexColor(color));c.rect(x,H-y-h,w,h,stroke=0,fill=1)
def dot(x,y,r,color):
 c.setFillColor(HexColor(color));c.circle(x,H-y,r,stroke=0,fill=1)
def para(y,s,x=L,w=WIDTH,size=11.7,leading=16.5,color=INK,face='R',limit=730):
 lines=[]
 tokens=re.sub(r'(?<=\d) (?=\d{3}\b|\$ US)', '~',s).split(' ') if fr else s.split(' ')
 for token in tokens:
  word=token.replace('~',' ')
  if not lines or stringWidth(lines[-1]+' '+word,face,size)>w: lines.append(word)
  else:lines[-1]+=' '+word
 if y+leading*(len(lines)-1)>limit: print('TEXT ALERT',fr,c.getPageNumber(),s[:24],y+leading*(len(lines)-1),'>',limit)
 for ln in lines: txt(x,y,ln,size,face,color);y+=leading
 return y
def label(y,s,x=L,color=TEAL): txt(x,y,s.upper(),9.4,'M',color)
def head(n,k,title,deck):
 assert k.startswith(f'{n-1:02}'),k
 c.bookmarkPage('p'+str(n));c.addOutlineEntry(title,'p'+str(n))
 box(0,0,W,H,IVORY)
 txt(L,37,'ALPHA GENESIS  ×  SOVEREIGN',9.5,'B',INK);txt(R,37,k.upper(),9.3,'M',TEAL,'right')
 rule(L,49,R,49)
 txt(L,106,title,35,'T',INK,maxw=WIDTH)
 para(141,deck,size=13.3,leading=18.2,color=MUTED,limit=181)
 rule(L,744,R,744)
 txt(L,765,t('PRODUCTIVE ECONOMY    /    RESEARCH','ÉCONOMIE PRODUCTIVE    /    RECHERCHE'),8.6,'M',MUTED)
 txt(R,765,('FR' if fr else 'EN')+'    /    '+f'{n:02}    /    09',8.6,'M',MUTED,'right')
def table(y,names,rows,offs,row=30,sz=10.5):
 box(L,y,WIDTH,26,NAVY)
 for i,h in enumerate(names):
  txt(L+(9 if i==0 else offs[i]),y+17,h,9.2,'B',IVORY,'left' if i==0 else 'right')
 y+=26
 for j,values in enumerate(rows):
  if j%2==0:box(L,y,WIDTH,row,'#E9F0ED')
  for i,v in enumerate(values):
   txt(L+(9 if i==0 else offs[i]),y+row*.64,v,sz,'B' if not i else 'M',INK if not str(v).startswith('−') else RED,'left' if i==0 else 'right')
  y+=row
 rule(L,y,R,y)
 return y

def callout(y,heading,detail,height=100):
 box(L,y,WIDTH,height,NAVY);label(y+23,heading,L+16,MINT)
 para(y+46,detail,L+16,WIDTH-32,11.2,15.2,IVORY,limit=y+height-9)
def cross(x,y,r,color):
 rule(x-r,y,x+r,y,color,.6);rule(x,y-r,x,y+r,color,.6)
def front():
 c.bookmarkPage('p1');c.addOutlineEntry(t('Cover','Couverture'),'p1')
 box(0,0,W,H,NAVY)
 c.saveState();clip=c.beginPath();clip.rect(0,0,W,H);c.clipPath(clip,stroke=0)
 rng=random.Random(31)
 for j in range(470):
  x=rng.randrange(0,W);y=rng.randrange(100,690)
  dot(x,y,rng.choice([.22,.38,.6]),rng.choice(['#577287','#21465D','#406374']))
 for i in range(80):
  path=c.beginPath();k=i/79
  for j in range(251):
   a=j*math.pi/125
   x=cx+(212-60*k)*math.cos(a)+38*math.cos(a*3+.3+k*3)
   y=400+(144+50*k)*math.sin(a)+59*math.sin(2*a+k*4)-44*math.cos(a-.75)
   if j==0:path.moveTo(x,H-y)
   else:path.lineTo(x,H-y)
  c.setLineWidth(.38);c.setStrokeColor(HexColor(('#376A72' if i%6 else '#7CC5BB') if i<50 else ('#9F9679' if i%5 else GOLD)))
  c.drawPath(path,fill=0,stroke=1)
 for i in range(31):
  a=i*math.pi*2/31
  x,y=cx+253*math.cos(a),400+224*math.sin(a)
  dot(x,y,3.6 if i==0 else 1.6,GOLD if not i%2 else MINT)
 for i in range(5):
  c.setStrokeColor(HexColor('#407279' if i<4 else GOLD));c.setLineWidth(.5)
  c.circle(cx,H-399,64+4*i,fill=0,stroke=1)
 txt(cx,416,'α × Ω',40,'G',IVORY,'center')
 c.restoreState()
 txt(L,39,'ALPHA GENESIS FLYWHEEL',10.6,'B',IVORY);txt(L+143,39,'Ω',11.3,'G',GOLD)
 txt(R-14,39,'SOVEREIGN',10.6,'B',IVORY,'right');txt(R,39,'Ω',11.3,'G',GOLD,'right')
 rule(L,53,R,53,'#537276')
 txt(cx,111,t('The First Productive Economy','La première économie productive'),34,'T',IVORY,'center',WIDTH)
 txt(cx,143,t('What does a second order prove?','Que prouve une deuxième commande ?'),17,'I',GOLD,'center')
 txt(cx,666,t('31 public records. Three deliveries. One decision.','31 fichiers publics. Trois livraisons. Une décision.'),18.7,'B',IVORY,'center',WIDTH)
 txt(cx,694,t('Can the proceeds of one service finance the next?','Les recettes d’un service peuvent-elles financer le suivant ?'),13.3,'R',FADE,'center')
 rule(L,731,R,731,'#537276')
 txt(L,755,t('EXECUTIVE STUDY    /    31 DEC 2026','ÉTUDE DE SYNTHÈSE    /    31 DÉC. 2026'),9.6,'M',IVORY)
 txt(R,755,t('RESEARCH   /   EN','RECHERCHE   /   FR'),9.6,'M',MINT,'right')
 c.showPage()
def distribution():
 head(2,t('01   /   Delivery','01   /   Livraison'),t('A missing file, far from a network','Un fichier perdu, loin du réseau'),t('A participant with an intermittent connection needs to restore a public record. Three ordinary archives deliver all 31 files. A separate repair file lets the participant recover one loss per batch offline.','Une personne dont la connexion est instable doit récupérer un fichier du registre public. Trois archives regroupent les 31 fichiers. Un complément permet de réparer une perte par lot, hors ligne.'))
 label(210,t('Transfer size in bytes','Volume transféré en octets'))
 for j,(k,v,col) in enumerate([(t('Originals','Originaux'),2559240,MUTED),('ZIP',1933344,MUTED),('tar.gz',1931691,MUTED),('tar.xz',1922268,TEAL),(t('With repair','Avec réparation'),2254555,'#988047')]):
  y=235+j*27
  txt(L,y,k,10.5,'B');box(L+95,y-8,331*v/2559240,9,col);txt(R,y,num(v),10,'M',col,'right')
 table(368,[t('Batch','Lot'),t('Files','Fichiers'),'ZIP','tar.gz','tar.xz',t('Repair','Réparation')],[[b]+[num(v) for v in row] for b,row in [('H05',[11,680098,679484,675856,110486]),('H10',[10,627260,626741,623592,111424]),('H15',[10,625986,625466,622820,110377])]], [0,119,210,307,408,513],26)
 para(505,t('The selected xz format saves 636,972 bytes over the originals, but only 9,423 over gzip. A later comparison found a smaller option outside the agreed formats. Zstandard level 19 in filename order used 1,891,753 bytes. Check client support before switching.','Le format xz économise 636 972 octets sur les originaux, mais seulement 9 423 par rapport à gzip. Une comparaison ultérieure a trouvé une option plus compacte hors des formats convenus. Zstandard au niveau 19, par ordre de nom, utilise 1 891 753 octets. Vérifier la compatibilité avant de changer.'),limit=567)
 para(590,t('Downloading a single original uses fewer bytes than preparing its repair file in 28 cases and the same number in three. The XOR repair file protects extracted records during an outage. A second loss in the same batch requires another original.','Télécharger un seul original exige moins d’octets que son fichier de réparation dans 28 cas et autant dans les trois autres. Le fichier XOR protège les données extraites en cas de panne. Deux pertes dans un lot exigent un autre original.'),size=11.2,leading=15.6,limit=637)
 callout(653,t('Independent checks   /   historical TEST-Y','Vérifications distinctes   /   historique TEST-Y'),t('The verifier accepted 180 signatures and rejected 180 altered copies. The tool corrected 93 single-file faults and refused all 580 two-file faults.','Le vérificateur a validé 180 signatures et rejeté 180 copies altérées. La réparation a réussi dans 93 cas simples et a été refusée dans les 580 cas de double perte.'),79)
 c.showPage()
def settlement():
 head(3,t('02   /   Funding','02   /   Financement'),t('Follow the proceeds','Suivre les recettes'),t('The archived TEST-Y records are inputs. A distinct, isolated research ledger tests how a retained tool could finance the next two service orders. TEST carries no monetary value.','Les fichiers historiques de TEST-Y servent de données d’entrée. Un registre de recherche distinct et isolé sert à vérifier comment un outil réutilisable peut financer les deux commandes suivantes. Le TEST n’a aucune valeur monétaire.'))
 if args.preview:
  label(250,t('LAYOUT   /   native evidence pending','MAQUETTE   /   preuves en attente'))
 else:
  label(215,t('Funded and settled on the research ledger   /   TEST','Financement et règlement sur le registre de recherche   /   TEST'))
  table(231,[t('Batch','Lot'),t('Licence','Licence'),t('Available before sale','Disponible avant vente'),t('Paid','Réglé'),t('Block','Bloc')],
   [[row['agreement']['milestone'],num(6400) if i else '–',num(res['capital'][i-1]['free_before']) if i else '–',num(row['agreement']['amount']),str(row['payment']['height'])] for i,row in enumerate(res['orders'])],[0,136,326,426,513],26)
  assert sum(o['tests'][1]['two_loss_refused'] for o in res['orders'])==580
  para(365,t('At block 6, the creator registered the tool from the first accepted delivery. Two buyers then purchased nonexclusive rights to run the tool through block 90. Before each sale, the seller lacked the 3,500 TEST needed to fund the next order. Each purchase receipt funded one order.','Au bloc 6, le créateur a enregistré l’outil de la première livraison acceptée. Deux acheteurs ont ensuite obtenu des droits d’utilisation non exclusifs jusqu’au bloc de recherche 90. Avant chaque vente, le fournisseur ne disposait pas des 3 500 TEST exigés. Chaque reçu a financé une seule commande.'),size=11.3,leading=15.4,limit=428)
  para(447,t('Each sale returned 50 TEST to the buyer and set aside 350 for estimated costs and 200 for possible refunds. These last two amounts are operating provisions, outside the protocol escrow. Actual development costs and commercial profit remain unknown.','Chaque vente a donné lieu à un remboursement de 50 TEST. Le vendeur a prévu 350 TEST pour les coûts estimés et 200 pour les remboursements éventuels. Ces provisions sont distinctes du séquestre. Les coûts réels de développement et le bénéfice commercial restent inconnus.'),size=11.3,leading=15.4,limit=511)
  rule(L,518,R,518)
  label(542,t('After recovery and validator replacement','Après la récupération et le remplacement d’un validateur'))
  para(565,t(f"The tool stayed with its owner. Across {num(pin['height'])} blocks, the ledger preserved {num(supply)} TEST. Fees totaled {num(res['fees'])} TEST. Cancelled, rejected and delayed orders returned {num(165)} from escrow. Nothing remained in escrow.",f"Le titulaire a conservé ses droits. Sur {num(pin['height'])} blocs, le registre a préservé les {num(supply)} TEST. Les frais s’élèvent à {num(res['fees'])} TEST. Les commandes annulées, refusées ou retardées ont donné lieu à la restitution de {num(165)} TEST. Le solde en séquestre est nul."),size=11.1,leading=15,limit=612)
 callout(626,t('Authority remains limited','L’autorisation demeure limitée'),t('A single operator controls the research environment. Separate review code can test outputs but cannot establish independent institutions, a paying customer, legal title or collected revenue. No authority over real SOV follows.','Le même administrateur contrôle l’environnement de recherche. Une vérification distincte du travail ne prouve ni l’indépendance des institutions, ni l’existence d’un client payant, ni un titre juridique, ni un encaissement. Aucune autorité sur le SOV réel n’en découle.'),106)
 c.showPage()
def costs():
 head(4,t('03   /   Cost','03   /   Coûts'),t('The seller’s position','Les comptes du vendeur'),t('The seller began with 3 TEST. Two service licences brought in 12,800. After payments, refunds and fees, 6,430 remained in the account. Of that balance, 1,100 was set aside.','Le vendeur disposait au départ de 3 TEST. Deux licences ont rapporté 12 800 TEST. Après les paiements, les remboursements et les frais, le compte affichait 6 430 TEST, dont 1 100 à garder en réserve.'))
 label(210,t('Seller only   /   TEST','Vendeur seulement   /   TEST'))
 vals=[(t('Opening balance','Solde initial'),3),(t('First accepted delivery','Première livraison acceptée'),2000),(t('Two nonexclusive licences','Deux licences non exclusives'),12800),(t('Two successor orders','Deux commandes suivantes'),-7000),(t('Buyer refunds','Remboursements aux acheteurs'),-100),(t('Seller fees, including deployment','Frais du vendeur, déploiement compris'),-1273),(t('Cost allowances and refund reserves','Provisions de coûts et de remboursement'),-1100)]
 running=0;rows=[]
 for k,v in vals:
  running+=v
  rows.append([k,num(v),num(running)])
 assert running==5330
 table(225,[t('Grouped movements','Mouvements regroupés'),t('Change','Variation'),t('Balance','Solde')],rows,[0,398,513],25.5,10.2)
 para(457,t('The last line is a spending restriction, with no transfer. The two purchase records show 1,042 and 2,294 TEST left unallocated after their own listed charges. Those figures are already reflected above. They are neither extra income nor commercial profit.','La dernière ligne limite les dépenses sans déplacer de fonds. Les deux reçus indiquent 1 042 et 2 294 TEST non affectés après leurs frais respectifs. Ces montants figurent déjà dans le tableau. Ils ne constituent ni un revenu additionnel ni un bénéfice commercial.'),size=11.4,leading=15.2,limit=516)
 label(545,t('Measured runtime   /   completed trial only','Durées mesurées   /   essai complet seulement'))
 for j,(v,name) in enumerate(zip([244.43,58.28,16.46],[t('elapsed seconds','secondes écoulées'),t('main CPU seconds','secondes CPU du processus'),t('child CPU seconds','secondes CPU des sous-processus')])):
  x=L+176*j;txt(x,580,num(v,2),23,'T',TEAL);txt(x,600,name,9.1,'B',INK,maxw=162)
 callout(627,t('The missing cost evidence','Coûts qui restent à établir'),t('The 350 TEST per licence cover assumed resource costs only. Actual inference, development, retries, energy and human support costs are unknown. No external payment or enforceable transfer of intellectual property was observed.','Les 350 TEST par licence correspondent à une estimation. Les coûts réels d’inférence, de développement, de reprise, d’énergie et de soutien humain restent inconnus. Aucun paiement externe ni transfert opposable de propriété intellectuelle n’a été observé.'),105)
 c.showPage()
def history():
 head(5,t('04   /   Lineage','04   /   Provenance'),t('Two releases, one set of cases','Deux versions, les mêmes cas'),t('Each Connected 014 release reproduced the same eight financial histories. The four matched pairs show when added commercial options helped and when they made no difference.','Les deux versions de Connected 014 reproduisent les huit mêmes historiques financiers. Les quatre paires permettent de voir dans quels cas l’élargissement de l’offre a amélioré le résultat.'))
 for i,(a,b) in enumerate([('2 212' if fr else '2,212',t('financial entries','écritures financières')),('121',t('orders settled','commandes réglées')),('5',t('refunds','remboursements')),('99',t('reserves opened','réservations de fonds'))]):
  x=L+i*132;txt(x,239,a,25,'T',TEAL);txt(x,260,b,10,'B')
 label(297,t('Modeled profit per business   /   USD','Bénéfice modélisé par entreprise   /   $ US'))
 rows=[]
 for prefix,title in zip(['2610301901-central','2610301902-central','2610301903-delayed_and_expensive','2610301903-weak_channel'],[t('Central A','De référence A'),t('Central B','De référence B'),t('Costly delays','Retards coûteux'),t('Weak channel','Faible diffusion')]):
  pair=[hist[0]['worlds'][prefix+'-'+a] for a in ('baseline','growth')]
  p,q=[x['profit']/1e6 for x in pair]
  rows.append([title,num(p,6),num(q,6),num(q-p,6)])
 table(312,[t('Condition','Contexte'),t('Baseline','Base'),t('Growth','Expansion'),t('Difference','Écart')],rows,[0,265,392,513],28)
 para(485,t('In central case A, the growth business collected 1,153.366125 modeled dollars and incurred 453.453297 in expenses. The closing cash of 5,699.912828 includes 5,000 in opening capital. After working capital and late-debit protection, 4,439.346703 remained available. Unrestricted earnings were 699.912828.','Dans le scénario A, l’entreprise en expansion a encaissé 1 153,366125 dollars modélisés et engagé 453,453297 de frais. La trésorerie finale de 5 699,912828 inclut les 5 000 de départ. Après déduction du fonds de roulement et de la provision pour débits tardifs, il reste 4 439,346703 disponibles, dont 699,912828 de bénéfices libres.'),size=11.3,leading=15.8,limit=561)
 para(584,t('For each version, we checked 16 release files and every financial entry. The original software also revalidated 104 registered jobs. In the later default stress test, each strategy lost 84.718093 modeled dollars. No customer paid real money.','Chaque version a fait l’objet d’un contrôle des 16 fichiers et des écritures. Le logiciel d’origine a revérifié 104 tâches. Un essai de défaut ultérieur indique une perte de 84,718093 dollars modélisés par stratégie. Aucun client n’a versé d’argent réel.'),size=11.3,leading=15.8,limit=632)
 callout(650,t('Historical failure retained   /   Completion 015','Échec historique conservé   /   Completion 015'),t('The prior confirmation used 1,416.974 CPU seconds against 600 allowed. A successful financial replay leaves that resource result unchanged.','La confirmation antérieure a utilisé 1 416,974 secondes de calcul sur les 600 prévues. La vérification des comptes ne modifie pas ce dépassement.'),82)
 c.showPage()
def procurement():
 head(6,t('05   /   Incentives','05   /   Incitations'),t('Check every eligible offer','Examiner chaque offre admissible'),t('A provider’s minimum wage is only one constraint. The purchaser must cover the full team, the work and the cost of a retry. An affordable second choice can rescue a viable service.','Le salaire minimal d’un prestataire n’est qu’une contrainte. L’acheteur doit financer toute l’équipe, le travail et une reprise éventuelle. Une deuxième offre abordable peut sauver la commande.'))
 q=dev['cash_grid']['witness'];stats=dev['cash_grid']['grid']
 label(210,t('One budget of 510 model units   /   MU','Un budget de 510 unités de modèle   /   UM'))
 for i,(name,key) in enumerate([(t('First offer','Offre initiale'),'first'),(t('Alternative','Autre offre'),'fallback')]):
  y=234+54*i
  total=q[key]['gross']+q['cost_ex_wages']+q['held_for_retry']
  txt(L,y+12,name,10.6,'B')
  x=L+88
  for value,color in [(q[key]['gross'],TEAL),(q['cost_ex_wages'],MUTED),(q['held_for_retry'],'#977945')]:
   box(x,y,value*.67,17,color)
   if value>20:txt(x+value*.335,y+12,str(value),9.4,'M',IVORY,'center')
   x+=value*.67
  txt(R,y+12,num(total),12,'M',RED if total>510 else TEAL,'right')
  rule(L+88+510*.67,y-4,L+88+510*.67,y+22,NAVY,1.1)
 txt(L,331,t('Team pay in green    /    Other costs in blue    /    18 MU held for retry in gold','Équipe en vert    /    Autres frais en bleu    /    Réserve de 18 UM en or'),9.1,'M',MUTED)
 para(366,t(f"Considering alternatives raised feasible decisions from {num(stats['first_only'])} to {num(stats['minimum'])} in {num(stats['considered'])} cash tests. Minimum spending saved {num(stats['first_affordable_spend']-stats['minimum_spend'])} MU against the first affordable choice, but consumed {num(stats['minimum_resource']-stats['first_affordable_resource'])} more resource units. Buyer savings and joint welfare can diverge.",f"L’examen des autres offres fait passer les choix réalisables de {num(stats['first_only'])} à {num(stats['minimum'])} sur {num(stats['considered'])} essais de trésorerie. Minimiser le prix économise {num(stats['first_affordable_spend']-stats['minimum_spend'])} UM par rapport à la première offre abordable, mais mobilise {num(stats['minimum_resource']-stats['first_affordable_resource'])} unités de ressources de plus. Les intérêts de l’acheteur et de l’ensemble peuvent diverger."),size=11.5,leading=16,limit=437)
 rule(L,456,R,456);label(480,t('Where the guarantee ends','Limites de la garantie'))
 para(506,t(f"The finite wage test examined {num(check['deviations'])} deviations under declared detection rates and controller identities. The smallest honest worker surplus was 35 MU. This bound applies to the specified actions only.",f"Le test salarial couvre {num(check['deviations'])} écarts possibles selon les taux de détection et les responsables déclarés. Le surplus minimal d’un travailleur honnête atteint 35 UM. La garantie se limite aux actions étudiées."),limit=559)
 para(578,t('In a separate critical-price auction, coordinated bidding paid in 42 of 192 cases. No individual bidder gained by acting alone in 192 comparable cases. At 30% detection a false challenge could also pay.','Dans une enchère au prix critique, deux soumissionnaires ont pu tirer profit d’une entente dans 42 cas sur 192. Aucun écart individuel n’était rentable sur 192 cas. À 30 % de détection, une fausse contestation pouvait aussi rapporter.'),limit=632)
 callout(652,t('Use in procurement','Consigne d’achat'),t('Fund review regardless of verdict. Do not rely on the modeled guarantee if common control, hidden costs or impaired detection remain unresolved.','Financer la vérification quelle que soit la conclusion. Écarter la garantie du modèle si un contrôle commun, des frais cachés ou une détection affaiblie restent possibles.'),80)
 c.showPage()
def reinvest():
 head(7,t('06   /   Reinvestment','06   /   Réinvestissement'),t('When waiting wins','Quand il vaut mieux attendre'),t('On 48 new synthetic paths, ordinary operation lost 4,046 model units in total. It lost money on 47 paths. Declining to enter was the strongest tested policy under these conditions.','Sur 48 trajectoires synthétiques inédites, l’exploitation courante a perdu 4 046 unités de modèle au total. Elle était déficitaire dans 47 cas. Dans ces conditions, la meilleure stratégie testée était de s’abstenir.'))
 label(215,t('Profit across paired paths   /   model units','Bénéfice sur les trajectoires appariées   /   unités de modèle'))
 rows=[]
 for key,name in zip(['abstain','ordinary','commerce','tool','joint','fixed90','adaptive','greedy'],[t('Decline','Abstention'),t('Ordinary','Exploitation courante'),t('Commerce only','Ventes seulement'),t('Tool only','Outil seulement'),t('Joint','Ventes et outil'),t('Fixed 90%','Taux fixe de 90 %'),t('Adaptive','Adaptation à la demande'),t('Greedy selection','Sélection gloutonne')]):
  rows.append([name]+[num(x['test'][key]['profit']) for x in [study,sense['0'],sense['200'],sense['400']]])
 table(231,[t('Policy','Stratégie'),t('Initial','Initial'),t('New set','Autre série'),'+200','+400'],rows,[0,256,338,432,513],25,10.1)
 para(489,t('The first test produced 27 accepted orders in ordinary operation. Sales of 14,113 MU included 3,196 still due. Cash collected was 10,917 against total cost of 18,159. Fees alone never covered the modeled cost of network security.','La première série comptait 27 commandes acceptées. Sur 14 113 UM de ventes, 3 196 restaient à recevoir. Les encaissements atteignaient 10 917 UM, les coûts 18 159. Les frais perçus ne couvraient jamais à eux seuls le coût modélisé de la sécurité du réseau.'),size=11.3,leading=15.7,limit=553)
 para(575,t('The follow-up used fresh seeds, shifting customer value, price ceiling and price together. At +200 MU, ordinary operation beats joint investment by 3,081. At +400, adapting to demand leads. No field evidence shows customers would pay either premium.','La deuxième série utilise de nouveaux tirages. La valeur pour le client, son plafond et le prix augmentent ensemble. À +200 UM, l’exploitation courante devance l’investissement conjoint de 3 081 UM. À +400, l’adaptation l’emporte. Aucun client n’a confirmé ces prix.'),size=11.3,leading=15.7,limit=631)
 callout(652,t('What to retain','Ce qu’il faut retenir'),t('Reuse the working procedure. Require an incremental benefit before buying more capacity. The model does not establish recursive improvement.','Réutiliser la méthode éprouvée. Exiger un gain supplémentaire avant d’acheter de la capacité. Le modèle n’établit aucune amélioration récursive.'),80)
 c.showPage()
def scale():
 head(8,t('07   /   Scenario','07   /   Scénario'),t('What would scale require?','Que faudrait-il pour grandir ?'),t('One hypothetical service starts with US$50,000. The fast case assumes AGI in 2027 and ASI in 2029. Delays, competition and resource shortages change the result. These dates are assumptions.','Un seul service hypothétique démarre avec 50 000 $ US. Le scénario rapide suppose une intelligence artificielle générale en 2027 et une superintelligence en 2029. Les dates et les conditions sont hypothétiques.'))
 label(212,t('Annual modeled profit   /   USD','Bénéfice annuel modélisé   /   $ US'))
 lx=97;dx=58
 for v in [-10000,0,20000,40000,60000]:
  y=348-v/500;rule(lx,y,lx+dx*7,y,GRID if v!=0 else MUTED)
  txt(lx-8,y+3,num(v),8.3,'M',MUTED,'right')
 for n in range(8):txt(lx+n*dx,389,str(2027+n),8,'M',MUTED,'center')
 for case,col,name in zip(cases,[TEAL,'#96702E','#5073AA',RED,'#7E6795'],[t('Fast','Rapide'),t('Delay','Retard'),t('Slow','Lent'),t('Adverse','Défavorable'),t('Stall','Stagnation')]):
  points=[(lx+dx*j,348-z['profit']/500) for j,z in enumerate(case['years'])]
  for (x,y),(x2,y2) in zip(points,points[1:]):rule(x,y,x2,y2,col,1.7)
  for x,y in points:dot(x,y,1.6,col)
  x,y=points[-1]
  target={'FAST':y,'DELAY':327,'ADVERSE':342,'SLOW':356,'STALL':370}[case['case']]
  rule(x+2,y,x+9,target,col,.7)
  txt(x+12,target+2,num(case['years'][-1]['profit']),8.3,'M',col)
  ix=cases.index(case)
  x=L+ix*103;dot(x+4,411,3,col);txt(x+13,414,name,9.8,'B',col)
 para(447,t('In the fast case, 900 reviews and 5,400 settlement operations cap 2034 volume at 900 attempts. With 855 accepted at US$270 each, collections reach US$230,850. Spending of US$174,000 includes US$12,000 fixed, plus US$180 per attempt. Profit is US$56,850.','Dans le scénario rapide, 900 examens et 5 400 opérations de règlement limitent le volume à 900 essais en 2034. À 270 $ US par livraison, les 855 acceptations rapportent 230 850 $ US. Le coût de 174 000 $ US inclut 12 000 $ US de frais fixes et 180 $ US par essai. Le bénéfice atteint 56 850 $ US.'),size=11.1,leading=15.3,limit=520)
 para(542,t('Compare the US$13,940 earned in the first two years with the hypothetical cumulative AGI opportunity of US$15 quadrillion. The ratio is 9.29 × 10^−13. Compare 2034 profit separately with one million times a US$128 trillion annual economy. That ratio is 4.44 × 10^−16. Neither ratio estimates market share.','Le bénéfice cumulé des deux premières années, 13 940 $ US, représente 9,29 × 10^−13 d’un potentiel hypothétique de 15 millions de milliards de dollars américains. En 2034, si la production mondiale annuelle de 128 000 milliards de dollars américains est multipliée par un million, le rapport atteint 4,44 × 10^−16. Ces rapports ne mesurent pas une part de marché.'),size=11.1,leading=15.3,limit=621)
 callout(635,t('US$3 billion benchmark','Point de comparaison de 3 milliards de dollars US'),t('At the same economics, at least 39,215,846 attempts per year would be required before capacity limits. No such volume, buyers, funding or review system has been demonstrated.','Aux mêmes conditions, il faudrait au moins 39 215 846 essais par année, avant même les contraintes de capacité. Le volume de commandes, le financement et les moyens de vérification nécessaires restent à démontrer.'),97)
 c.showPage()
def guide():
 head(9,t('08   /   Decision','08   /   Décision'),t('Keep the tool. Test demand.','Conserver l’outil. Tester la demande.'),t('Use the recovery procedure internally. A paid offer makes sense only where a participant values disconnected recovery above the cost of standard tools and occasional retrieval.','Utiliser la méthode à l’interne. Une offre payante se justifie seulement si la récupération hors ligne vaut davantage pour le participant que les outils courants et un téléchargement occasionnel.'))
 for i,(heading,body) in enumerate([
 (t('Restore a batch','Rétablir un lot'),t('Begin with H05, then H10 and H15. Verify the manifest before use. Keep repair data separate. With two missing records in one batch, retrieve another original before trying again.','Commencer par H05, puis passer à H10 et à H15. Vérifier le manifeste. Garder les données de réparation à part. Si deux fichiers d’un lot manquent, récupérer un autre original avant toute reprise.')),
 (t('Verify before releasing funds','Vérifier avant de débloquer les fonds'),t('Bind the work, outcome, cost and proof to the original order. Obtain an independent review and sponsor acceptance. Recover the original receipt after a lost confirmation. Never fund a second order from that same receipt.','Relier le travail, le résultat, les coûts et les preuves à la commande initiale. Obtenir une vérification indépendante et l’acceptation du donneur d’ordre. Si la confirmation manque, retrouver le reçu original. Ne jamais le réutiliser.')),
 (t('Authorize one field comparison','Autoriser un essai comparatif sur le terrain'),t('Before any outreach, authorize a pilot with one consenting operator. Specify the recovery target, rights, funded ceiling, review and refund terms. Measure avoided downtime, transfer and support against the cheapest complete alternative. Decline if the net benefit is insufficient.','Avant toute démarche, prévoir un essai avec un exploitant volontaire. Fixer l’objectif de reprise, les droits, le plafond financé et les modalités de vérification et de remboursement. Comparer les interruptions évitées, les transferts et le soutien à la solution complète la moins chère. Renoncer si le gain net est insuffisant.'))]):
  y=210+i*113;txt(L,y+4,str(i+1).zfill(2),20,'T',TEAL);txt(L+47,y,heading,13,'B');para(y+21,body,L+47,WIDTH-47,11.1,14.8,INK,limit=y+96)
 rule(L,548,R,548);label(571,t('Primary sources and scenarios   /   click to open','Sources et scénarios   /   liens cliquables'))
 sources=[(t('Connected 014 releases','Versions Connected 014'),fly+'releases/tag/connected014-'+load('flywheel.json')['baseline_commit']),('TEST-Y  ·  H15',files['source']),('TOKENOGENESIS  ·  #449',sov+'pull/449'),(t('Later default test','Essai de défaut ultérieur'),fly+'pull/661#issuecomment-8243501254'),('AI 2027','https://ai-2027.com/'),('Situational Awareness','https://situational-awareness.ai/from-gpt-4-to-agi/')]
 for i,(s,url) in enumerate(sources):
  x=L+266*(i%2);y=598+(i//2)*25
  txt(x,y,s,10.3,'B',TEAL);txt(x+232,y,'+',12,'M',TEAL)
  rule(x,y+6,x+244,y+6);c.linkURL(url,(x,H-y-6,x+244,H-y+12),relative=0,thickness=0)
 para(680,t('Reproduction files include the technical acceptance rules, the frozen inventory and the financial replay code. The economic scenarios remain separate from native settlement. Neither the Constitution nor operational launch conditions change.','Les fichiers de reproduction comprennent les critères techniques, l’inventaire figé et le code de vérification des comptes. Les scénarios économiques demeurent distincts du règlement natif. La Constitution et les conditions de lancement restent inchangées.'),size=10.8,leading=14.6,color=MUTED,limit=733)
 c.showPage()
for fr in [False,True]:
 c=canvas.Canvas(str(D/(('Preview-' if args.preview else '')+'Productive-Economy-'+('FR' if fr else 'EN')+'.pdf')),pagesize=(W,H),pageCompression=1,invariant=True)
 c.setTitle(t('The First Productive Economy','La première économie productive'))
 c.setAuthor('ALPHA GENESIS FLYWHEEL × SOVEREIGN')
 for f in [front,distribution,settlement,costs,history,procurement,reinvest,scale,guide]: f()
 c.save()

