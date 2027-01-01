"""Rebuild the complete offline collection from a source checkout.
Python 3.12 · Run in an empty output directory.
Reconstituer la collection hors ligne dans un répertoire vide.
"""
from pathlib import Path
import hashlib, zipfile, sys

edition = Path(__file__).resolve().parent
repo = edition.parents[2]
sys.path.insert(0,str(repo/'scripts'))
from millennium_fast import downloads
def sha(b):return hashlib.sha256(b).hexdigest()
def manifest(x):return ''.join(f'{h}  {k}\n' for k,h in sorted(x.items())).encode()
def write(z,k,b):
 zi=zipfile.ZipInfo(k,(2026,12,31,16,10,0));zi.external_attr=0o100644<<16
 z.writestr(zi,b,compress_type=zipfile.ZIP_STORED if k.endswith(('.zip','.gz')) else zipfile.ZIP_DEFLATED,compresslevel=5)

rel=Path.cwd()
raw=downloads(repo,lambda r,p:(r/p).read_bytes())
start="""# MILLENNIUM Ω × FAST TAKEOFF Ω
## 2027 — 3027    /    31 XII 2026    /    SOVEREIGN Ω

[English](index.html) · [Français](fr.html) · [CENTURY Ω](Millennium-Live.html#century) · [EN · 24 pages](Millennium-Live-EN.pdf) · [FR · 24 pages](Millennium-Live-FR.pdf)

### What survived the change?

Open the HTML file after unpacking the collection. At the 77th approval, one ordinary message is too large. The December 2035 panel compares three ways to handle it. F2 is the primary conditional scenario. H5 and H6 extend the evidence after the illustrated reports went to press. They assume a five-part proof from one TEST payment could be used repeatedly. Service availability alone earns nothing. Drag the selector along a vein of the leaf to see when an order settled.

The 36 base profiles plus two new trials use the CENTURY code for both horizons. The separate 17-path physical study tests the effects of resource and institutional constraints across later centuries. It retains its own original compatible-format reference. The two continuations must be compared separately. The five-frame follow-up and the earlier reports have different evidence dates. The original isolated V5 record, the separate 50-block sampling experiment and the fixed-roster component trial have different origins and scopes. Nothing is activated. Simulated amounts are neither customer receipts nor the value of TEST.

### Que reste-t-il après le changement?

Extrayez le dossier et ouvrez fr.html. À la 77ᵉ approbation, un message ordinaire dépasse la taille permise. Le volet de décembre 2035 compare trois façons de traiter ce cas. F2 est le scénario conditionnel principal. H5 et H6 intègrent une observation postérieure aux rapports illustrés. Ils supposent qu’on peut réutiliser le procédé de livraison en cinq trames observé pour un seul paiement TEST. La disponibilité du service ne rapporte rien en soi. Déplacez le curseur sur la feuille pour voir quand une commande a été réglée.

Les 36 profils initiaux et les deux nouveaux essais utilisent le code de CENTURY pour les deux horizons. L’étude physique distincte compare 17 trajectoires et examine les effets des contraintes matérielles et institutionnelles au fil des siècles. Elle conserve sa propre référence initiale qui suppose un format compatible. Comparez les deux prolongements séparément. Le suivi en cinq trames et les rapports antérieurs reposent sur des observations de dates différentes. L’historique V5 en milieu isolé, l’échantillon de 50 blocs et l’essai à comité fixe ont des origines et des portées distinctes. Aucune mise en service. Les montants simulés ne représentent ni des paiements commerciaux ni la valeur du TEST.

### Contents · Contenu

| Archive | English | Français |
|---|---|---|
| Millennium-Frontier.zip | New plates, editable layouts, physical stress tests, seven watch snapshots, H5 and H6, comparison code and the cost after the last sale. Start at README.md and framing/README.md. | Nouvelles planches, maquettes, essais de résistance, sept instantanés de veille, H5 et H6, code de comparaison et coûts après la dernière vente. Lire README.md et framing/README.md. |
| Living-Frontier-v1.zip | Exact inherited CENTURY model and 36 pairs. | Modèle CENTURY hérité et 36 paires de trajectoires. |
| Millennium-Frames.zip | Size checks, 12-path reader, V5 replay supplement. | Contrôles de taille, atlas à 12 trajectoires, complément de rejeu V5. |
| Millennium-v1.zip | Original 10 physical paths, native evidence, incentive studies, editable publication sources. | Dix trajectoires physiques initiales, preuves natives, études des incitations et sources modifiables. |

### Local verification · Vérification locale

~~~sh
sha256sum -c Collection-files.sha256
sha256sum -c SHA256SUMS.txt
unzip -q Millennium-v1.zip -d v1
unzip -q Millennium-Frames.zip -d frames-kit
unzip -q Living-Frontier-v1.zip -d living-451
unzip -q Millennium-Frontier.zip -d frontier
for k in v1 frames-kit living-451 frontier
do
  (cd "$k" && sha256sum -c SHA256SUMS.txt) || exit 1
done
~~~

Follow the four extracted research guides. Local links inside the original audit resolve from v1. Public links and watch intake require network access. Verify an independent digest before executing code. No private keys are required to examine public receipts.

Consultez les quatre guides extraits. Ouvrez l’audit d’origine dans v1 pour suivre les liens locaux. La consultation des sources en ligne et des nouvelles observations nécessite Internet. Vérifiez les empreintes auprès d’une source indépendante avant d’exécuter le code. L’examen des reçus publics n’exige aucune clé privée.

[Research review · Examen de la recherche](https://github.com/MontrealAI/CRYPTOGENESIS/pull/455) · [Record · Historique](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8242884956) · [Watch · Veille](https://montrealai.github.io/AGI-Alpha-Invention-Flywheel-Lab/frontier-omega-alpha/index.html)

One Genesis. One Constitution. Infinite Evolution.  
Une Genèse. Une Constitution. Une évolution infinie.
"""
name='Millennium-Collection.zip'
x={}

with zipfile.ZipFile(rel/name,'x') as z:
 for k,b in sorted(raw.items()):
  x[k]=sha(b);write(z,k,b)
 k='Millennium-V5-Native-Supplement.json'
 b=(edition/k).read_bytes();x[k]=sha(b);write(z,k,b)
 for k in ['native/proof.zip','research/data/summary.csv']:
  b=raw[k.rsplit('/',1)[1]];x[k]=sha(b);write(z,k,b)
 b=start.encode();x['README.md']=sha(b);write(z,'README.md',b)
 write(z,'Collection-files.sha256',manifest(x))
with zipfile.ZipFile(rel/name) as z:
 assert len(z.namelist())==len(x)+1
 for k,h in x.items():
  with z.open(k) as file:assert hashlib.file_digest(file,'sha256').hexdigest()==h
with open(rel/name,'rb') as f:v=hashlib.file_digest(f,'sha256').hexdigest()
out={k:h for k,h in x.items() if '/' not in k and k not in ('index.html','fr.html','README.md','SHA256SUMS.txt')}
out[name]=v;out['Frontier-SHA256.txt']=x['SHA256SUMS.txt']
with open(rel/'Collection-SHA256.txt','xb') as f:f.write(manifest(out))
print(v,name,(rel/name).stat().st_size,len(x))
