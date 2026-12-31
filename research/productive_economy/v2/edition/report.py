"""Render the paired, deterministic field reports from local artwork and fonts."""
from pathlib import Path
import sys, io, json, math, re
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics as m
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from fontTools.ttLib import TTFont as Font
from PIL import Image
D=Path(__file__).resolve().parent
for n in ['Serif','Italic','Sans','Bold']:
 f=Font(D/'fonts'/(n+'.woff'));f.flavor=None;b=io.BytesIO();f.save(b);b.seek(0);m.registerFont(TTFont(n,b))
W,H=630,930
L=52;R=W-L;A=R-L
ink='#291938';brass='#8B5321';light='#E5D8C5';green='#006859';red='#9A3729';paper='#FCF9F2';quiet='#54485A';gold='#FFDB93'
def t(a,b):return b if fr else a
def width(s,f,z):return m.stringWidth(s,f,z)
def tx(x,y,s,f='Sans',z=13,col=ink,align=0,cap=0):
 if cap:z=min(z,cap*1./max(1,width(s,f,1)))
 if 'Ω' in s:f='Serif';z+=1.3
 assert all(ord(ch) in m.getFont(f).face.charWidths for ch in s),(s,f)
 w=width(s,f,z);x=x-align*w
 if x<0 or x+w>W+0.5 or y>=H:raise ValueError((i,x,y,s))
 c.setFillColor(HexColor(col));c.setFont(f,z);c.drawString(x,H-y,s)
def box(x,y,w,h,col):
 c.setFillColor(HexColor(col));c.rect(x,H-y-h,w,h,fill=1,stroke=0)
def line(x,y,u,v,col=light,size=.7):
 c.setStrokeColor(HexColor(col));c.setLineWidth(size);c.line(x,H-y,u,H-v)
def dot(x,y,s,col):
 c.setFillColor(HexColor(col));c.circle(x,H-y,s,stroke=0,fill=1)
def art(n,y,h,pos=.5):
 p=D/'art'/(n+'.jpg');a,b=Image.open(p).size;k=max(W/a,h/b)
 c.saveState();clip=c.beginPath();clip.rect(0,H-y-h,W,h);c.clipPath(clip,stroke=0)
 c.drawImage(str(p),(W-a*k)/2,H-y-h-(b*k-h)*(1-pos),width=a*k,height=b*k);c.restoreState()
def prose(y,s,z=13.8,x=L,w=A,f='Sans',col=ink,ld=None):
 lines=[];cur=''
 for word in s.split(' '):
  trial=(cur+' '+word).strip()
  if width(trial,f,z)>w:lines.append(cur);cur=word
  else:cur=trial
 if cur:lines.append(cur)
 for ln in lines:
  assert width(ln,f,z)<=w+.1,ln
  tx(x,y,ln,f,z,col);y+=ld or z*1.41
 return y
def label(y,s):tx(L,y,s.upper(),'Bold',10.4,brass,cap=A)
def block(y,s,p):
 label(y,s);return prose(y+25,p)+20
def note(y,p):
 line(L,y,R,y);end=prose(y+21,p,11.6,col=quiet)
 assert end<885,(i,end,p[:50])
def start(s,title,image='',h=0):
 global i
 i+=1;box(0,0,W,H,paper);c.bookmarkPage('page'+str(i));c.addOutlineEntry(title,'page'+str(i));tx(L,35,'ALPHA GENESIS FLYWHEEL Ω    ×    SOVEREIGN Ω','Bold',9.2,ink)
 tx(R,35,'II    /    '+t('FIELD REPORT','RAPPORT D’ESSAI'),'Bold',9.2,ink,1);line(L,49,R,49)
 if image:art(image,62,h)
 label(87+h,'%02d     /     '%(i-1)+s);tx(L,138+h,title,'Serif',43,ink,cap=A)
 tx(L,900,t('The productive economy','L’économie productive'),'Italic',15,ink)
 tx(R,900,f'{i:02d}   /   14','Bold',10.5,ink,1);line(L,877,R,877)
 return h+178
def end():c.showPage()
def big(y,p):return prose(y,p,22.8,f='Serif',ld=26)+16
def grid(y,cols,rows,stops,dy=32):
 for a,text in enumerate(cols):tx(stops[a],y,text,'Bold',10.6,brass,1 if a else 0)
 line(L,y+10,R,y+10,brass)
 for r in rows:
  y+=dy
  for a,text in enumerate(r):tx(stops[a],y,text,'Bold' if a==0 else 'Sans',13,ink,1 if a else 0)
  line(L,y+10,R,y+10)
 return y+45
def bars(y,rows,maxi,x=310,span=171):
 for k,(name,val,text) in enumerate(rows):
  tx(L,y,name,'Sans',12.4,ink,cap=x-L-82)
  v=span*val/maxi
  box(x+min(0,v),y-9,max(.1,abs(v)),9,green if val>0 else red)
  line(x,y-15,x,y+6,quiet);tx(R,y,text,'Bold',12.7,ink,1);y+=30
 return y+13
def report():
 global i;i=1
 c.setTitle(t('The productive economy','L’économie productive')+'   /   II')
 c.setAuthor('MONTREAL.AI');c.setSubject(t('Isolated research and economic decision tests','Recherche en milieu isolé et essais économiques'))
 art('cover',0,H);tx(L,46,'ALPHA GENESIS FLYWHEEL Ω    ×    SOVEREIGN Ω','Bold',10.5,gold)
 tx(R,46,'II','Serif',20,gold,1);line(L,62,R,62,brass)
 tx(L,132,t('The productive','L’économie'),'Serif',66,paper)
 tx(L,192,t('economy','productive'),'Italic',67,gold)
 tx(L,226,t('How useful work can fund the next order','Quand un travail utile finance la commande suivante'),'Sans',13.4,paper)
 c.bookmarkPage('cover');c.addOutlineEntry(t('Cover','Couverture'),'cover')
 end()
 y=start(t('Executive finding','Synthèse'),'Deux fichiers disparaissent.' if fr else 'Two files go missing.','hero',261)
 y=big(y,t('An archive has lost two files and the network is down. Can a small repair packet reconstruct both originals?','Deux fichiers manquent aux archives. Le réseau est en panne. Un petit fichier de réparation peut-il restituer les deux originaux?'))
 y=prose(y,t('ALPHA builds the packet. A separate program verifies the recovered bytes against an inventory fixed before delivery. SOVEREIGN reserves the payment and records its settlement. Two licence purchases then finance two further orders.','ALPHA crée le fichier. Un programme distinct compare les données rétablies à un registre fixé avant la livraison. SOVEREIGN réserve le montant et consigne le règlement. Deux achats de licences financent ensuite deux autres commandes.'))+29
 for x,n,cap in [(L,'138 / 138',t('pairs recovered','paires rétablies')),(257,'3',t('orders settled','commandes réglées')),(437,'2',t('licence-funded orders','réinvestissements'))]:
  tx(x,y+15,n,'Serif',36,green);tx(x,y+36,cap,'Bold',11.4)
 y=prose(y+81,t('The repairs are real. The payments used valueless TEST under one operator. The evidence supports a narrow offline use case. Direct retrieval used fewer bytes for all 138 pairs. Commercial profit remains unproven.','La réparation fonctionne. Les paiements ont utilisé des unités TEST sans valeur sous le contrôle d’un même exploitant. Le téléchargement a exigé moins de données pour les 138 paires. La rentabilité commerciale reste à établir.'))+8
 note(y,t('31 December 2026   /   Internal research. No external buyer or authority to spend.','31 décembre 2026   /   Recherche interne. Aucun acheteur externe ni pouvoir de dépenser.'));end()
 y=start(t('Operating decision','Décision opérationnelle'),t('When to turn down the work','Quand décliner une commande'))
 y=big(y,t('Start with the archive custodian’s constraint. The best possible sale may be no sale at all.','Le choix dépend des contraintes du responsable des archives. Renoncer à la vente peut être la meilleure décision.'))
 stages=[
 ('01',t('Can the originals be retrieved?','Les originaux sont-ils accessibles?'),t('If a trusted source is available in time, fetch only what is missing. It moved fewer compressed bytes for all 138 pairs tested.','Si une source fiable répond à temps, récupérer les seuls fichiers manquants. Pour les 138 paires, cette solution transfère moins de données compressées.')),
 ('02',t('What must survive?','Que faut-il préserver?'),t('For two losses without a network, keep the repair packet apart from the files and preserve its trusted inventory. For wider damage, choose a separate full backup.','Pour deux pertes hors ligne, conserver le fichier de réparation séparément et protéger le registre de référence. En cas de pertes plus étendues, choisir une sauvegarde complète distincte.')),
 ('03',t('Will the buyer fund it voluntarily?','Le client veut-il financer le service?'),t('Check downtime, rights, alternatives, available funds, review capacity and remedies. Compare every qualified provider, including reuse and the option to decline.','Vérifier le coût de l’arrêt, les droits, les solutions de rechange, les fonds, la capacité de contrôle et les recours. Comparer tous les prestataires admissibles et envisager la réutilisation ou le refus.')),
 ('04',t('Who can authorize payment?','Qui peut autoriser le règlement?'),t('The intake tool can recommend a method. Only a funded order within existing authority can bind resources. A review alone does not release money.','L’outil recommande une méthode. Seule une commande financée et dûment autorisée engage les ressources. Un avis favorable ne suffit pas à déclencher le paiement.'))]
 for num,h,p in stages:
  tx(L,y+6,num,'Serif',25,brass);tx(105,y+3,h,'Bold',15,ink);y=prose(y+28,p,13.5,x=105,w=R-105)+28
 note(y,t('Executable decision   /   v2/economy/lead.py. The sample proposes ordinary automation with zero spending authority. Check the unique funding reference again at reservation.','Décision exécutable   /   v2/economy/lead.py. L’exemple recommande le logiciel existant sans autoriser de dépense. Vérifier à nouveau la référence de financement lors de la réservation.'));end()
 y=start(t('Delivery','Livraison'),t('Proof of repair','La preuve du rétablissement'),'proof',245)
 y=prose(y,t('We compressed each file separately. Two parity rows cover the largest and second-largest streams. Past the second length, only one file can contribute. The decoder checks possible owners of the tail against the committed fingerprints.','Chaque fichier est compressé séparément. Les deux rangées de parité ont les longueurs des deux plus grands fichiers compressés. Au-delà de la seconde longueur, un seul fichier contribue. Le décodeur vérifie à quel fichier appartient ce segment en consultant les empreintes convenues.'))+23
 y=grid(y,[t('Cohort','Lot'),t('Files','Fichiers'),t('Pairs','Paires'),t('Decision','Usage')],[('A','11','55',t('Development','Mise au point')),('B','8','28',t('Fresh source','Nouveau code')),('C','11','55',t('Fresh source','Nouveau code'))],[L,216,337,R],29)
 y=prose(y,t('Independent JavaScript recovered every missing pair without seeing the lost bytes. The Python suite also restored 30 single losses, 138 mixed cases and 138 double corruptions. It refused 386 triple losses and nine malformed cases.','Le programme JavaScript distinct a rétabli toutes les paires sans accès aux données perdues. Les essais Python ont aussi rétabli 30 pertes simples, 138 cas mixtes et 138 doubles altérations. Ils ont rejeté 386 pertes triples et neuf cas mal formés.'))+11
 note(y,t('First edition   /   All 31 single losses recovered. All 580 double losses refused. Online retrieval used fewer bytes in 28 of 31 cases and tied in three.','Première édition   /   31 pertes simples rétablies et 580 pertes doubles refusées. Le téléchargement a exigé moins de données dans 28 cas sur 31 et autant dans trois cas.'));end()
 y=start(t('Challengers','Solutions concurrentes'),t('When fewer bytes cost more','Le coût des octets économisés'))
 y=prose(y,t('On A, equal rows with Zstandard beat our packet by 884 bytes. On B and C together, variable rows with zlib used 39,585 bytes against 45,066 for equal zlib rows. Switching the variable rows to bzip2 retrospectively reduced the total to 36,114.','Sur A, les rangées égales avec Zstandard ont fait mieux de 884 octets. Sur B et C réunis, les rangées inégales avec zlib ont exigé 39 585 octets, contre 45 066 à rangées égales. En remplaçant ensuite zlib par bzip2, on est passé à 36 114 octets.'))+22
 label(y,t('New test E   /   Seven public wallet files, bytes','Nouvel essai E   /   Sept fichiers publics du portefeuille, en octets'))
 rows=[('bzip2',18832),('xz',19260),('Zstandard 19',19283),('zlib',20494),(t('Best full backup','Sauvegarde complète'),23814)]
 for name,n in rows:
  y+=33;tx(L,y,name,'Bold',12.5);box(207,y-10,n/24000*295,10,green if n==18832 else '#735889');tx(R,y,f'{n:,}'.replace(',',t(',',' ')),'Bold',13,ink,1)
 y=big(y+54,t('An 8.11% reduction in bytes required 48% more CPU time to build and verify the packet.','Réduire la taille de 8,11 % a exigé 48 % plus de temps processeur pour produire et vérifier le fichier.'))
 y=prose(y,t('Median CPU time rose from 1.840 to 2.725 seconds over three paired runs. At C$10 per GB, the smaller file wins after 16 copies on an equipped host. With initial adaptation, experiments and installation, the threshold rises to 121,169 copies. Sending the extra 5,478 bytes of code to each user erases the gain.','Sur trois essais appariés, le temps médian est passé de 1,840 à 2,725 secondes. À 10 $ CA le Go, il faut 16 copies sur un poste équipé pour tirer parti du fichier plus petit. Avec l’adaptation, les essais et l’installation, il en faut 121 169. Transmettre les 5 478 octets de code à chaque personne annule le gain.'))+15
 note(y,t('Conditional comparison   /   C$1 per CPU hour, 100 W, C$0.15 per kWh and C$2 for adaptation. Common costs cancel. E has no payment. See work/cost.json and e_timings.json.','Comparaison conditionnelle   /   1 $ CA l’heure processeur, 100 W, 0,15 $ CA le kWh et 2 $ CA d’adaptation. Les frais communs s’annulent. Aucun paiement pour E. Voir work/cost.json et e_timings.json.'));end()
 y=start(t('Native sequence','Séquence native'),t('Follow the payment','Suivre le paiement'))
 y=big(y,t('The first order opens through HARNESS. Two licences on the tool verified in A fund B and C in sequence.','La première commande passe par HARNESS. Deux licences sur l’outil vérifié à l’étape A financent successivement B et C.'))
 y=prose(y,t('Each row follows a different order in the same 56-block trial. H denotes the block height. A native reservation precedes production. A separate check precedes sponsor acceptance. Only the original settlement counts as payment.','Chaque ligne suit une commande du même essai de 56 blocs. H indique la hauteur du bloc. La réservation précède la production. Un contrôle distinct précède l’acceptation du commanditaire. Seul le règlement initial compte comme paiement.'))+24
 stops=[L,183,304,425,566]
 for x,name in zip(stops,[t('Job','Lot'),t('Fund','Réserver'),t('Review','Vérifier'),t('Accept','Accepter'),t('Pay','Régler')]):tx(x,y,name.upper(),'Bold',10,brass,0 if x==L else .5)
 for j,(a,vals,txt) in enumerate([('A',[1,4,9,10],t('2,000 TEST   /   Initial packet','2 000 TEST   /   Premier fichier')),('B',[15,22,28,29],t('3,500 TEST   /   Appeal after reviewer silence','3 500 TEST   /   Appel en l’absence de réponse')),('C',[33,38,43,56],t('3,500 TEST   /   Collection after recovery','3 500 TEST   /   Paiement après rétablissement'))]):
  y+=53;tx(L,y+8,a,'Serif',27,ink);line(183,y,566,y,brass,1.2)
  for k,x in enumerate(stops[1:]):
   dot(x,y,20,green if k==3 else ink);tx(x,y+4,'H'+str(vals[k]),'Bold',11,paper,.5)
  tx(102,y+42,txt,'Sans',12.4);y+=40
 y=block(y+58,t('The adverse control   /   D','Le contre-exemple   /   D'),t('We changed a single byte. The checker rejected delivery, the reviewer received 90 TEST at H54 and the buyer recovered 64 at H55. The producer received zero.','Un seul octet a été modifié. Le contrôle a rejeté la livraison. Le vérificateur a reçu 90 TEST à H54 et le client a récupéré 64 TEST à H55. Le prestataire n’a rien reçu.'))
 note(y,t('Evidence   /   native/summary.json and the signed seals. A reviewer can reject work without forfeiting the fixed fee for a completed report.','Preuves   /   native/summary.json et blocs scellés. Un avis défavorable ne prive pas le vérificateur de la rémunération fixe prévue pour son rapport.'));end()
 y=start(t('Reinvestment','Réinvestissement'),t('Could the next job start?','Pouvait-on poursuivre?'),'new',236)
 y=prose(y,t('Before each licence sale the seller had less unrestricted liquidity than the next order required. Holding all other events fixed, removing that sale prevents the next reservation under the stated budget.','Avant chaque vente de licence, le solde libre ne suffisait pas à financer la commande suivante. Toutes choses égales par ailleurs, sans la vente, le budget aurait empêché la réservation.'))+25
 y=grid(y,[t('Next','Suite'),t('Free before','Solde libre'),t('Licence received','Licence encaissée'),t('Reserved','Réservation')],[('B','745',t('H13    +6,400','H13    +6 400'),t('H15    3,500','H15    3 500')),('C',t('3,036','3 036'),t('H31    +6,400','H31    +6 400'),t('H33    3,500','H33    3 500'))],[L,234,418,R],34)
 y=prose(y,t('Each nonexclusive right carries a 50 TEST refund. The seller ends with 6,430, including 700 for expenses and 400 in conditional reserves. The controller restricts those amounts. Free funds of 5,330 include three opening units.','Chaque droit non exclusif donne lieu à un remboursement de 50 TEST. Le solde final de 6 430 comprend 700 pour les frais et 400 de réserves conditionnelles. Le contrôleur en restreint l’usage. Le solde disponible de 5 330 comprend trois unités initiales.'))+13
 note(y,t('All amounts in valueless TEST. The sale, allocation and payment move the same funds. The trial establishes no legal transfer outside this research setting.','Montants en TEST sans valeur. La vente, l’affectation et le paiement font circuler les mêmes fonds. L’essai n’établit aucun transfert de droits à l’extérieur du cadre de recherche.'));end()
 y=start(t('Conservation','Conservation'),t('One claim, one settlement','Une créance, un règlement'))
 y=big(y,t('An accepted claim survived a change of credentials, replacement of a validator and a missed deadline.','La créance acceptée a survécu au changement des justificatifs d’accès, au remplacement d’un validateur et au dépassement de l’échéance.'))
 y=prose(y,t('At H43 the sponsor accepted C. H44–46 recovered control and changed one validator. After a restart and the H52 deadline, reclaiming the accepted principal failed. At H56 the worker collected. A lost confirmation calls for a lookup using the full identifier.','Le commanditaire a accepté C à H43. De H44 à H46, l’accès a été rétabli et un validateur remplacé. Après le redémarrage et l’échéance de H52, la tentative de reprendre le capital accepté a échoué. À H56, le prestataire a été payé. En cas de confirmation perdue, rechercher l’identifiant complet.'))+18
 label(y,t('Reconstruction   /   TEST balances by origin','Reconstitution   /   Soldes en TEST par registre'))
 y=grid(y+36,[t('Flow','Mouvement'),'H42','H56'],[(t('Job reservations','Réservations'),t('9,165','9 165'),t('9,514','9 514')),(t('Paid for delivery','Livraisons réglées'),t('9,000','9 000'),t('9,000','9 000')),(t('Paid for reviews','Rapports rémunérés'),'0','360'),(t('Returned from escrow','Remboursements'),'165','154'),(t('Still in escrow','Sommes bloquées'),'0','0'),(t('Internal fees','Frais internes'),t('6,169','6 169'),t('6,208','6 208')),(t('Total conserved','Total conservé'),t('240,547','240 547'),t('240,547','240 547'))],[L,419,R],28)
 y=prose(y,t('The two origins are independent of TEST-Y. Each retains its own Genesis. Both balances reconcile without joining histories, netting obligations or valuing the assets in dollars.','Les deux registres ont chacun leur propre genèse, distincte de TEST-Y. Les comptes concordent sans fusion des historiques, compensation des obligations ni conversion en dollars.'),13.2)+10
 note(y,t('H56   /   12 signed refusals and one stale replay checked at the relevant parent states. Thirteen controller observations carry a different evidentiary weight.','H56   /   Douze refus signés et une répétition périmée vérifiés dans l’état antérieur pertinent. Les treize observations du contrôleur ont une portée distincte.'));end()
 y=start(t('Matched markets','Marchés appariés'),t('Ask before spending','Vérifier avant de dépenser'))
 y=prose(y,t('The first 96 simulated markets favoured abstention. Ordinary service lost C$189.55. We kept that result and tested a change on 96 fresh paths. Let buyers signal interest before paying to qualify each lead. Charge C$3 to set up screening and five cents for each inquiry.','Dans les 96 premiers marchés simulés, l’abstention a gagné. Le service courant a perdu 189,55 $ CA. Sur 96 nouvelles trajectoires, les clients ont pu signaler leur intérêt avant que l’on engage les frais de prospection. Le tri coûte 3 $ CA au départ et cinq cents par demande.'))+25
 label(y,t('Net result across the fresh paths   /   Conditional C$','Résultat net des nouvelles trajectoires   /   $ CA hypothétiques'))
 opts=[('Outreach','Prospection',-215.05),('Screen + veto','Tri et droit de veto',-354.75),('Screen + ordinary','Tri et outil courant',788.30),('Screen + greedy','Tri et sélection simple',788.30),('First fit','Premier admissible',664.30),('Acquire tool','Achat d’un outil',654.09),('Build tool','Création d’un outil',741.74),('Tool + capacity','Outil et capacité',423.68),('Decline','Abstention',0)]
 y=bars(y+37,[(t(a,b),v,f'{v:,.2f}'.replace('-', '−').replace('.',t('.',','))) for a,b,v in opts],800)
 y=big(y,t('Ordinary screening added 44 completions and C$1,003.35 against matched outreach.','À conditions égales, le tri a permis 44 livraisons de plus et amélioré le résultat de 1 003,35 $ CA.'))
 y=prose(y,t('Ordinary software completed 401 updates. Buying tools and capacity raised output to 435 but cut the net result to C$423.68. Screening improved 68 paths, hurt 27 and tied on one.','Le logiciel courant a réalisé 401 mises à jour. L’achat d’outils et de capacité a porté ce nombre à 435, mais ramené le résultat net à 423,68 $ CA. Le tri a amélioré 68 trajectoires, en a dégradé 27 et en a laissé une inchangée.'),13.3)+10
 note(y,t('Eight rounds per path. Each policy sees identical leads and shocks in a given market. The sum is a comparison score across alternatives. No funds can move between these paths.','Huit périodes par trajectoire. Chaque stratégie rencontre les mêmes demandes et les mêmes chocs sur un marché donné. Le total sert à la comparaison. Aucun fonds ne passe d’une trajectoire à l’autre.'));end()
 y=start(t('Liquidity','Liquidités'),t('How much can be spent?','Que reste-t-il en caisse?'))
 tx(L,y+37,t('C$1.90','1,90 $ CA'),'Serif',67,green)
 y=prose(y+83,t('This is the aggregate change in cash across the 96 paths. Only 36 finished with positive cash flow. The median was a loss of C$4.60.','C’est la variation globale de trésorerie sur les 96 trajectoires. Seules 36 ont dégagé des liquidités. La variation médiane était de −4,60 $ CA.'),16.2)+18
 rows=[('Earned','Produits acquis','9,477.70'),('Less complete costs','Moins les coûts complets','−8,689.40'),('Accounting result','Résultat comptable','788.30'),('Less outstanding claims','Moins les créances à recevoir','−786.40'),('Cash change','Variation de trésorerie','1.90')]
 y=grid(y,[t('Screened ordinary service','Service courant avec tri'),t('Conditional C$','$ CA hypothétiques')],[(t(a,b),t(s,s.replace(',',' ').replace('.',','))) for a,b,s in rows],[L,R],31)
 y=prose(y,t('Collections were C$8,691.30. The model tracked C$441.75 restricted and C$787.35 refunded separately. A one-cent increase on the same 453 starts turns the cash result into a C$2.63 deficit. Only nine of 24 sensitivity cases kept positive accrual results.','Les encaissements ont atteint 8 691,30 $ CA. Le modèle suit séparément 441,75 $ CA affectés et 787,35 $ CA remboursés. Un cent de plus pour chacune des 453 commandes lancées entraîne un déficit de trésorerie de 2,63 $ CA. Seuls neuf des 24 scénarios de sensibilité ont conservé un bénéfice.'))+21
 y=block(y,t('Rule for reinvestment','Règle de réinvestissement'),t('Use the least of unrestricted liquidity, net collected earnings after protections and the unspent authorization. Retain prior claims, review, appeal and recovery coverage on that path.','Retenir le moindre des trois montants suivants — liquidités libres, gains encaissés après réserves et solde autorisé. Préserver sur chaque trajectoire les créances, les contrôles, les recours et la capacité de rétablissement.'))
 note(y,t('Evidence   /   crosscheck/readback.json, economy/preflight.json and economy/stress.json.','Preuves   /   crosscheck/readback.json, economy/preflight.json et economy/stress.json.'));end()
 y=start(t('Cost and selection','Coûts et choix'),t('The price of one update','Le prix d’une mise à jour'))
 y=prose(y,t('We held the service outcome fixed and varied how it was produced. These break-even prices assume 20 starts, a size-two task, one active term and 88% success. The labour inputs use Montréal median hourly wages of C$32 and C$47.69, each multiplied by 1.5 for employer costs.','À résultat égal, nous avons fait varier le mode de production. Ces seuils supposent 20 démarrages, une tâche de taille deux, une période active et 88 % de réussite. Les salaires horaires médians à Montréal, soit 32 $ et 47,69 $ CA, sont multipliés par 1,5 pour tenir compte des charges.'))+24
 y=grid(y,[t('Production method','Mode de production'),t('Break-even C$','Seuil en $ CA')],[(t(a,b),t(s,s.replace('.',','))) for a,b,s in [('Skilled operator','Personnel qualifié','28.49'),('Operator with AI','Personnel assisté par IA','22.68'),('Existing software','Logiciel existant','17.54'),('Acquired capability','Outil acquis','15.86'),('Custom development','Développement sur mesure','16.38')]],[L,R],32)
 y=prose(y,t('Acquisition looks best if costs spread across 20 starts. In the cash study, a purchase is charged immediately and may never find enough work. Human and hybrid offers won no jobs at the original prices. Actual staff times and buyer prices remain unmeasured.','L’achat paraît avantageux sur 20 démarrages. Dans l’étude de trésorerie, sa dépense est immédiate et la demande peut manquer. Les offres humaines et hybrides n’ont obtenu aucune commande aux prix initiaux. Les temps de travail et les prix acceptés sur le terrain restent à mesurer.'))+23
 y=block(y,t('Same requirements for every method','Exigences communes'),t('Charge outreach, onboarding, research, production, inference, verification, retries, energy, infrastructure, support, maintenance, capital, security and recovery. Retain the full cost of failure and delays.','Compter la prospection, l’accueil, la recherche, la production, l’inférence, la vérification, les reprises, l’énergie, l’infrastructure, le soutien, l’entretien, le capital, la sécurité et le rétablissement. Inclure les échecs et les retards.'))
 note(y,t('Source   /   Job Bank, Montréal region, 2024–25. See economy/wages.json and README.md. Loading, minutes, role assignments and volume are assumptions.','Source   /   Guichet-Emplois, région de Montréal, 2024–2025. Voir economy/wages.json et README.md. Les charges, les durées, les rôles et le volume sont hypothétiques.'));end()
 y=start(t('Incentives','Incitations'),t('Who gains by cheating?','À qui profite la fraude?'))
 y=prose(y,t('Three suppliers each know their own cost. One unit is bought. We searched all 216 cost profiles and 217,080 deviations with bids and costs from one to six. A pair can share its gain. The table counts profiles with a profitable departure from truthful bidding.','Trois fournisseurs connaissent chacun leur coût. Une unité est achetée. Sur 216 profils, nous avons examiné 217 080 écarts possibles, avec des coûts et des offres de un à six. Deux fournisseurs peuvent partager leur gain. Le tableau dénombre les profils où il est rentable de taire son coût réel.'))+23
 y=grid(y,[t('Procurement rule','Règle d’achat'),t('Alone','Seul'),t('As a pair','À deux')],[(t('First price','Premier prix'),'125','199'),(t('Second price','Deuxième prix'),'0','165'),(t('Posted 4, fixed priority','Prix fixe de 4, ordre établi'),'0','60')],[L,427,R],31)
 y=prose(y,t('A posted price sacrifices some trades. A buyer with a known outside option can decline, but an inquiry can be false. Verify control and entitlement before counting demand. A second identity cannot demonstrate independent review.','Un prix fixe écarte certaines transactions. Un client qui connaît sa meilleure solution de rechange peut refuser. Une demande peut être fictive. Vérifier les liens de contrôle et le droit invoqué avant de compter la demande. Un second compte ne prouve pas l’indépendance.'))+26
 label(y,t('Gain from fake delivery and skipped review   /   cents','Gain tiré d’une fausse livraison sans contrôle   /   cents'))
 y=bars(y+36,[(t('30% detection','Détection à 30 %'),620,'+620'),(t('95% detection','Détection à 95 %'),-550,'−550')],620,353,150)
 y=prose(y,t('At least 65% detection makes this joint deviation strictly unattractive at integer percentages. Future business alone failed to deter deviation in 29 of 36 settings. A retainer does not prove effort.','À partir de 65 % de détection, la fraude concertée devient strictement désavantageuse dans la grille entière. La perspective de commandes futures n’a pas suffi dans 29 cas sur 36. Une indemnité de disponibilité ne prouve pas le travail accompli.'),13.3)+12
 note(y,t('Finite games   /   economy/strategy.json. The detection rate is an assumption. Real controller independence and effective rechecking remain open.','Jeux finis   /   economy/strategy.json. Le taux de détection est hypothétique. L’indépendance réelle et l’efficacité du second contrôle restent à démontrer.'));end()
 y=start(t('Capacity and scale','Capacité et échelle'),t('What limits growth?','Quels freins à la croissance?'))
 y=prose(y,t('The inherited FAST hypothesis places AGI in 2027 and ASI in 2029. Through 2028 its small service earns a conditional US$13,940 in net income. Against the cumulative US$15 quadrillion opportunity, that is a fraction of 9.29 × 10^(−13).','L’hypothèse FAST situe l’IA générale en 2027 et la superintelligence en 2029. Le petit service modélisé dégage 13 940 $ US de bénéfice cumulé à la fin de 2028. Par rapport à un potentiel de 15 millions de milliards de dollars américains, la fraction est de 9,29 × 10^(−13).'))+22
 y=grid(y,[t('Case','Scénario'),t('AGI / ASI','IAG / SIA'),t('2034 net US$','Résultat 2034 en $ US')],[(t(a,b),d,t(v,v.replace(',',' '))) for a,b,d,v in [('Fast','Rapide','2027 / 2029','56,850'),('Delayed','Retardé','2030 / 2034','8,970'),('Slow','Lent','2033 / 2045','−5,440'),('Adverse','Défavorable','2027 / 2029','0'),('Stalled','Stagnation','—','−8,760')]],[L,308,R],28)
 y=prose(y,t('In 2034, review and settlement limit FAST to 900 starts and 855 deliveries. US$230,850 less US$174,000 yields 4.44 × 10^(−16) of the annual reference, one million times US$128 trillion. The US$3 billion trailing-year target is a research benchmark.','En 2034, le contrôle et le règlement limitent FAST à 900 démarrages et 855 livraisons. Après déduction de 174 000 $ US des 230 850 $ US, le bénéfice représente 4,44 × 10^(−16) de la référence annuelle, soit un million de fois 128 000 milliards de dollars américains. Le seuil de trois milliards sur douze mois sert de repère de recherche.'))+22
 y=prose(y,t('All ten first-century digests match across the longer studies. Do not add the horizons. Reserve construction energy, materials, compute, rights, review, security and liquid funds. Millennium reports energy binding first in 8,471 of 10,800 later FAST months after network costs.','Les dix empreintes du premier siècle concordent entre les études. Les horizons se recoupent. Prévoir énergie de construction, matériaux, calcul, droits, contrôle, sécurité et liquidités. Après les coûts du réseau, l’énergie limite en premier 8 471 des 10 800 mois suivants du scénario rapide de MILLENNIUM.'),13.3)+9
 note(y,t('Sources   /   product/economics/scaling.json and v2/crosscheck/handoff.json. Summary reconciliation only for the longer horizons. No claim on future demand or SOV value.','Sources   /   product/economics/scaling.json et v2/crosscheck/handoff.json. Seuls les bilans à long terme ont été rapprochés. Aucune prévision de demande ou de valeur du SOV.'));end()
 y=start(t('Verification and scope','Vérification et portée'),t('Read the original record','Retrouver la pièce d’origine'))
 y=prose(y,t('Open Economy-II.html offline and choose Receipts. Select C in the 56-block history. Download the original transaction and check it again. The browser compares exact bytes and identifiers. The keyless replay verifies the signed history.','Ouvrir Economy-II.html hors ligne et choisir Reçus. Sélectionner C dans le registre de 56 blocs. Télécharger la transaction d’origine et la vérifier. Le navigateur compare les octets et les identifiants. La relecture sans clé privée vérifie l’historique signé.'))+19
 label(y,t('Original settlement   /   H56','Règlement d’origine   /   H56'))
 tx(L,y+23,'02aae6e49a0c24d172ea3406044d5892fc42715ed9bad71f26d0be9850ce03d5','Bold',11.4,green,cap=A)
 y=block(y+66,t('Reproduce the evidence','Reproduire les résultats'),t('Verify the archive against its separately supplied hash. Follow v2/REPLAY.md for the local dependencies. From the extracted root, check the inventory and run the six groups. No wallet or network is needed.','Comparer l’archive à l’empreinte fournie séparément. Installer les dépendances locales selon v2/REPLAY.md. À la racine du dossier extrait, vérifier le registre puis exécuter les six groupes. Aucun portefeuille ni réseau requis.'))
 box(L,y-8,A,64,ink);tx(L+17,y+16,'sha256sum --check --quiet SHA256SUMS','Bold',12.8,paper);tx(L+17,y+38,'python3 -B v2/reproduce.py','Bold',12.8,gold)
 y=block(y+95,t('Decision and remaining limits','Décision et limites'),t('Keep the existing tool. Decline commercial deployment until a funded buyer needs offline recovery and an independent reviewer can test it. Pre-acceptance veto, coordinated abuse and durable security funding remain unresolved. R3.18 and launch decisions are unchanged.','Conserver l’outil actuel. Différer la mise en marché jusqu’à ce qu’un client finance un besoin hors ligne et qu’un tiers indépendant vérifie le résultat. Le veto avant acceptation, la collusion et le financement durable de la sécurité restent à résoudre. La version R3.18 et les décisions de lancement demeurent inchangées.'))
 label(y,t('Original evidence   /   Select a reference','Preuves d’origine   /   Choisir une référence'))
 for j,(a,b) in enumerate([('Flywheel  #662','AGI-Alpha-Invention-Flywheel-Lab/pull/662'),('SOVEREIGN  #453','CRYPTOGENESIS/pull/453'),('TOKENOGENESIS  #449','CRYPTOGENESIS/pull/449'),('CENTURY  #451','CRYPTOGENESIS/pull/451')]):
  x=L+270*(j%2);v=y+26+24*(j//2);tx(x,v,a,'Bold',12,green);c.linkURL('https://github.com/MontrealAI/'+b,(x,H-v-3,x+215,H-v+13),relative=0)
 assert v<866,v
 end()
if __name__=='__main__':
 for fr in [False,True]:
  p=Path(sys.argv[1])/('Economy-II-'+t('EN','FR')+'.pdf')
  c=canvas.Canvas(str(p),pagesize=(W,H),invariant=1,pageCompression=1,lang=t('en-CA','fr-CA'))
  report();assert i==14;c.save();print(p)
