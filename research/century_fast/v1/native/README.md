# The six purchases · Les six achats

**Isolated, valueless TEST.** No active network, wallet, private key or financial authority is required. The experiment creates its own public evidence. It never extends an earlier origin.

**TEST isolé, sans valeur.** La vérification ne nécessite ni réseau actif, ni portefeuille, ni clé privée, ni pouvoir financier. L’essai crée ses propres pièces publiques et laisse intacts tous les historiques antérieurs.

## 01  /  Reproduce the checks · Refaire les vérifications

From this folder, run the following in a POSIX shell with Python 3.12 and OpenSSL 3.5 or later. Compare the reported origin and tip with independently trusted pins. A digest found only in the same download cannot authenticate the publisher.

Depuis ce dossier, lancer les commandes suivantes dans un interpréteur POSIX avec Python 3.12 et OpenSSL 3.5 ou une version ultérieure. Comparer l’origine et la tête aux empreintes obtenues d’une source de confiance distincte. Une empreinte livrée dans le même téléchargement ne suffit pas à authentifier l’éditeur.

```sh
origin='40f543cb7619427c8bae1cec6970c842004be59db9ce877edd656ae9704c120c86a68ffe7343658391c5a513a990099b:b5c563f81502fe7895f20b33e5b3884572984eecebde4b1050ae3e4b00fb96b9e75b8b3f9918e250b55f32cec3282ba6'
tip='4571094122cbd349bf9afaf189cd7b423be44845c90604b26e764ab304433b2a93339a279b3878c115f08d998870c48b:3e33f91d4125d7ede3976eefd336a0710b7e31172a358488100f3292ebb50bfe683df8597dd0265da9406d5f1f942736'
python3 -B verify.py --origin "$origin" --tip "$tip"
```

The independent reader uses no producer code. It reconstructs the input projection from `../data/fast.csv`, reads the compressed proof directly, checks predecessor policies and pair signatures, reconstructs each transfer and fee, and rejects one altered copy per signature component. This mode checks participant authorization, signature structure, account movements, receipt and checkpoint commitments. Complete constitutional admission and state-root recomputation require the native replay below.

Le vérificateur indépendant n’importe aucun code du producteur. Il reconstruit les entrées à partir de `../data/fast.csv`, lit directement l’archive, contrôle les politiques antérieures et les paires de signatures, puis recalcule chaque transfert et chaque frais. Il vérifie aussi le rejet d’une copie altérée de chaque composante. La validation complète des pouvoirs constitutionnels et le recalcul des racines d’état exigent le rejeu natif ci-dessous.

## 02  /  Native replay · Rejeu natif

Use a local clone of [CRYPTOGENESIS](https://github.com/MontrealAI/CRYPTOGENESIS) with all three exact commits in `runtime.py` available. The reconstruction reads Git objects without changing the checkout. Use a fresh Linux x86-64 environment, Node 24, libsodium, matched OpenSSL 3.5 and libcrypto, and the hash-locked Wasmtime wheel in a trusted offline wheelhouse. The isolated transfers use no EVM execution.

Utiliser une copie locale du dépôt contenant les trois révisions indiquées dans `runtime.py`. La reconstruction lit les objets Git et ne modifie pas la copie de travail. Prévoir un environnement Linux x86-64 vierge, Node 24, libsodium, OpenSSL 3.5 et la bibliothèque libcrypto correspondante, ainsi que la distribution Wasmtime à empreinte vérifiée dans une réserve locale de paquets. Les transferts isolés n’exécutent aucun programme EVM.

```sh
set -eu
umask 077
box=$(mktemp -d)
python3 -m venv "$box/env"
py="$box/env/bin/python"
"$py" -m pip install --no-index --find-links "$WHEELHOUSE" --require-hashes --no-deps -r pinned-wasm.txt
"$py" -B runtime.py "$REPO" "$box/runtime"
export PYTHONPATH="$box/runtime"
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
"$py" -B verify.py --native --origin "$origin" --tip "$tip"
```

`--evp` selects the in-memory OpenSSL backend instead of spawning a command for each component. The source-only runtime checkpoint used in the experiment matched the six adapter hashes in `runtime.py`. The public base ledger and exact integration hook were separately compared byte for byte. Fresh installation via the Git-based helper is a reconstruction route, not evidence that every dependency is preinstalled.

L’option `--evp` sélectionne le moteur OpenSSL en mémoire. Les six adaptateurs récupérés concordent avec les empreintes de `runtime.py`. La comparaison octet par octet a également porté sur le registre de base et son point d’intégration. Le script de reconstruction par Git suppose la présence des dépendances indiquées.

For an authorized reviewer with the original private R3.18 review archive, first verify the archive SHA-256 in `historical.json`. Set `SOURCE` to its authenticated `source/R3.18-source-commitments.json` beside the four corresponding Markdown originals. Make a new experiment with the following commands. Never place that private source in a public directory.

Les personnes autorisées qui détiennent les documents privés de R3.18 peuvent d’abord vérifier l’empreinte SHA-256 de l’archive dans `historical.json`. Faire pointer `SOURCE` vers `source/R3.18-source-commitments.json`, dans le même dossier que les quatre documents Markdown authentifiés. Pour un nouvel essai, exécuter les commandes suivantes. Les sources privées demeurent hors des répertoires publics.

```sh
"$py" -B produce.py ../data/fast.csv "$SOURCE" "$box/new"
new_origin=$("$py" -c 'import json,sys; print(json.load(open(sys.argv[1]))["origin"])' "$box/new/run.json")
new_tip=$("$py" -c 'import json,sys; print(json.load(open(sys.argv[1]))["tip"])' "$box/new/run.json")
"$py" -B verify.py --native --folder "$box/new" --origin "$new_origin" --tip "$new_tip"
```

Fresh keys and signatures deliberately change each new origin, tip, byte stream and timing. Only a retained proof can reproduce the historical digests. The commands above test internal consistency of a new run. Establish independent trust separately.

Chaque essai produit de nouvelles clés, signatures et empreintes. La durée varie également. Seule la preuve conservée permet de retrouver les empreintes historiques. Les commandes ci-dessus vérifient la cohérence interne du nouvel essai. La confiance dans son origine doit s’établir séparément.

## 03  /  Causal scope · Portée causale

The H1 personal-owner authorization binds the SHA-256 of the seven sampled monthly projections and delegation month. The buyer is funded exactly for one selected 1,000-atom purchase plus nine atoms of fees in each positive month. The seller is enrolled with one atom. Fees total 100 atoms including enrollment, owner and service actions. A separate fully reserved service claim pays 100 atoms during a temporary loss of Governor quorum. No claim, transfer or fee represents USD revenue. The test does not replay all customers or reproduce modeled committee size.

L’autorisation personnelle au bloc H1 lie les sept observations mensuelles et le mois de délégation à leur empreinte SHA-256. L’acheteur reçoit exactement de quoi régler un achat de 1 000 atomes et neuf atomes de frais pour chacun des mois retenus où la demande est positive. Le vendeur reçoit un atome à l’inscription. Les frais totalisent 100 atomes, toutes opérations comprises. Une créance distincte entièrement provisionnée donne lieu à un paiement de 100 atomes pendant une perte temporaire du quorum. Ces mouvements ne constituent aucun revenu en dollars américains. L’essai ne reproduit ni la clientèle complète ni les comités projetés.

| Month · Mois | Native result · Résultat natif |
|---|---|
| 2027-01, 2027-07 | H4 and H5 purchases · Achats aux blocs H4 et H5 |
| 2028-08 | H9 ordinary governance, retirement final · Gouvernance ordinaire, fin irréversible du mandat initial |
| 2030-01 | H10 purchase, H11 recovery enrolled · Achat, puis inscription du mécanisme de récupération |
| 2035-01, 2039-01 | H12 buyer recovery, H13 voluntary validator handoff · Rétablissement de l’acheteur et relève volontaire d’un validateur |
| 2060-12 | H14 purchase at month 408 · Achat au 408ᵉ mois |
| 2067-01 | Zero purchases, hot state discarded · Aucun achat, état de travail abandonné |
| 2067-02 | H15 payment after replay, H20 prior claim, H25–H30 six credential recoveries · Paiement après rejeu, créance acquise et rétablissement de six jeux de clés |
| 2126-12, 2127-01 | H32 last payment, H33 time marker · Dernier paiement et repère de fin de période |

Direct certificates use three of four validator identities and two of three checkpoint witnesses under common control. All blocks contain one operation. The historical profile has no certified block timestamp. Only operating actions carry modeled UTC. Transaction months are aligned through the signed projection and the frozen order. Two cold reconstructions discarded in-memory ledger state while retaining the original proof. There was no physical destruction, key loss in the field, independently operated quorum, network-round deployment, or constitutional amendment. Temporary absence could not be reclassified by inserting a permanent flag. Formal permanent loss adjudication and independent reviewer replacement remain outside this native sample. All 163 operational HOLDs remain.

Chaque certificat direct repose sur trois identités de validation sur quatre et deux témoins sur trois, sous administration commune. Chaque bloc contient une opération. Seules les décisions de fonctionnement indiquent une heure UTC simulée. Le profil ne certifie aucun horodatage de bloc. L’ordre prédéfini et la projection signée situent les paiements dans le temps. Deux reconstructions à froid ont conservé la preuve originale. L’exercice ne démontre ni destruction physique, ni perte réelle de clés, ni indépendance du quorum, ni déploiement des tours de consensus. Aucun amendement constitutionnel n’a été adopté. L’ajout d’un indicateur ne suffisait pas à transformer une absence temporaire en vacance permanente. La constatation formelle d’une perte permanente et la relève indépendante des examinateurs dépassent la portée de cet essai. Les 163 réserves opérationnelles demeurent en vigueur.

## 04  /  Predecessors · Travaux antérieurs

`historical.json` separates fresh checks from previously reported signature results. The checks in `check_history.py` and `check_committee.py` require the corresponding retained directories, which remain private. Each of the 12 MILLENNIUM archives passed its internal inventory before assembly. Publicly derivable MILLENNIUM fixture keys provide reproducibility only. The four-peer observations include the failed v2 retry gate and independently replayed v2 and v3 histories. The 49-process calibration covers one local proposer-loss exercise. Observed wall times and packet bytes are fixture-specific.

Le fichier `historical.json` distingue les vérifications actuelles des résultats de signature antérieurs. Les scripts de contrôle des historiques exigent les répertoires d’origine, qui demeurent privés. Les inventaires internes des 12 archives MILLENNIUM concordent. Les clés de démonstration qui y sont utilisées sont publiquement reconstituables. L’essai à quatre processus conserve l’échec du critère de reprise de la version 2 et les deux rejeux indépendants. Les mesures à 49 processus décrivent un seul exercice local avec perte du proposant initial. La durée et les octets observés ne se généralisent pas à tous les réseaux.

## 05  /  Proof storage · Conservation des preuves

`python3 -B retention.py` reads H4 and adds one raw signature pair per instruction and two per projected block for witnesses. This assumes the 128-byte entry is compact metadata only. The underlying certificates are already part of modeled storage. At unchanged demand the century rises from 13.30 to 432.49 decimal TB for one copy. The last month needs 53 of the 192 modeled 9 GB lanes for retention. None of the months exhausts this storage budget. This sensitivity excludes key histories, indexes, framing, replication, recovery reads, and operating or economic responses. It establishes no production capacity.

La commande `python3 -B retention.py` lit le bloc H4 et ajoute une paire de signatures brutes par instruction, puis deux par bloc projeté pour les témoins. Elle suppose que les 128 octets par entrée ne contiennent que les métadonnées. Le modèle compte déjà les certificats. À demande constante, une copie passe de 13,30 à 432,49 To décimaux sur le siècle. Le dernier mois mobiliserait 53 des 192 unités de capacité de 9 Go. Le stockage seul ne dépasse la capacité prévue dans aucun mois. Les historiques des clés, les index, l’encapsulation, la réplication, les lectures de récupération et les effets sur l’exploitation et l’économie restent à évaluer.

## 06  /  Process check · Vérification multiprocessus

A separate local preflight exercised four validators and three witnesses on a different one-block TEST origin. After shutdown, the verifier reopened all seven SQLite databases in read-only mode, compared the certified block, counted three durable votes and authenticated two checkpoint signatures. This preflight qualifies neither the 33-block history as a multiprocess run nor the seven roles as independently controlled. To conduct a fresh preflight in the environment from §02, run `"$py" -B local_processes.py "$box/preflight" "$SOURCE"`. Only loopback connections are used. Keep the resulting local stores private.

Un essai distinct a réuni quatre validateurs et trois témoins sur une autre chaîne TEST à un bloc. Après l’arrêt, la vérification a rouvert les sept bases SQLite en lecture seule, comparé le bloc certifié, compté trois votes persistants et authentifié les signatures de deux témoins. Cet essai ne démontre ni l’indépendance des rôles ni l’exécution des 33 blocs en mode multiprocessus. Pour le répéter dans l’environnement de la section 02, utiliser la commande ci-dessus. Les connexions sont strictement locales. Conserver les bases de données hors des répertoires publics.
