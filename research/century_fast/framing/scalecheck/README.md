# SCALE77 · Independent readback / Vérification indépendante

[Public parent](https://github.com/MontrealAI/CRYPTOGENESIS/tree/676a852d40355009445eb54221b3fec0ad4cbb84) · [SCALE77 v2 in #439](https://github.com/MontrealAI/CRYPTOGENESIS/tree/2bac0e0f221dd26d85473151534663a4dba4712e/research/r318_mixed_lab/scale115) · 2026-12-31

**EN — Passed for one fixed, valueless TEST fixture.** The public patch and unchanged v2 harness ran under a fresh origin. The initial proposer was offline. After a timeout, 77 of 115 identities certified one 888-unit transfer in round 1. The run recovered the timeout and finality journals and reopened a second, keyless store. The original 1,000,000,000 units reconcile to 999,999,112 and 888. One operator controlled one native peer, 76 additional signing journals, local HTTP fan-in and two stores. There were 38 inactive seats.

The ordinary profile refused 115 seats. The 2,098,405-byte signature map and 2,126,730-byte block each failed the stock 2 MiB encoding limit. This fixture uses longer labels than the earlier 474-byte overrun. The new research hooks admit a roster-bounded local aggregate. The 8,454,916-byte seal crossed the local channel in four 2,097,152-byte spans and one 66,308-byte span. All 11 expected refusals are in the receipt. Missing, reordered and altered data failed. A recomputed transport digest did not make an invalid signature valid.

The upstream detached verifier accepted 618 components and rejected 618 middle-bit changes. A separate Python implementation without project imports reconstructed the origin, quorum sets, one payment, paged state root and block ID. It verified all 618 again plus the sender’s two components, and rejected 620 final-bit changes. Both use OpenSSL. The v2 comparison differs only in fresh commitments and timing. The upstream v1 timing serialization failure remains part of the published history. An initial local import check lacked parent dependencies. The pinned dependency set resolved it before the single native run.

**Implication.** An unframed service stop at 77 remains a sensitivity. Framing worked for this one block. There is no demonstrated economic gain, general capacity guarantee, 115-peer network, operator independence, dynamic rotation, R3.18 parity, adoption or financial authority. TEST uses zero decimals. No case status changes.

**FR — Réussite limitée à un essai TEST sans valeur.** Nous avons exécuté le correctif public et le programme v2 inchangé à partir d’une nouvelle origine. Le premier proposant était hors ligne. Après expiration du délai, 77 des 115 identités ont certifié un seul virement de 888 unités au tour 1. Les journaux du délai et de la finalité ont été récupérés. Un second espace de stockage a été rouvert sans clé de signature. Les soldes de 999 999 112 et de 888 préservent le milliard d’unités initial. Un opérateur contrôlait un pair natif, 76 autres journaux de signature, la collecte HTTP locale et deux espaces de stockage. Il y avait 38 sièges inactifs.

Le profil ordinaire a refusé 115 sièges. La table de signatures de 2 098 405 octets et le bloc de 2 126 730 octets dépassent chacun la limite de 2 Mio. Les identifiants sont plus longs que lors du dépassement antérieur de 474 octets. Les adaptations expérimentales bornent l’assemblage local selon l’effectif inscrit. La preuve de 8 454 916 octets a circulé en quatre trames de 2 097 152 octets et une de 66 308 octets. Les 11 refus attendus figurent au relevé. Les trames manquantes, inversées ou altérées ont été rejetées. Le recalcul de l’empreinte ne suffit pas à valider une signature altérée.

Le vérificateur distinct de la version publiée a accepté 618 composantes et rejeté 618 altérations d’un bit au milieu de la signature. Un deuxième programme Python sans importation du projet a reconstitué l’origine, les quorums, le paiement unique, la racine de l’état paginé et l’identifiant du bloc. Il a validé les mêmes 618 composantes et les deux du payeur, puis rejeté 620 altérations du dernier bit. Les deux emploient OpenSSL. Seuls les engagements propres à la nouvelle origine et la durée diffèrent de la v2. L’échec de sérialisation du chronométrage de la v1 demeure au dossier. Les dépendances manquantes à la vérification initiale des imports ont été fournies avant l’unique exécution native.

**Portée.** L’arrêt à 77 sans découpage demeure une hypothèse de sensibilité. Le découpage a fonctionné pour ce bloc. L’essai ne démontre aucun gain économique, capacité générale, réseau de 115 pairs, indépendance des opérateurs, rotation dynamique ou conformité intégrale à R3.18. TEST ne comporte aucune décimale. Aucune adoption, autorisation financière ou modification du statut des cas.

## Exact replay / Relecture exacte

Both deterministic ZIP parts contain only the public origin, native receipt, manifest and five signed spans of this new TEST. The names in the source are synthetic. Extract both parts into one new directory. The independent verification requires Python 3.12 and OpenSSL 3.5.10. Check the printed result against the independent section of readback.json.

Les deux fichiers ZIP déterministes contiennent uniquement l’origine publique, le relevé natif, le manifeste et les cinq trames signées de ce nouvel essai. Les identités sont fictives. Décompressez les deux parties dans un même répertoire neuf. La vérification indépendante exige Python 3.12 et OpenSSL 3.5.10. Comparez le résultat à la section independent du fichier readback.json.

```sh
set -eu
sha256sum -c SHA256SUMS.txt
mkdir evidence
python3 -m zipfile -e proof-1.zip evidence
python3 -m zipfile -e proof-2.zip evidence
python3 -B independent.py evidence
```

## Fresh run / Nouvel essai

Use a disposable copy of the public parent with the successor’s scale115 directory added. Set KIT to this evidence directory. On Linux x86-64 use Python 3.12, OpenSSL 3.5.10 and libsodium. The commands operate on a fresh fixture. The published verifier can also read the extracted evidence above. No private keys or journals are included.

Dans une copie jetable de la révision parente, ajoutez le répertoire scale115 de la révision suivante. KIT désigne le répertoire de cette vérification. Utilisez Linux x86-64, Python 3.12, OpenSSL 3.5.10 et libsodium. Chaque nouvel essai produit sa propre origine. Le vérificateur publié peut aussi lire les fichiers extraits ci-dessus. Aucune clé privée ni aucun journal de signature ne sont inclus.

```sh
set -eu
umask 077
D=research/r318_mixed_lab
sha256sum -c "$KIT/source-sha256.txt"
patch --fuzz=0 -p1 < "$D/scale115/source-hooks-public.patch"
for h in committee_framed_transport committee_packet_channels committee_packet_delta committee_seal_frames
do cp "$D/$h.py" .; done
cp "$D/scale115/"*.py .
mkdir work
export TMPDIR="$PWD/work"
python3 -B scale77_native_round.py work/replica01
python3 -B verify_scale77_detached.py work/replica01 work/detached01.json
python3 -B "$KIT/independent.py" work/replica01 >work/fresh.json
```
