# Trois réservations gouvernées jusqu’à 49 152 comptes financés

[English](STELLAR-STATE-WAVES.md)

Une chaîne native nouvellement inscrite est passée de 14 comptes de genèse à 32 776, puis à 40 960 et à 49 152 comptes. Une commande native (Job) de 15 unités est restée financée durant toutes les migrations et admissions. Au bloc 7 032, le travailleur a reçu le paiement et acquitté des frais de 3 unités. Les 653 112 unités sans valeur financière ont été rapprochées. L’archive complète conserve l’historique signé. Une archive compacte permet de vérifier sans clé les trois états choisis, la commande acceptée, son règlement et le gain net de 12 unités du travailleur à partir d’empreintes obtenues séparément. [Mesures](evidence/stellar-state-waves/measurements.json) · [Preuves compactes et empreintes](evidence/stellar-state-waves/)

## Ce qui a augmenté

Chacun des 49 138 nouveaux comptes a reçu 5 unités et prouvé la possession de ses clés ML-DSA-65 et SLH-DSA-SHA2-128f en signant son nom et l’intention de transaction commanditée. Le commanditaire a autorisé les lots et payé 3 unités par compte inscrit. Le registre natif admettait jusqu’à sept propriétaires par transaction, dans une enveloppe de 262 144 octets et dans la limite de la réservation gouvernée courante. Trois gouverneurs sur quatre et le responsable inscrit de la vérification du stockage ont autorisé chaque augmentation. La finalité native exigeait le proposant prévu et un quorum de validateurs. Ces clés distinctes appartenaient à un seul laboratoire. L’essai portait sur des comptes, sans dénombrement d’utilisateurs, d’organisations ou d’hôtes indépendants. [Règles d’inscription](../cryptogenesis/native_enrollment.py) · [Règle de réservation](../cryptogenesis/native_accounts.py) · [Critères prospectifs](../qualification/stellar-state-waves-plan.json)

Le point de 32 776 comptes du tableau est un nouveau préfixe de la même chaîne de 49 152 comptes. Les archives publiques RC.6 ont d’autres identifiants de chaîne. Elles contiennent des certificats publics, des pages d’état, des preuves de solde et des points de contrôle. Leurs cérémonies achevées ont généré localement les clés des validateurs, gouverneurs, responsables de vérification, commanditaires et détenteurs, sans fournir de portefeuille de signature pour ajouter un bloc. La copie en lecture seule préserve l’historique. Toute nouvelle écriture requiert l’autorité de signature inscrite. Notre nouvelle genèse utilise le même registre et les rôles prévus. [Filiation et empreintes des archives RC.6 immuables](evidence/stellar-state-waves/lineage.json) · [Publication RC.6](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.6)

## Coûts mesurés à l’écriture et à la vérification

| Comptes certifiés | Bloc | Écriture de la vague, s | Nouveaux comptes/s | Relecture de la vague, s | Préfixe natif canonique, octets | Objets + manifeste, octets | Preuve du premier / du dernier compte, octets |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 32 776 | 4 684 | 791,742 | 41,38 | 232,943 | 1 502 084 079 | 94 254 214 | 71 029 / 73 879 |
| 40 960 | 5 855 | 210,317 | 38,91 | 53,742 | 1 877 320 833 | 117 795 354 | 75 524 / 72 682 |
| 49 152 | 7 027 | 197,342 | 41,51 | 59,858 | 2 252 908 368 | 141 878 921 | 88 557 / 59 473 |

Le premier intervalle comprend la préparation de la genèse et de la commande initiale. Les suivants comprennent la nouvelle réservation, les inscriptions et les contrôles de refus intermédiaires. Le lecteur à froid a rejoué les transactions et vérifié les quorums. Les intervalles de chaque vague excluent la mesure de l’instantané et des preuves du palier précédent. Les octets du préfixe représentent les certificats canoniques avant leur encapsulation en fichiers. La colonne d’instantané compte les objets et l’index natif encodés à ce palier exact. L’arbre des comptes scinde une feuille au-delà de 16 entrées selon les chiffres hexadécimaux du haché du nom. Le nombre d’objets est passé de 4 510 à 5 686 puis à 9 328. Entre les deux dernières vagues, la preuve du dernier titulaire est passée de 72 682 à 59 473 octets tandis que celle du premier s’est allongée. La taille dépend donc du chemin sélectionné. Chaque résultat provient d’un essai sur un hôte Linux partagé. [Chronométrage, racines certifiées et preuves de solde](evidence/stellar-state-waves/cold-readback.json)

Au dernier bloc, les 28 fragments gzip occupaient 1 735 796 541 octets et les 9 330 fichiers d’instantané occupaient 141 890 226 octets. L’archive complète de 9 374 fichiers admis occupait **1 843 445 270 octets**, avec l’empreinte SHA-256 `fc3a2e80ae6461e6425876a7415d14ff6d3f3132fed7a1de62a55896b03ca493`. La relecture intégrale incluant l’instantané terminal a pris 362,214 secondes. Un processus distinct a relu 9 329 objets, reconstruit la racine sélectionnée et vérifié les 49 138 titulaires avec leurs 98 276 clés publiques distinctes en 10,050 secondes au chronomètre et 10,003 secondes de temps processeur. Le système de fichiers local pouvait être en cache. L’archive compacte de 1 558 720 octets permet de vérifier des soldes, des états de commande et des quorums choisis à partir de leurs empreintes externes. La conservation monétaire et l’exécution de chaque bloc antérieur s’établissent par la relecture intégrale. [Reçu de l’archive](evidence/stellar-state-waves/archive.json) · [Restauration de l’instantané](evidence/stellar-state-waves/snapshot-restore.json)

## Financement et refus conservés

Au dernier état, 49 137 nouveaux comptes détenaient toujours cinq unités avec un nonce nul et un seul détenait une unité avec un nonce égal à un. À chaque palier, le premier et le dernier compte inscrit détenaient cinq unités. Les états natifs contenaient 653 097 unités dans les comptes, zéro dans les contrats et 15 dans la commande d’origine. Après la dernière vague, le dernier titulaire a signé un virement ordinaire de 2 unités et payé 2 de frais. Son solde est tombé à une unité. La commande est passée par la soumission, l’examen et l’acceptation. Lors du règlement natif, le travailleur a réclamé 15 unités brutes, payé 3 de frais et reçu 12 unités nettes sur ce bloc. Le séquestre est tombé à zéro. Les preuves compactes conservent les écritures authentifiées du travailleur et du compte de perception juste avant et après le paiement. [Résultat de la vérification sélective](evidence/stellar-state-waves/selective-readback.json)

Le lecteur a rejoué huit propositions refusées sur leurs états parents exacts. Elles incluent un responsable de vérification erroné, une minorité de gouverneurs, une motion périmée, une réservation sans augmentation et une inscription dépourvue de preuve individuelle. À chaque réservation remplie, une inscription supplémentaire correctement signée a aussi été refusée, y compris à 49 152 comptes. L’état certifié est resté intact à chaque refus. Une nouvelle réservation approuvée par la gouvernance pourrait prolonger le registre dans une cérémonie conservant les autorités de signature appropriées. La borne numérique du registre autorise une réservation allant jusqu’à 2⁶³−1. La plus grande réservation effectivement remplie ici compte 49 152 comptes. L’arbre de hachage a également une profondeur maximale de 64 chiffres hexadécimaux. Le nombre de contrats, d’actifs ou de commandes n’a pas augmenté pendant ces vagues. L’indépendance géographique, le débit soutenu de plusieurs producteurs, les marchés de frais, la disponibilité du réseau et la garde future des clés exigent des preuves distinctes. [Refus réels et approbations](evidence/stellar-state-waves/cold-readback.json)

## Reproduire

Utilisez Python 3.12 ou ultérieur, la dépendance Compute `wasmtime==51.0.0`, libsodium et une bibliothèque partagée OpenSSL 3.5 ou ultérieure offrant les deux familles postquantiques. Les exemples emploient le chemin Linux de l’essai. Les critères ont été fixés au commit `06ab29de0bce269bad7b092d5c7c278ee8a0d9ab`. Le producteur provenait de `9be4f644d76776a280388b81f98db1d242588146`. Récupérez les empreintes dans la révision vérifiée du dossier de preuves, indépendamment des fichiers téléchargés. L’archive complète est `SOVEREIGN_OMEGA_49152_Account_State_History.zip`.

```sh
python -m pip install -r sovereign_compute/requirements.txt
evidence=docs/evidence/stellar-state-waves
crypto=/lib/x86_64-linux-gnu/libcrypto.so.3
trial=$(mktemp -d)
(cd "$evidence" && sha256sum -c manifest.sha256)
python -m zipfile -e "$evidence/proofs.zip" "$trial/proofs"
python -m qualification.stellar_state_wave_proofs verify "$trial/proofs" \
  --pins "$evidence/proof-pins.json" --libcrypto "$crypto"
```

Pour rejouer toutes les transitions natives et restaurer l’instantané à partir de son empreinte indépendante, placez l’archive complète reçue séparément dans le répertoire courant. Prévoyez l’espace nécessaire pour le ZIP et son extraction.

```sh
python -m qualification.stellar_state_wave_archive unpack SOVEREIGN_OMEGA_49152_Account_State_History.zip "$trial/history" \
  --sha256 fc3a2e80ae6461e6425876a7415d14ff6d3f3132fed7a1de62a55896b03ca493
python -m qualification.stellar_state_waves verify "$trial/history" \
  --source 9be4f644d76776a280388b81f98db1d242588146 --head "$evidence/head.json" --libcrypto "$crypto"
python -m qualification.stellar_state_wave_proofs restore "$trial/history" \
  --pins "$evidence/head.json" --libcrypto "$crypto"
```

Pour créer des cohortes jetables avec de nouveaux identifiants natifs depuis une copie du dépôt correspondant au commit, exécutez la répétition réduite ou la cérémonie complète.

```sh
python -m qualification.stellar_state_waves certify "$trial/rehearsal" --small --libcrypto "$crypto"
python -m qualification.stellar_state_waves certify "$trial/new-full" --libcrypto "$crypto"
```

## Vérification continue

La tâche `compact-and-small-wheel` s’exécute pour les demandes de fusion, les envois vers `main` et les déclenchements manuels. Elle construit un paquet wheel, l’installe dans un environnement virtuel vierge et exécute Python en mode isolé depuis un répertoire extérieur au dépôt. Elle vérifie l’archive de 1 558 720 octets contre les empreintes publiques fixées et compare le résultat sélectif complet octet par octet. Elle inscrit ensuite de nouveaux titulaires aux paliers de 21, 35 et 63 comptes, règle la commande financée à l’ouverture et rejoue intégralement le nouvel historique à partir du commit du producteur et de l’empreinte terminale conservée séparément. L’intégration continue conserve cet historique, son empreinte terminale et les deux reçus de vérification. [Configuration](../.github/workflows/stellar-state-waves.yml) · [Reçu de l’exécution locale](evidence/stellar-state-waves/ci-rehearsal.json)

Pour exécuter le même contrôle depuis une révision vérifiée, lancez le script ci-dessous avec un nouveau répertoire de sortie à l’extérieur du dépôt. Pour une nouvelle cérémonie de 49 152 comptes, déclenchez manuellement `STELLAR funded state expansion` en donnant à `full_source` l’identifiant exact du commit sur 40 caractères. La valeur `9be4f644d76776a280388b81f98db1d242588146` sélectionne le code du producteur d’origine. Chaque nouvelle cérémonie crée ses propres clés et sa propre genèse. Le spécimen documenté ci-dessus conserve ses engagements d’état publics et l’empreinte de son archive d’origine. [Script de vérification](../scripts/stellar_state_wave_ci.sh)

```sh
bash scripts/stellar_state_wave_ci.sh "$PWD" "$(git rev-parse HEAD)" "$trial/ci-small" small
```
