# Rejouer le séquestre historique avec une version ultérieure

[English](STELLAR-DOMAIN-SOURCE-PROVENANCE.md)

Un paquet wheel installé depuis une version ultérieure a rejoué les cinq blocs natifs et les deux journaux signés d’origine. Il a aussi reproduit sept refus liés à la provenance du code. Le lecteur a retrouvé le paiement de 17 unités d’essai, le retour autorisé de 5 et le lot immobilisé de 11 avec sa réserve de frais de 2. Tous les champs du reçu historique, à l’exception de la durée, correspondent au reçu publié d’origine. Le même paquet a produit puis vérifié une nouvelle cérémonie sans valeur financière, avec de nouvelles clés, une genèse distincte et les mêmes résultats économiques. [Reçus et profils du code](evidence/stellar-domain-replay-succession/)

Le producteur d’origine a inscrit dans sa trace l’empreinte SHA-256 de chacun de ses 15 fichiers déclarés. Le lecteur authentifie cet inventaire à partir d’une empreinte calculée indépendamment sur l’arbre Git du producteur. Il contrôle séparément les fichiers installés au moyen des deux profils vérifiés ci-dessous. La version ultérieure a modifié `qualification/native_account_expansion.py`. La nouvelle empreinte identifie le fichier exécuté dans cette version, tandis que la trace historique exige toujours l’ancienne. Trois engagements externes identifient l’état natif terminal, les autorités des domaines et la trace d’exécution. Pour une nouvelle cérémonie produite sous une autre révision, les fichiers déclarés par le producteur doivent correspondre aux fichiers installés. [Lecteur](../qualification/stellar_domain_reader.py) · [Expérience sur les domaines](STELLAR-DOMAIN-ESCROW-FR.md)

| Rôle | Commit Git | Arbre Git | SHA-256 de l’inventaire de 15 fichiers |
| --- | --- | --- | --- |
| Producteur d’origine | `ae5d545bee21252937edf42cbe92ed00aa8cbf03` | `25d724418f567c8d04a40cc17127dcaacc446cb0` | `b61c69ef7fea75dc53bd20d1ce94cb1241827b0fc7cb18803a313eab64f9d2a4` |
| Dépendances de la version ultérieure vérifiée | `fa59052194132d47290bc587a0adcbc917cdd053` | `62742f0a92e91cc908da748f7f780e02de157e11` | `ff7b99de4eca9a84a473f16d981aef43b21ce18a2c1a3230c48b17d0ec6cb7ec` |

Depuis un clone contenant les deux objets Git, les commandes suivantes calculent chaque profil avec Git et la bibliothèque standard de Python. Le script lit les noms et le contenu des fichiers dans le commit sélectionné. Le paquet wheel installé peut ensuite rejouer l’archive signée hors ligne avec les empreintes choisies séparément. [Script d’extraction](../scripts/stellar_domain_source_profile.py)

```sh
profils=docs/evidence/stellar-domain-replay-succession
python scripts/stellar_domain_source_profile.py ae5d545bee21252937edf42cbe92ed00aa8cbf03 | cmp - "$profils/producer.json"
python scripts/stellar_domain_source_profile.py fa59052194132d47290bc587a0adcbc917cdd053 | cmp - "$profils/successor.json"
(cd "$profils" && sha256sum -c manifest.sha256)
```

Les contrôles ont interverti les révisions du producteur historique et du nouveau producteur dans les deux sens, fourni une révision étrangère, remplacé l’inventaire historique par l’inventaire ultérieur, supprimé un fichier déclaré et modifié un fichier installé avant de relire chacun des deux historiques. Les deux inventaires modifiés ont reçu une nouvelle empreinte de trace. Les sept commandes ont renvoyé le code de sortie 2. Une fois les octets d’origine rétablis, les deux cérémonies ont de nouveau passé la vérification en l’absence de métadonnées Git. Les deux profils couvrent les 15 fichiers déclarés à l’origine. Les essais exercent aussi le comportement cryptographique et comptable natif. Toute modification d’une autre dépendance exige une qualification comportementale distincte. [Sept refus et résultats de relecture](evidence/stellar-domain-replay-succession/replay-succession.json) · [Tests de régression](../tests/test_stellar_domain_escrow.py)

## Portefeuille RC.7 et lecteur natif

Au commit `a270e0efe74395dc0d72cb21dad51d5497c24758`, le paquet installé incluait la consultation des commandes liées à leur commanditaire provenant de `d12f9ffedb1acfdc59e33e2746a8d6073e5773c5`. L’engagement du producteur d’origine porte toujours sur 15 fichiers. Le lecteur authentifie aussi huit fichiers exécutés par le portefeuille, les commandes, l’interface en ligne de commande et les preuves d’état natives. Les trois profils de 23 fichiers restent disponibles. Le nouveau profil porte l’empreinte `71e73afc74a0d77458f8653d3417bf9b785178bbe0c33005f2b89e14d677d914`. Un contrôle distinct a comparé les 455 modules Python installés et 82 autres fichiers du paquet aux objets Git du commit retenu. L’inventaire complet porte l’empreinte SHA-256 `59f26453e07598cc8ef4bbf4b0bad8317b21766c06f7b473464ac4be2096bb23`. [Inventaires et qualification](evidence/stellar-native-sdk-replay/)

Ce paquet a reproduit le reçu des cinq blocs des deux domaines et les cinq points de contrôle historiques de l’étude de 49 152 comptes. Il a aussi produit et rejoué un nouvel historique des domaines et un nouvel historique de 63 comptes. Les neuf tests des domaines et les 13 tests Frontier Capture ont réussi, dont la consultation depuis le portefeuille et la ligne de commande native. Au bloc 4 719 de l’archive de 32 776 comptes, le portefeuille a vérifié la commande réglée de 17 unités de `sponsor-2` et la commande remboursée de 5 unités de `sponsor-3`. Les deux séquestres étaient à zéro. Chaque preuve d’appartenance mesurait 50 795 octets. La restauration a authentifié 4 519 objets d’état, trois votes de validateurs et l’état engagé de 80 502 104 unités. Le lecteur historique et le contrôle exact du paquet courant ont refusé un SDK modifié. Le rétablissement du véritable SDK antérieur a permis la relecture sous le profil historique déjà enregistré. Le contrôle du paquet courant a détecté la substitution. [Commandes historiques](evidence/stellar-native-sdk-replay/recovered-wallet-jobs.json) · [Contrôles adverses](evidence/stellar-native-sdk-replay/combined-adverse.json)

Lancez le contrôle du paquet installé dans un nouveau répertoire extérieur au dépôt. La deuxième commande lit directement l’archive de 32 776 comptes fournie séparément et son instantané terminal. Elle utilise l’état terminal de confiance conservé dans ce dépôt. [Contrôle du paquet](../scripts/stellar_state_wave_ci.sh) · [Lecteur du portefeuille](../scripts/stellar_recovered_wallet_jobs.py)

```sh
essai=$(mktemp -d)
bash scripts/stellar_state_wave_ci.sh "$PWD" "$(git rev-parse HEAD)" "$essai/ci" small
"$essai/ci/environment/bin/python" -I scripts/stellar_recovered_wallet_jobs.py \
  SOVEREIGN_OMEGA_32776_Account_Funded_History.zip \
  --sha256 e1521fdc1b14d5e0a706a8cfe82d2217098eb7f8420ecb68c9c2d43e4b91ab13 \
  --head docs/evidence/stellar-native-sdk-replay/recovered-wallet-head.json \
  --libcrypto /lib/x86_64-linux-gnu/libcrypto.so.3
```
