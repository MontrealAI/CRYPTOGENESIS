"""Render this edition from the two print illustrations. Python 3.12 + ReportLab 4.
Pass an output folder and the folder containing Inter, Playfair Display and DM Mono
in the subdirectories below. Use the static 400 and 700 TTF files.
"""
import argparse
import math
from pathlib import Path
from reportlab import rl_config
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit,ImageReader
from reportlab.lib.colors import HexColor as col
rl_config.useA85=0
root=Path(__file__).resolve().parent
a=argparse.ArgumentParser()
a.add_argument('output',type=Path)
a.add_argument('--fonts',type=Path,default=Path('/usr/share/fonts/truetype/artifacts'))
args=a.parse_args()
args.output.mkdir(parents=True,exist_ok=True)
for label,name in [('R','inter/Inter_400Regular'),('B','inter/Inter_700Bold'),
                   ('P','playfair-display/PlayfairDisplay_400Regular'),
                   ('M','dm-mono/DMMono_400Regular')]:
    fm.registerFont(TTFont(label,str(args.fonts / (name+'.ttf'))))
W,H=612,828
paper='#FCF8F2'
night='#210F2B'
dark='#321738'
plum='#712B59'
rose='#AD5663'
body='#44354B'
muted='#654F63'
gold='#FFD891'
white='#FFFBF3'
pale='#F2E4E2'
hair='#DFCDCA'
GIT='https://github.com/MontrealAI/CRYPTOGENESIS/'
GENESIS='49ce73f064d7d091480c608ddfe9df3eef92f33809baa9b979b5b449544f89a8'
ARCHIVE='c346da8b70b52ff577244aa67aab0d0d9f5f8e8a547bef4c131b8a5d62b5b32d'
TX='352e91686ddb0ad244e843b8bdd6f6845e6d88862f69e4b0cd750287987f31a0'
WITNESS='9602d0d7ab12d34b163547c6d5c527617fced6d5ba0aa8ded186bf5fdcc443fb'
REF='e182f87cda44834c68e74d972fd1a9135703f575'

def t(en,frca):
    return frca if fr else en

def start(name,title):
    global c
    c=Canvas(str(args.output / ('Internet-'+name+'.pdf')),pagesize=(W,H),invariant=1,pageCompression=1)
    c.setTitle('SOVEREIGN Ω NODE v8.8.8 ∞  ·  '+title)
    c.setAuthor('SOVEREIGN Ω')
    c.setSubject('Internet  /  TEST-Y H15  /  31.12.2026')
    c.setCreator('SOVEREIGN Ω  ·  Internet edition')

def rect(x,y,w,h,color):
    c.setFillColor(col(color))
    c.rect(x,H-y-h,w,h,fill=1,stroke=0)

def line(x,y,u,v,color=hair,l=.65):
    c.setStrokeColor(col(color))
    c.setLineWidth(l)
    c.line(x,H-y,u,H-v)

def dot(x,y,r,color):
    c.setFillColor(col(color))
    c.circle(x,H-y,r,fill=1,stroke=0)

def text(x,y,s,f='R',size=11.5,color=night,alignment='l',limit=None):
    for letter in s:
        assert ord(letter) in fm.getFont(f).face.charWidths,(s,f,letter)
    if limit:
        while fm.stringWidth(s,f,size)>limit:
            size-=.25
        assert size>=8.25,s
    width=fm.stringWidth(s,f,size)
    left=x-{'l':0,'r':width,'c':.5*width}[alignment]
    assert 0<=left and left+width<W+1,(s,left,width)
    c.setFont(f,size)
    c.setFillColor(col(color))
    c.drawString(left,H-y,s)

def para(x,y,s,w=520,f='R',size=11.7,lead=16.3,color=body):
    for row in simpleSplit(s,f,size,w):
        assert fm.stringWidth(row,f,size)<=w+.2,row
        text(x,y,row,f,size,color)
        y+=lead
    return y

def photo(name,x,y,w,h):
    path=str(root/(name+'.jpg'))
    sw,sh=ImageReader(path).getSize()
    scale=max(w/sw,h/sh)
    c.saveState()
    clip=c.beginPath()
    clip.rect(x,H-y-h,w,h)
    c.clipPath(clip,stroke=0)
    c.drawImage(ImageReader(path),x+(w-sw*scale)/2,H-y-h+(h-sh*scale)/2,sw*scale,sh*scale)
    c.restoreState()

def leaf(x,y,r,color):
    for i in range(-13,14):
        a=i*.074
        reach=r*(1-.18*math.exp(-.55*i*i))
        line(x,y,x+math.sin(a)*reach,y-math.cos(a)*reach,color,r/34)
    line(x,y,x-1,y+r*.32,color,r/19)

def mark(x,y,color=night):
    leaf(x+10,y-1,13,color)
    text(x+30,y,'S O V E R E I G N   Ω','B',9.7,color)

def bookmark(n,title):
    c.bookmarkPage('p'+str(n))
    c.addOutlineEntry(title,'p'+str(n))

def nav(n,title,tag,reverse=False):
    global pg
    pg=n
    bookmark(n,title)
    rect(0,0,W,H,night if reverse else paper)
    mark(46,43,gold if reverse else night)
    text(566,43,tag,'B',9,gold if reverse else plum,'r')
    line(46,60,566,60,'#704C5F' if reverse else hair)

def finish(reverse=False,founder=False):
    line(46,777,566,777,'#704C5F' if reverse else hair)
    color=gold if reverse else muted
    text(46,801,'NODE   /   v8.8.8 ∞      ·      INTERNET      /      TEST','B',8.7,color)
    label=t('Guide contents','Sommaire') if not founder else '31.12.2026'
    text(510,801,label,'R',9,color,'r')
    if not founder and pg!=2:
        c.linkRect('','p2',(410,21,515,42),relative=0,thickness=0)
    text(566,802,f'{pg:02}','B',11,color,'r')
    c.showPage()

def opening(n,tag,lead):
    title=heads[n-3]
    nav(n,title,tag)
    text(45,119,title,'P',34,night,'l',520)
    return para(46,157,lead,520,'P',15.2,20.3,plum)+18

def section(y,h,s):
    line(46,y-13,566,y-13)
    text(46,y+12,h,'B',12.6,night)
    return para(46,y+35,s,520,'R',11.7,16.6,body)+19

def code(y,rows,base=night):
    height=24+len(rows)*18
    rect(46,y,520,height,base)
    for i,r in enumerate(rows):
        text(60,y+25+i*18,r,'M',10.55,white,'l',492)
    return y+height+31

def steps(y,labels):
    line(84,y,528,y,plum,1.25)
    for i,label in enumerate(labels):
        x=84+444*i/(len(labels)-1)
        dot(x,y,14,plum)
        text(x,y+3.4,str(i+1),'B',9.5,white,'c')
        text(x,y+34,label,'B',10.3,plum,'c',110)

def end(y):
    assert y<=790,(pg,y)
    finish()

def cover():
    title=t('Operator guide & technical reference','Guide d’exploitation et référence technique')
    bookmark(1,title)
    rect(0,0,W,H,night)
    mark(46,48,gold)
    text(566,48,t('INTERNET EDITION     /     EN','ÉDITION INTERNET     /     FR-CA'),'B',9.2,gold,'r')
    line(46,68,566,68,'#674357')
    text(39,192,'NODE','P',114,white)
    text(566,185,'v8.8.8 ∞','P',27,gold,'r')
    photo('keeper',0,225,W,306)
    text(46,579,title,'B',11.3,gold)
    text(45,646,t('Recover a receipt.','Retrouver un reçu.'),'P',35,white)
    text(45,690,t('Verify the same history.','Vérifier le même historique.'),'P',35,white,'l',520)
    line(46,741,566,741,'#674357')
    text(46,778,t('Historical TEST-Y evidence    /    Through block 15','Preuves historiques TEST-Y    /    Jusqu’au bloc 15'),'R',10.9,white)
    text(566,778,'31.12.2026','B',9.5,gold,'r')
    c.showPage()

def contents():
    nav(2,t('Contents','Sommaire'),t('CONTENTS','SOMMAIRE'))
    text(45,116,t('Choose your starting point','Par où commencer?'),'P',34)
    y=para(46,154,t('For a first visit, turn to page 3. If a transfer seemed to stop halfway through, start with the receipt on page 4. For a native observer, read pages 7 and 8.',
        'Pour une première visite, passez à la page 3. Si un virement semble interrompu, commencez par le reçu à la page 4. Pour le suivi natif, consultez les pages 7 et 8.'),520,'R',12,17)
    assert y<211
    photo('panorama',0,216,W,190)
    for i,h in enumerate(heads):
        y=439+32.7*i
        text(46,y,f'{i+3:02}','B',10.5,plum)
        text(90,y,h,'R',12.3,night)
        text(566,y,'→','R',14,plum,'r')
        line(46,y+11,566,y+11)
        c.linkRect('','p'+str(i+3),(46,H-y-8,566,H-y+15),relative=0,thickness=0)
    finish()

def first():
    y=opening(3,t('FIRST VISIT','PREMIÈRE VISITE'),t(
        'You can read the public TEST record without a wallet, a GitHub account or a terminal. Leave all private keys where they are.',
        'Pour consulter les preuves publiques de TEST, vous n’avez besoin ni d’un portefeuille, ni d’un compte GitHub, ni d’un terminal. Gardez vos clés privées à l’écart.'))
    y=section(y,t('01   Start in the browser','01   Ouvrir le lecteur'),t(
        'Choose Run a NODE, then Verify online. Wait for History verified and 180 of 180 signatures. Save archive keeps the exact public ZIP. Explore opens a model where you can disconnect a city. It shows no live network activity.',
        'Choisissez Démarrer un nœud, puis Vérifier en ligne. Attendez la mention Historique vérifié et les 180 signatures sur 180. Sélectionnez Enregistrer l’archive pour garder le ZIP. Explorer permet de déconnecter une ville dans un modèle sans données en direct.'))
    y=section(y,t('02   Keep an offline copy','02   Conserver une copie hors ligne'),t(
        'Download Internet-Node.zip. This TEST package is unsigned. Before opening it, compare its SHA-256 with the package fingerprint from a separately authenticated source. If the values differ or you cannot establish the source, stop. Extract the package and open NODE.html in a recent browser.',
        'Téléchargez Internet-Node.zip. Ce paquet TEST est non signé. Comparez son empreinte SHA-256 avec celle obtenue d’une source authentifiée séparément. En cas d’écart ou de provenance incertaine, arrêtez. Décompressez le paquet et ouvrez NODE.html dans un navigateur récent.'))
    y=section(y,t('03   Return to the same record','03   Revenir aux mêmes données'),t(
        'In NODE.html choose Open offline copy. You can also select the original TEST-Y-H15.zip under Use a backup or compare Genesis. Verify the archive through block 15. Keep your public transfer ID. Observation requires no payment or recovery phrase.',
        'Dans NODE.html, choisissez Ouvrir la copie hors ligne. Vous pouvez aussi sélectionner le ZIP TEST-Y-H15.zip dans Utiliser une sauvegarde ou comparer la Genèse. Vérifiez les données jusqu’au bloc 15. Gardez l’identifiant public du virement. Aucune phrase de récupération ni aucun paiement ne sont requis.'))
    assert y<701,(pg,y)
    steps(690,t(['Open','Discover','Check','Explore'],['Ouvrir','Repérer','Vérifier','Explorer']))
    finish()

def receipt():
    y=opening(4,t('RECEIPT LOOKUP','RECHERCHE DE REÇU'),t(
        'Suppose the connection drops just as a payment leaves. Before doing anything else, look for the original transfer. Never send it again on the strength of a missing reply.',
        'La connexion se coupe au moment d’envoyer un virement. Cherchez d’abord la trace du virement initial. L’absence de réponse ne justifie jamais un deuxième envoi.'))
    rect(46,y,520,176,night)
    text(64,y+28,t('TEST-Y    /    BLOCK 13','TEST-Y    /    BLOC 13'),'B',9,gold)
    text(546,y+28,t('HISTORICAL','HISTORIQUE'),'B',9,gold,'r')
    text(64,y+73,'visitor   →   builder','P',26,white)
    text(546,y+69,t('250 atoms','250 atomes'),'B',14,white,'r')
    text(546,y+89,t('Fee   9 atoms','Frais   9 atomes'),'R',10,gold,'r')
    line(64,y+104,548,y+104,'#79516A')
    text(64,y+127,t('TRANSFER ID','IDENTIFIANT DU VIREMENT'),'B',8.8,gold)
    text(64,y+151,TX,'M',11.4,white)
    y=section(y+34+176,t('Match all 64 characters','Comparer les 64 caractères'),t(
        'After verification, select Block 13. Alternatively, paste the identifier above and choose Find my receipt. Check the sender, recipient, amount and fee separately. Similar names or the same amount cannot identify a transfer.',
        'Après vérification, sélectionnez Bloc 13. Vous pouvez aussi coller l’identifiant ci-dessus et choisir Retrouver mon reçu. Vérifiez séparément l’expéditeur, le destinataire, le montant et les frais. Un montant identique ou des noms semblables ne suffisent pas.'))
    y=section(y,t('What if nothing matches?','Et si la recherche ne donne rien?'),t(
        'The public reader recognizes native transfers at blocks 2, 3, 13, 14 and 15. A missing identifier remains unresolved. Confirm which network issued the receipt, preserve the original evidence and seek an independently verified later checkpoint if needed.',
        'Le lecteur reconnaît les virements natifs des blocs 2, 3, 13, 14 et 15. Sans correspondance, la question reste ouverte. Confirmez le réseau d’origine, gardez les preuves et obtenez au besoin un point de contrôle plus récent, vérifié séparément.'))
    assert y<682,(pg,y)
    text(46,674,t('FIVE TRANSFERS    /    BLOCK HEIGHT','CINQ VIREMENTS    /    HAUTEUR DES BLOCS'),'B',9,plum)
    line(57,706,551,706,muted,1)
    for i in range(1,16):
        x=57+(i-1)*494/14
        if i in (2,3,13,14,15):
            dot(x,706,12 if i==13 else 9,plum if i==13 else dark)
            text(x,709,str(i),'B',8.5,white,'c')
        else:
            dot(x,706,3,muted)
    text(57,741,t('First block','Premier bloc'),'R',10,body)
    text(560,741,t('Last block verified here','Dernier bloc vérifié ici'),'R',10,body,'r')
    finish()

def recovery():
    y=opening(5,t('RECOVERY','REPRISE'),t(
        'An interrupted download can be resumed one record at a time. Every saved piece must match its expected length and SHA-256 before it can be reused.',
        'Après une interruption, le téléchargement reprend fichier par fichier. Pour être réutilisé, chaque fichier doit avoir la taille et l’empreinte SHA-256 attendues.'))
    text(46,y,t('INTERNET TRIAL    /    31 RECORDS PER ROW','ESSAI SUR INTERNET    /    31 FICHIERS PAR LIGNE'),'B',8.7,plum)
    for j,(label,reused,received,invalid) in enumerate([
        (t('Interrupted','Interruption'),0,5,0),
        (t('Restart','Reprise'),4,27,1),
        (t('Offline','Hors ligne'),31,0,0)]):
        ty=y+16+39*j
        text(46,ty+14,label,'B',10.6)
        for i in range(31):
            fill=plum if i<reused else '#D0804D' if i<reused+received else '#E7DBDA'
            rect(150+i*13.4,ty,10.7,18,fill)
    for j,(label,color) in enumerate([(t('Reused','Réutilisé'),plum),(t('Received','Reçu'),'#D0804D'),(t('Missing','Manquant'),'#E7DBDA')]):
        rect(150+j*134,y+129,10,10,color)
        text(166+j*134,y+138,label,'R',9.7,body)
    y=section(y+176,t('What the trial measured','Ce que l’essai a mesuré'),t(
        'The command-line client retrieved 2,559,240 record bytes on two GitHub paths. In a second run we stopped it after five files and damaged one disposable copy. The restart reused four valid files and retrieved 27. Both paths depend on the same organization.',
        'Le client en ligne de commande a reçu 2 559 240 octets par deux voies hébergées chez GitHub. Au deuxième essai, on l’a arrêté après cinq fichiers, puis on a altéré une copie jetable. À la reprise, il a réutilisé quatre fichiers et en a récupéré 27. Les deux voies dépendent du même organisme.'))
    y=section(y,t('Prove recovery without the server','Confirmer la reprise sans serveur'),t(
        'After removal of the test ZIP, all 31 local records rebuilt the exact 2,562,146-byte archive offline. The original block 13 receipt matched again. In your own recovery, keep the last good copy untouched and work in a new folder.',
        'Après le retrait du ZIP d’essai, les 31 fichiers locaux ont permis de reconstituer hors ligne l’archive exacte de 2 562 146 octets. Le reçu du bloc 13 concordait toujours. Lors d’une reprise, préservez la dernière copie valide et travaillez dans un nouveau dossier.'))
    assert y<688,(pg,y)
    rect(46,671,520,78,pale)
    para(60,693,t('For a separate mirror, give Internet.cjs an approved HTTPS directory with --mirror or an IPFS gateway with --ipfs. End the URL with a slash. Add --only to disable both GitHub routes.',
        'Pour une autre source, indiquez un dossier HTTPS approuvé avec --mirror ou une passerelle IPFS avec --ipfs. Terminez l’adresse par une barre oblique. Ajoutez --only pour désactiver les deux voies GitHub.'),492,'R',10.7,15,night)
    finish()

def cli():
    y=opening(6,t('COMMAND LINE','LIGNE DE COMMANDE'),t(
        'For a persistent public copy, extract Internet-Node.zip and run Node.js 24 from the extracted folder. These commands do not submit transactions.',
        'Pour garder une copie des données publiques, décompressez Internet-Node.zip. Lancez Node.js 24 depuis le dossier extrait. Ces commandes ne soumettent aucune transaction.'))
    y=code(y-7,['node Internet.cjs --home ./records',
                'node Internet.cjs --home ./records --only',
                'node Internet.cjs --home ./records --receipt TXID'])
    y=section(y,t('Read the result','Interpréter le résultat'),t(
        'The first command builds the archive. The second checks the same files with the default routes disabled. Replace TXID with the lowercase identifier on page 4. Require exit 0 with VERIFIED_PREFIX for the archive or TRANSFER_IN_PREFIX for the receipt.',
        'La première commande crée l’archive. La deuxième revérifie les fichiers sans les voies par défaut. Remplacez TXID par l’identifiant en minuscules de la page 4. Exigez le code 0 et VERIFIED_PREFIX pour l’archive ou TRANSFER_IN_PREFIX pour le reçu.'))
    y=section(y,t('Stop on uncertainty','En cas de doute, suspendre la démarche'),t(
        'Exit 4 with UNRESOLVED means there is no matching transfer here. Exit 2 with HOLD pauses verification. Exit 3 with SETUP_ERROR calls for checking the folder and arguments. Treat an interruption or missing JSON as indeterminate. Never automate a second payment.',
        'Le code 4 avec UNRESOLVED indique qu’aucun virement ne correspond ici. Le code 2 avec HOLD suspend la vérification. Le code 3 avec SETUP_ERROR invite à vérifier le dossier et les paramètres. Sans JSON ou après une interruption, le résultat demeure incertain. Ne programmez jamais un deuxième envoi.'))
    y=code(y-9,['node Internet.cjs --home ./restored --only --restore ./records/TEST-Y-H15.zip',
                'node Internet.cjs --home ./records --only --export ./public-copy'],dark)
    y=para(46,y-4,t('Restore into a separate directory or export verified public records into a new directory. The export includes raw-cids.json for content-addressed mirrors. Keep any private profile elsewhere.',
        'Restaurez les fichiers dans un dossier distinct ou exportez les preuves vérifiées vers un nouveau dossier. Le fichier raw-cids.json sert aux miroirs qui repèrent les objets par leur contenu. Gardez tout profil privé ailleurs.'))
    assert y<725,(pg,y)
    text(46,737,'freshness = UNKNOWN      /      execution = NOT_REPLAYED      /      permissions = []','M',10,plum,'l',520)
    finish()

def native():
    y=opening(7,t('NATIVE TEST','ESSAI NATIF'),t(
        'The native follower needs its own TEST profile. For a first exercise, use a disposable local network. Keep it separate from your TEST-Y copy.',
        'Le logiciel de suivi natif utilise un profil TEST fourni lors de la mise en service. Pour le premier essai, utilisez un réseau local temporaire, à l’écart de votre copie TEST-Y.'))
    y=section(y,t('Install in a new private directory','Installer dans un nouveau dossier privé'),t(
        'Authenticate and extract Omega-Native-Follower-TEST.zip. The tested Linux x86-64 host used Python 3.12, OpenSSL 3.5, cryptography 50, SQLite and libsodium. Install without administrator privileges. From the extracted folder, run the following commands. The installer checks each file against its manifest.',
        'Authentifiez et décompressez Omega-Native-Follower-TEST.zip. L’hôte Linux x86-64 testé utilisait Python 3.12, OpenSSL 3.5, cryptography 50, SQLite et libsodium. Utilisez un compte ordinaire. Dans le dossier extrait, exécutez ces commandes. L’outil compare chaque fichier au manifeste.'))
    y=code(y-10,['python3 -IB install.py ./omega-test','./omega-test/omega-follow doctor',
                 './omega-test/omega-follow fixture'])
    y=section(y,t('Open the desktop console','Ouvrir la console locale'),t(
        'Wait for ready from doctor. Leave the fixture running. In a second terminal inside the portable package, replace INSTALL with the absolute installation path. Use its settings, pin and receipt values for SETTINGS, PIN and TXID. Set DATA to a new private path. The local address appears in the terminal.',
        'Attendez le résultat ready du diagnostic. Laissez le réseau temporaire actif. Dans un second terminal, ouvrez le dossier du paquet portable. Remplacez INSTALL par le chemin absolu de l’installation. Remplacez SETTINGS, PIN et TXID par les valeurs settings, pin et receipt de l’essai. Donnez à DATA un nouveau chemin privé. L’adresse locale s’affiche au terminal.'))
    y=code(y-10,['python3 -IB Control.py INSTALL SETTINGS PIN DATA --receipt TXID --loopback'])
    y=para(46,y-6,t('Use --loopback only for this fixture. Stop the console with Ctrl+C, then press Enter in the first terminal to end the fixture. Its settings expire with the exercise.',
        'Réservez --loopback à cet essai. Arrêtez la console avec Ctrl+C, puis appuyez sur Entrée dans le premier terminal pour mettre fin à l’exercice. Le profil cesse alors de servir.'))
    assert y<726,(pg,y)
    text(46,740,t('Optional isolated rehearsal','Répétition locale facultative'),'B',10,plum)
    text(566,740,'./omega-test/omega-follow demo --validators','M',10.3,body,'r')
    finish()

def roles():
    y=opening(8,t('OPERATIONS','EXPLOITATION'),t(
        'The local console starts an observer. It can pause or retry the same process. Closing the browser tab alone leaves the local supervisor running.',
        'La console locale démarre un observateur. Elle permet de suspendre ou de relancer le suivi. Fermer l’onglet du navigateur ne suffit pas pour arrêter le programme local.'))
    y=section(y,t('Follow a commissioned profile','Suivre un profil autorisé'),t(
        'Obtain SETTINGS and its canonical SHA-256 PIN through separately authenticated channels. Omit --loopback. Keep the same private DATA folder when returning. For direct use, run the first command below from the installation directory. Stop it before the offline audit.',
        'Obtenez SETTINGS et l’empreinte SHA-256 de sa forme canonique, PIN, par des voies authentifiées séparément. Omettez --loopback. Conservez le même dossier privé DATA au retour. Pour un suivi direct, lancez la première commande depuis le dossier d’installation. Arrêtez-la avant l’audit hors ligne.'))
    y=code(y-11,['./omega-follow watch SETTINGS PIN DATA --receipt TXID',
                 './omega-follow audit SETTINGS PIN DATA --receipt TXID'])
    y=section(y,t('Read health.json in context','Lire health.json dans son contexte'),t(
        'Compare the chain, observation time, published height and witness target. Check receipt_found separately. During a hold, staged files may be incomplete. A historical match alone says nothing about present activity. Check free_bytes, storage_bytes and failures before retrying. Count peers as routes, never as distinct owners.',
        'Comparez la chaîne, l’heure du relevé, la hauteur publiée et la cible attestée. Vérifiez aussi receipt_found. Les fichiers en attente peuvent être incomplets. Un reçu historique ne renseigne pas sur l’activité actuelle. Examinez free_bytes, storage_bytes et failures avant de réessayer. Le nombre de pairs ne révèle pas celui des propriétaires.'))
    y=section(y,t('Choose a role deliberately','Choisir son rôle'),t(
        'An observer checks evidence. An archive keeps it. A relay serves authorized public objects using a separate TLS configuration. A validator needs formal admission and exclusive custody. None of these reader commands grants a vote or earns fees.',
        'L’observateur vérifie les preuves. L’archiviste les conserve. Le relais sert les objets publics autorisés avec une configuration TLS distincte. Le validateur doit être admis et garder ses clés sous son contrôle exclusif. Ces commandes ne confèrent ni voix ni rémunération.'))
    assert y<699,(pg,y)
    rect(46,686,520,65,pale)
    para(60,709,t('For an unattended check, add --once to watch. Exit 0 indicates success, 1 a hold or missing receipt, and 2 a setup error. Read the JSON too.',
        'Pour un seul passage, ajoutez --once à watch. Le code 0 indique la réussite, 1 une mise en attente ou un reçu introuvable, 2 un problème de configuration. Lisez aussi le JSON.'),492,'R',10.7,15,night)
    finish()

def outage():
    y=opening(9,t('SERVICE CONTINUITY','CONTINUITÉ DU SERVICE'),t(
        'An approved catalog names the sources. The witnesses attest to the checkpoint. A fresh observer must still verify the history.',
        'Le catalogue approuvé désigne les sources. Les témoins attestent le point de contrôle. Le nouvel observateur doit encore vérifier l’historique.'))
    rect(46,y,520,144,night)
    for b in (47,101):
        text(133,y+b,t('Signed catalog','Catalogue signé') if b==47 else t('Received records','Fichiers reçus'),'B',10.4,white,'c')
        line(206,y+b-4,245,y+68,gold,.95)
    for i,l in enumerate(t(['Replay','Checkpoint','Publish'],['Relecture','Attestation','Publication'])):
        x=275+i*113
        dot(x,y+68,19,plum)
        text(x,y+72,str(i+1),'B',11,white,'c')
        if i<2:
            text(x+56,y+73,'→','R',15,gold,'c')
        text(x,y+112,l,'B',9.6,gold,'c')
    y=section(y+178,t('The original source is gone','La source initiale a disparu'),t(
        'Use the cached contacts while they remain valid. If none works, add --catalog routes.json to watch using a signed catalog obtained elsewhere. Keep the same settings and PIN. Conflicting entries at one generation require an approved higher generation.',
        'Utilisez les coordonnées en mémoire tant qu’elles sont valides. Au besoin, obtenez un catalogue signé par une autre voie et ajoutez --catalog routes.json à la commande watch. Gardez le profil et son empreinte. En cas de conflit, exigez un catalogue approuvé de génération supérieure.'))
    y=section(y,t('Disk or traffic limits reached','Espace ou trafic insuffisant'),t(
        'Pause before making room. Preserve observer.db, usage.db and the rest of the data folder together. The default disk reserve is 128 MiB plus a working margin. Optional hourly quotas count reserved HTTP bodies and exclude TLS overhead.',
        'Suspendez le suivi avant de libérer de l’espace. Conservez ensemble observer.db, usage.db et tout le dossier de données. La réserve par défaut est de 128 Mio, plus une marge de travail. Les quotas horaires facultatifs portent sur les corps HTTP réservés et excluent le coût du protocole TLS.'))
    y=section(y,t('Upgrade or roll back','Mettre à jour ou revenir en arrière'),t(
        'Stop the watcher. Back up the private folder. Install separately and audit a copy against an independent checkpoint. Keep the prior installation for rollback. Uninstall only the stopped application. Never roll back a verified height silently.',
        'Arrêtez le suivi. Sauvegardez le dossier privé. Installez la nouvelle version à part et vérifiez une copie à partir d’une attestation indépendante. Gardez l’ancienne version. Pour désinstaller, retirez seulement l’application arrêtée. Signalez tout recul de la hauteur vérifiée.'))
    end(y)

def findings():
    y=opening(10,t('EVIDENCE','PORTÉE DES ESSAIS'),t(
        'Three separate questions call for three different tests. A public archive, a local relay and a voting process do not establish the same facts.',
        'Trois questions appellent trois essais distincts. Une archive publique, un relais local et un processus de vote n’apportent pas les mêmes preuves.'))
    y=section(y,t('Internet    /    Can I get the original evidence?','Internet    /    Peut-on retrouver les preuves?'),t(
        'Yes for the historical TEST-Y archive on page 5. The portable verifier checks ML-DSA-65 and SLH-DSA-SHA2-128f, certificate links and the committed tip. It does not recalculate balances. An online read cannot establish that block 15 is current.',
        'Oui, pour l’archive historique TEST-Y de la page 5. Le lecteur portable contrôle ML-DSA-65 et SLH-DSA-SHA2-128f, l’enchaînement des certificats et le dernier bloc attendu. Il ne recalcule pas les soldes. Une lecture en ligne ne prouve pas que le bloc 15 est encore le plus récent.'))
    y=section(y,t('Native TEST    /    Can another relay take over?','TEST natif    /    Un autre relais peut-il prendre la relève?'),t(
        'Four validator processes ran on one host. After loss of the IPv4 source, a local IPv6 relay helped another observer catch up. A second signed catalog supported progress through block 4. The receipt from block 1 survived. This exercise has its own Genesis.',
        'Quatre processus de validation ont fonctionné sur une machine. Après la perte de la source IPv4, un relais IPv6 local a aidé un autre observateur à se mettre à jour. Un deuxième catalogue signé a permis de progresser jusqu’au bloc 4. Le reçu du bloc 1 est resté intact. Cet essai a sa propre Genèse.'))
    y=section(y,t('Mixed roles    /    Does a prior payment survive?','Rôles distincts    /    Un paiement antérieur reste-t-il vérifiable?'),t(
        'A separate single-host rehearsal copied 39 records. The reader matched the original 888-atom payment at block 4 against evidence through block 18 and refused an inconsistent saved state. The trial did not replace a validator or establish exclusive signing across hosts.',
        'Dans un essai distinct sur une machine, on a copié 39 fichiers. Le lecteur a retrouvé le paiement initial de 888 atomes au bloc 4 dans les preuves allant jusqu’au bloc 18. Il a refusé un état sauvegardé incohérent. Aucun validateur n’a été remplacé. L’exclusivité de la signature entre machines reste à démontrer.'))
    assert y<714,(pg,y)
    rect(46,685,520,65,pale)
    para(60,709,t('Keep the three histories separate. Their heights, roles and balances cannot be combined into a single network status.',
        'Gardez les trois historiques distincts. On ne peut réunir leurs hauteurs, leurs rôles et leurs soldes dans un même état du réseau.'),490,'B',11.5,16.8,plum)
    finish()

def planning():
    y=opening(11,t('NETWORK PLANNING','PLANIFICATION DU RÉSEAU'),t(
        'Would a larger committee help if its members shared a provider? Consider a model with 10% of voting weight withholding and a one-in-a-hundred daily chance of provider loss.',
        'Un comité plus grand résisterait-il mieux à la perte d’un fournisseur commun? Dans ce modèle, 10 % des voix sont retenues et le fournisseur a une chance sur cent de tomber en panne chaque jour.'))
    text(46,y,t('PROBABILITY OF A MISSED QUORUM IN 360 DAYS','RISQUE DE MANQUER AU MOINS UN QUORUM EN 360 JOURS'),'B',9,plum)
    for j,(n,q,a,b) in enumerate([(20,14,44.8825,96.6732),(49,33,.7671,95.9899),(115,77,.000922,97.0658)]):
        ty=y+30+54*j
        text(46,ty+11,f'{q} / {n}','B',11.6,night)
        for i,v in enumerate((a,b)):
            yy=ty+i*17
            rect(132,yy-9,350,10,pale)
            rect(132,yy-9,3.5*v,10,[plum,'#C66C42'][i])
            num=(str(v).replace('.',',')+' %') if fr else (str(v)+'%')
            text(566,yy,num,'M',9.7,muted,'r')
    for j,label in enumerate(t(['5% share one provider','35% share one provider'],['5 % chez le même fournisseur','35 % chez le même fournisseur'])):
        rect(46+j*255,y+182,10,10,[plum,'#C66C42'][j])
        text(64+j*255,y+191,label,'R',10,body)
    y=section(y+228,t('What changes the odds?','Qu’est-ce qui change la donne?'),t(
        'The ratios show required votes over seats. Each month brings an independent draw of weighted tickets with replacement. The remaining seats face 2% independent daily downtime in addition to the shared failure. At 49 seats, moving from 35% to 5% shared exposure matters more than adding seats on the same provider.',
        'Les rapports donnent les voix requises sur le nombre de sièges. Chaque mois, un tirage pondéré indépendant avec remise attribue les sièges. En plus du risque commun, chaque siège restant a un risque de panne indépendant de 2 % par jour. À 49 sièges, ramener l’exposition commune de 35 % à 5 % aide davantage que grossir le comité chez le même fournisseur.'))
    y=section(y,t('Fund the work you can verify','Financer le travail vérifiable'),t(
        'Reserve the costs of retrieval, restoration and appeals before promising another copy. One successful read proves delivery at one instant. Count each original transfer once across retries. These scenarios authorize neither a new quorum nor compensation.',
        'Réservez le coût de la récupération, de la restauration et des recours avant de promettre une autre copie. Une lecture réussie atteste la livraison à cet instant. Comptez chaque virement une seule fois malgré les reprises. Ces scénarios n’autorisent ni nouveau quorum ni rémunération.'))
    end(y)

def references():
    nav(12,heads[9],t('REFERENCE','RÉFÉRENCE'),True)
    text(45,119,heads[9],'P',34,white,'l',520)
    y=para(46,159,t(
        'Compare every character against your independently authenticated record. These values identify historical evidence. Check the software package against its own release manifest.',
        'Comparez chaque caractère à votre relevé authentifié séparément. Ces valeurs identifient des preuves historiques. Comparez le paquet logiciel à son propre manifeste.'),520,'P',15.2,20.3,gold)
    for i,(h,v) in enumerate([(t('GENESIS','GENÈSE'),GENESIS),('TEST-Y-H15.zip',ARCHIVE),
            (t('WITNESS   /   BLOCK 13','ATTESTATION   /   BLOC 13'),WITNESS)]):
        y=260+i*65
        text(46,y,h+'     ·     SHA-256','B',9.4,gold)
        text(46,y+24,v,'M',11.85,white)
        line(46,y+40,566,y+40,'#674357')
    text(46,474,t('Source records','Documents de référence'),'P',24,white)
    links=[(t('Public TEST-Y history','Historique public TEST-Y'),'tree/'+REF+'/docs/test-y'),
        (t('Earlier observer candidate','Version antérieure du lecteur')+'    /    #459','pull/459'),
        (t('Native research','Recherche native')+'    /    #439','pull/439'),
        (t('Coordination','Coordination')+'    /    #184','issues/184'),
        (t('Evidence register','Registre des preuves')+'    /    #188','issues/188')]
    for i,(label,href) in enumerate(links):
        y=511+32*i
        text(46,y,label,'R',11.7,white)
        text(566,y,'↗','R',13,gold,'r')
        line(46,y+10,566,y+10,'#674357')
        c.linkURL(GIT+href,(46,H-y-6,566,H-y+13),relative=0,thickness=0)
    para(46,696,t('The Internet edition is a separate candidate. Protected integration and public deployment require their own confirmation. No launch or financial activation is authorized here.',
        'L’édition Internet est une version candidate distincte. L’intégration protégée et la publication restent à confirmer séparément. Ce guide n’autorise ni lancement ni activation financière.'),520,'R',11.4,16.4,white)
    finish(True)

def brief():
    start('Founder','Founder brief  /  Note au Fondateur')
    global fr
    for fr in (False,True):
        n=2 if fr else 1
        name=t('Founder brief','Note au Fondateur')
        nav(n,name,name.upper()+'     /     '+t('EN','FR-CA'))
        text(45,110,t('The original receipt survived.','Le reçu d’origine est intact.'),'P',33,night,'l',520)
        photo('panorama',0,139,W,198)
        rect(0,337,W,68,night)
        for i,(m,label) in enumerate([('31',t('files','fichiers')),('180','signatures'),
                ('2',t('GitHub routes','voies GitHub')),('1',t('provider','fournisseur'))]):
            x=95+141*i
            text(x,369,m,'P',22,gold,'c')
            text(x,389,label,'B',9.2,white,'c')
            if i:
                line(x-70,352,x-70,390,'#674357')
        y=440
        for title,copy in [
            (t('Internet','Internet'),t('The historical TEST-Y reader recovered the block 13 transfer through block 15. After interruption, it kept four records, replaced the damaged one and finished. All 31 rebuilt the ZIP offline.',
                'Le lecteur TEST-Y a retrouvé le virement du bloc 13 dans l’archive du bloc 15. Après une interruption, il a repris quatre fichiers, remplacé celui qui était altéré et terminé la copie. Les 31 fichiers ont permis de recréer le ZIP hors ligne.')),
            (t('Local TEST','TEST local'),t('An IPv6 relay served a new observer after the original source disappeared. A separate 18-block exercise recovered a prior payment. Each ran under one administration. Neither establishes independent custody.',
                'Un relais IPv6 a servi un nouvel observateur après la perte de la source. Un essai distinct de 18 blocs a retrouvé un paiement antérieur. Chaque essai relevait d’une seule administration. La garde indépendante reste à établir.')),
            (t('Scope','Portée'),t('The browser checks signatures and historical links. The native follower needs its own approved profile. The software remains unsigned TEST material. No reader can cast a vote.',
                'Le navigateur contrôle les signatures et l’historique. Le suivi natif exige son propre profil approuvé. Le logiciel TEST reste non signé. Aucun lecteur ne permet de voter.')),
            (t('Decision','Décision'),t('Keep the reader separate from commissioning. Verify protected integration and public deployment. For field evidence, recover the same Genesis and receipt across independent providers and test exclusive signing during a lawful handoff.',
                'Maintenez la lecture distincte de la mise en service. Confirmez l’intégration protégée et le déploiement public. Sur le terrain, retrouvez la même Genèse et le même reçu chez des fournisseurs indépendants. Vérifiez l’exclusivité de la signature lors d’une relève autorisée.'))]:
            text(46,y,title,'B',11.5,plum)
            y=para(155,y,copy,411,'R',11.2,15.1)+13
        assert y<754,(n,y)
        text(46,749,t('Founder decision reserved. No financial activation.','La décision revient au Fondateur. Aucune activation financière.'),'B',11,plum)
        finish(founder=True)
    c.save()

for fr in (False,True):
    heads=t(['Open your observer','The missing reply','Recover a copy','The headless reader','Your first native session',
             'Read the console','When a route disappears','What the tests establish','Who shares the risk?','Verify the fingerprints'],
            ['Ouvrir le lecteur','Un virement sans réponse','Reconstituer une copie','Le lecteur en ligne de commande',
             'Premier essai natif','Lire la console','Quand une voie disparaît','La portée des essais','Qui partage le risque?','Vérifier les empreintes'])
    start(t('EN','FR'),t('Internet operator guide','Guide Internet'))
    for chapter in (cover,contents,first,receipt,recovery,cli,native,roles,outage,findings,planning,references):
        chapter()
    c.save()
brief()
