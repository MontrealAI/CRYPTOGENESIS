# SOVEREIGN Ω · Commencer ici

[English](START-HERE-EN.md) · [Téléchargements](https://github.com/MontrealAI/CRYPTOGENESIS/releases) · [Explorateur archivé](https://montrealai.github.io/CRYPTOGENESIS/fr.html) · [Développeurs et agents IA](BUILD-AND-AGENTS-FR.md)

<a id="start"></a>

## Choisir un parcours

Pour le SOV natif, consultez le [guide de GENESIS ∞ v1.0.0](GENESIS-PARTICIPATION-FR.md#sov) et vérifiez [l’état du réseau](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/etat.html#genesis).

**Guide TEST historique.** Les exemples ci-dessous utilisent un registre distinct et des unités sans valeur financière. Le titulaire autorise une opération, les validateurs la vérifient et la certifient, puis un lecteur peut rejouer l’historique. CRYPTOGENESIS Ω fournit les mécanismes de transition cryptographique et de vérification historique. Les profils facultatifs de SOVEREIGN COMPUTE Ω exécutent des applications et des mandats financés. Les actifs Ω décrivent qui peut exploiter une capacité numérique. FRONTIER Ω fournit des éléments de recherche qu’un évaluateur peut vérifier avant d’accepter une contribution.

| Mon objectif | Point de départ |
|---|---|
| Essayer le logiciel, faire un paiement ou ouvrir un portefeuille | [Première transaction locale](#quick-start) · [Portefeuille](#wallet) |
| Installer, surveiller ou restaurer un nœud | [Exploitation](#operate) · [Profils de déploiement](#deploy) |
| Créer une application ou confier une tâche limitée à un agent | [Développement](BUILD-AND-AGENTS-FR.md#developers) · [Agents IA](BUILD-AND-AGENTS-FR.md#agents) |
| Évaluer un résultat scientifique, un actif ou un paiement | [Exemple d’actif](#assets) · [Comptabilité](#money) · [Vérification indépendante](#verify) |
| Comprendre une évolution, une menace ou une panne | [Évolution](#evolution) · [Architecture](#security) · [Dépannage](#troubleshooting) |

L’explorateur montre l’historique de Network 001. Sa hauteur est celle de l’archive. Cet exercice local ne demande ni achat, ni dépôt, ni distributeur public d’unités. Ces exercices ne transfèrent aucun SOV.

<a id="install"></a>

## Télécharger, authentifier et installer

**[Télécharger GENESIS ∞ v1.0.0](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-v1.0.0)** · [Vérifier la distribution fondatrice exacte](https://github.com/MontrealAI/CRYPTOGENESIS/blob/9ace5995a423c160bb2f865d4da60416dd1628dc/docs/SOVEREIGN-PRODUCTION-PUBLICATION.md) · [Résultats des essais du portefeuille](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/telechargements.html#platform-results) · [État du réseau](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/etat.html#genesis).

Les commandes RC.4 ci-dessous reproduisent un parcours TEST historique sans valeur financière; elles ne constituent pas la procédure de vérification de GENESIS ∞. Utilisez le vérificateur correspondant à la version v1.0.0. Ne mélangez pas manifestes, profils réseau ou archives.

L’exemple reproductible ci-dessous vise la [RC.4](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.4) et sa [révision source](https://github.com/MontrealAI/CRYPTOGENESIS/commit/fc7292966425201d95f7b928647f9ef3612d764f). Pour vérifier une autre version, sélectionnez son étiquette, sa révision et les instructions de cette édition. Les [mesures de capacité et les conditions d’exploitation](CIVILIZATION-READINESS-FR.md) précisent ce qui a été exercé.

Confirmez la **révision approuvée de 40 caractères** par un canal de confiance indépendant et affectez-la avec `export REVIEWED_SHA=...`. Utilisez GitHub CLI avec la vérification des attestations, Python 3.12 ou ultérieur et un outil SHA-256. Arrêtez l’installation si la vérification de l’identité, de la signature ou d’une empreinte échoue. [Publication et vérification](TESTNET-PRERELEASE.md)

```sh
TAG=sovereign-testnet-v0.1.0-rc.4
mkdir release-download
cd release-download
gh release download "$TAG" --repo MontrealAI/CRYPTOGENESIS
gh attestation verify SHA256SUMS --bundle SHA256SUMS.sigstore.json \
  --repo MontrealAI/CRYPTOGENESIS \
  --signer-workflow MontrealAI/CRYPTOGENESIS/.github/workflows/testnet-prerelease.yml \
  --source-ref "refs/heads/release/$TAG" --source-digest "${REVIEWED_SHA:?}"
python -c 'import json,os; assert json.load(open("provenance.json"))["source"] == os.environ["REVIEWED_SHA"]'
sha256sum --check SHA256SUMS
```

Sous macOS, remplacez la dernière commande par `shasum -a 256 -c SHA256SUMS`. Sous Linux, installez le paquet wheel vérifié dans un environnement neuf. Gardez les deux terminaux dans ce répertoire. La commande `doctor` doit afficher `"ok": true` après l’essai des fournisseurs cryptographiques.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --no-index --no-deps ./cryptogenesis_omega-0.1.0-py3-none-any.whl
python -m cryptogenesis doctor
```

| Plateforme | Installation et contrôle |
|---|---|
| Debian/Linux ou poste Ubuntu | Python 3.12+, venv, pip, libsodium et OpenSSL 3.5+ avec Ed25519, ML-DSA-65 et SLH-DSA-SHA2-128f. Sous Debian trixie les paquets système sont `openssl` et `libsodium23`. Exécutez `openssl version -a`, puis `doctor`. D’anciennes versions Ubuntu peuvent manquer de fournisseurs. Utilisez alors le conteneur assorti ou une chaîne d’outils distincte validée. Conservez les bibliothèques système. |
| Portefeuille Linux | Décompressez le fichier vérifié `SOVEREIGN-WALLET-<source>.tar.gz`, entrez dans le dossier extrait, lancez `./install-wallet`, puis **SOVEREIGN Ω Wallet** depuis Applications. |
| macOS 14+ en évaluation | Installez les prérequis avec `brew install python@3.13 openssl@3 libsodium`, extrayez le ZIP macOS et ouvrez l’application sur le poste d’évaluation autorisé. Elle est distribuée sans signature de plateforme. Vérifiez le résultat hébergé correspondant à votre architecture. |
| Windows x64 en évaluation | Extrayez le ZIP Windows x64 vérifié, exécutez `Install-Wallet.cmd` et ouvrez **SOVEREIGN Wallet** dans le menu Démarrer. Le moteur est inclus. Conservez la politique de sécurité de l’hôte pour les paquets non signés. |
| Validateur et conteneur Linux amd64 | Utilisez l’archive OCI et son inventaire SBOM. L’exécutable ELF séparé requiert la bibliothèque partagée et la bibliothèque standard de la version CPython correspondante ainsi que les dépendances système. L’installation du wheel ne fournit pas, à elle seule, cette interface binaire. [Commandes du conteneur et inspection](VALIDATOR-IMAGE-SBOM.md) |
| Code source et compilation | Décompressez l’archive authentifiée `CRYPTOGENESIS-SOVEREIGN-<source>.tar.gz` pour les essais, le développement, les exemples et le SBOM source. Un dépôt Git est nécessaire aux outils qui contrôlent l’ascendance. Utilisez l’étiquette approuvée. [Compilation et essais](BUILD-AND-AGENTS-FR.md#developers) |

Pour le téléchargement OCI authentifié sous Linux amd64, utilisez Skopeo et un moteur Docker local. Le diagnostic isolé ne demande aucun port publié.

```sh
gzip -dc validator-linux-amd64.oci.tar.gz > validator.oci.tar
skopeo copy "oci-archive:$PWD/validator.oci.tar" docker-daemon:sovereign-validator:verified
docker run --rm --network none --read-only --cap-drop ALL --security-opt no-new-privileges sovereign-validator:verified doctor
```

<a id="quick-start"></a>

## Effectuer sa première transaction locale

Sous Linux ou macOS, utilisez le wheel installé. Cet exercice démarre le **réseau de référence** avec quatre processus locaux. Sa genèse crée les comptes jetables approvisionnés `alice` et `bob` avec de nouvelles clés. Le portefeuille de bureau utilise un profil de réseau natif distinct. Commencez dans un dossier privé neuf. Le terminal A crée le réseau une seule fois et le laisse fonctionner.

```sh
umask 077
python -m cryptogenesis init --pq-only --directory localnet
python -m cryptogenesis network --directory localnet --base-port 8761
```

Dans le terminal B, ouvrez le même répertoire et activez le même environnement avec `. .venv/bin/activate`. L’interface de commande affiche les soldes. Consignez l’identité de la genèse, envoyez une unité d’essai puis rejouez l’historique certifié. Conservez le reçu.

```sh
python -m cryptogenesis status --directory localnet > before.json
python -m cryptogenesis transfer --directory localnet --sender alice --recipient bob --amount 1 > transfer.json
python -m cryptogenesis status --directory localnet > after.json
python - <<'PYCODE'
import json
from pathlib import Path
from cryptogenesis.archive import write_archive
from cryptogenesis.network import Coordinator
head, blocks = Coordinator(Path("localnet")).snapshot()
before, receipt, after = (json.load(open(name)) for name in ("before.json", "transfer.json", "after.json"))
assert before["chain_id"] == head.chain_id and after["tip"] == receipt["block_id"]
assert after["accounts"]["bob"]["balance"] == before["accounts"]["bob"]["balance"] + 1
write_archive(Path("certified.jsonl"), head.genesis, blocks)
PYCODE
CHAIN=$(python -c 'import json; print(json.load(open("before.json"))["chain_id"])')
TIP=$(python -c 'import json; print(json.load(open("transfer.json"))["block_id"])')
python -m cryptogenesis verify certified.jsonl --expected-chain-id "$CHAIN" --expected-tip "$TIP"
```

À la hauteur 1, le JSON doit indiquer `verified: true` et `terminal_tip_checked: true`. Les engagements proviennent de votre propre cérémonie et du reçu local. Pour l’archive d’un autre opérateur, obtenez l’identité de la chaîne et la tête par une voie distincte. Dans A, appuyez sur **Ctrl+C**, puis relancez uniquement la même commande `network` avec le même répertoire et les mêmes ports. Dans B, comparez les états complets.

```sh
python -m cryptogenesis status --directory localnet > restarted.json
python -c 'import json; assert json.load(open("after.json")) == json.load(open("restarted.json")); print("OK")'
```

Le résultat `OK` confirme les mêmes comptes, soldes, compteurs, politiques, chaîne et tête. Arrêtez le service au premier plan avec Ctrl+C. Un essai automatisé sur Debian 13 amd64 à partir du wheel candidat local a pris 8,44 secondes, de la création de l’environnement virtuel au rejeu et au redémarrage (Python 3.12.16, OpenSSL 3.5.9, dépendances déjà présentes). Le téléchargement, l’authentification distante et le temps de lecture ou de saisie sont exclus de cette mesure.

<a id="wallet"></a>

## Utiliser le portefeuille

Depuis le wheel installé, `sovereign-wallet --launch` ouvre une session locale privée. Sous **Réseau**, importez le profil natif public de l’opérateur, puis indiquez son empreinte obtenue indépendamment et sa passerelle HTTPS. Ouvrez un nouveau compte dans **Coffre**. Sauvegardez le coffre chiffré et conservez sa phrase secrète séparément. Transmettez uniquement la carte de réception au parrain inscrit. Après l’inscription, un titulaire peut envoyer des unités d’essai à l’adresse liée à votre chaîne. Il n’existe pas de versement public automatique.

Sous **Envoyer**, vérifiez le destinataire, le montant exact, les frais, le compteur et l’échéance. Un autre payeur signe son propre rôle s’il prend en charge les frais. Synchronisez après l’envoi et vérifiez l’inclusion certifiée. Après une coupure, reprenez exactement l’enveloppe signée dans la boîte d’envoi. Le guide explique aussi la restauration chiffrée, le renouvellement, la récupération et la rotation des clés. [Guide du portefeuille](WALLET-FR.md)

![Vue mobile française du portefeuille montrant le solde vérifié du destinataire et la hauteur du bloc](screenshots/wallet-mobile-fr.png)

Cette capture provient du portefeuille candidat installé sur un réseau jetable. Dans cet exercice, le destinataire a vérifié un transfert aux frais parrainés, puis le titulaire a effectué la rotation et la récupération de ses clés.

<a id="operate"></a>

## Surveiller, arrêter et restaurer

Pour l’exercice de référence, lancez `python -m cryptogenesis status --directory localnet` dans le terminal B. Comparez l’identifiant, la hauteur et la tête au reçu conservé. Une chaîne inactive peut rester à la même hauteur jusqu’à la prochaine transaction. Le terminal du réseau signale les processus interrompus. Un certificat peut exister avant l’accusé de réception de tous les pairs. Les champs `certificate_validators` et `committed_nodes` du reçu distinguent les deux états.

Une fois le réseau local arrêté, sauvegardez **tout le répertoire privé**, y compris les verrous de vote, les politiques et les données de contrôle, sur un support à accès restreint. Conservez séparément l’historique public, les engagements récents authentifiés et les sauvegardes privées. Un seul signataire par rôle doit rester actif. Restaurez sur un hôte isolé, ancien signataire arrêté, reprenez la même genèse, comparez la tête puis rouvrez l’admission. En cas de livraison incertaine, reprenez le fichier d’origine avec `python -m cryptogenesis resume --directory localnet --pending CHEMIN_DU_REÇU_ORIGINAL`. Conservez les verrous en présence de votes incompatibles. [Reprise de référence](OPERATIONS.md) · [Historique natif authentifié](HISTORY.md) · [Services Ubuntu](UBUNTU-TESTNET-SERVICES-FR.md)

<a id="deploy"></a>

## Choisir le profil de déploiement

| Profil | Qualification et mise en place |
|---|---|
| Poste local / quatre processus | Le démarrage rapide exerce une administration, une machine et quatre processus validateurs isolés. L’interface de référence reste locale. |
| Organisation unique, exploitation persistante | Installez la version exacte avec comptes de service distincts et magasins de clés protégés. Vérifiez l’identité des services, la genèse, les certificats, les ports restreints, la rétention, l’espace disque, les engagements hors ligne et une restauration attestée avant d’admettre des clients. Isolez les charges de recherche GPU du consensus. [Déploiement et reprise sous Ubuntu](UBUNTU-TESTNET-SERVICES-FR.md) |
| Plusieurs hôtes | Inscrivez chaque hôte et l’identité certifiée de chaque pair. Contrôlez le registre de quatre ou sept validateurs, le TLS mutuel et la distribution indépendante des points de contrôle. Un essai hébergé décrit la topologie et la période observées. [Cérémonie](REGENESIS-DEPLOYMENT.md) · [Contrôles préalables](SOVEREIGN-DEPLOYMENT-PREFLIGHT.md) |
| Administrations indépendantes / production future | Exigez garde, domaines de panne, témoins et budgets indépendants, avec exercices de reprise sur l’infrastructure cible. Le service en production et toute valeur financière exigent des autorisations distinctes. [Décisions de mise en service](PUBLIC-TESTNET-MATRIX.md#français) |

<a id="assets"></a>

## Enregistrer, licencier et exploiter un actif

Un actif Ω relie une identité durable à la description scellée de ses capacités par le titulaire. La licence accorde des droits d’exploitation précis. Dans l’exemple du compteur, le titulaire enregistre son instrument, un acquéreur paie la licence et l’exerce, puis une partie de ce reçu finance un deuxième instrument. L’historique natif vérifie les deux rémunérations signées et les droits associés. SQLite recalcule indépendamment les mesures à partir de relevés publics à la minute. Un droit technique vaut pour les permissions inscrites. Livraison physique, titre juridique et ventes à des tiers exigent des justificatifs externes. [Reproduire les 11 blocs et la comparaison classique](PRODUCTIVE-FRONTIER.md) · [Enregistrement, licence et règlement](OMEGA-ASSETS.md#français)

<a id="money"></a>

## Lire les soldes, les frais et le financement

La genèse certifiée fixe le plafond et la dénomination de chaque réseau d’essai. Utilisez des unités de base entières ou des chaînes décimales exactes. Le rejeu rapproche soldes, avoirs des contrats et séquestres des mandats avant de vérifier le plafond. Les frais transfèrent des unités existantes. La réserve finie de contribution et les sources renouvelables ont des comptabilités distinctes. Recettes externes, virements internes, subventions et ventes synthétiques renseignent sur des réalités économiques différentes. [Audit de l’offre et tableau des preuves](MONETARY-RESEARCH-FR.md) · [Contrôles arithmétiques](MONETARY-ARITHMETIC.md)

<a id="evolution"></a>

## Rejouer une transition technologique

L’archive de neuf blocs certifiés conserve le même mandat financé lorsque changent la cryptographie, le consensus, le stockage et le transport. Les propriétaires conservent soldes et autorisations. L’activation suit la hauteur et les descripteurs autorisés. Depuis le dépôt Git à la révision exacte, vérifiez l’archive avec `python -m qualification.evolution_receipt verify RÉPERTOIRE_ARCHIVE --pins ENGAGEMENTS_FIABLES.json --source RÉVISION_GIT_EXACTE`. Arrêtez si le descripteur autorisé, la racine d’état ou la tête diverge. L’observateur de recherche peut proposer un candidat; l’activation relève de la gouvernance. [Génération, rejeu hors ligne et renouvellement des preuves](UNIVERSAL-EVOLUTION.md)

<a id="security"></a>

## Suivre la chaîne de confiance

```mermaid
flowchart TD
  A["Le titulaire vérifie et signe"] --> B["Les validateurs exécutent et certifient"]
  B --> C["Archive publique ou passerelle"]
  C --> D["Le vérificateur contrôle historique et droits"]
  E["Point de contrôle conservé indépendamment"] --> D
```

La passerelle transporte les données. Les validateurs contrôlent signatures, compteurs, échéances, quorum, transitions et conservation monétaire. Le vérificateur confronte la chaîne de preuves signées à un engagement conservé séparément. L’exécution isolée impose ses propres ressources et dépendances. Un historique incomplet ou la perte de quorum peut suspendre le service. Protégez séparément les clés, les interfaces de commande et les points de contrôle. [Menaces](../SECURITY.md) · [Protocole](PROTOCOL.md) · [Garde](SOVEREIGN-CUSTODY.md) · [Exécution](https://github.com/MontrealAI/CRYPTOGENESIS/blob/sovereign-testnet-v0.1.0-rc.4/sovereign_compute/README.md)

<a id="verify"></a>

## Vérifier la publication et ses résultats

Pour un premier contrôle, authentifiez la publication puis lancez `python -m cryptogenesis verify explorer/ledger.jsonl` depuis le code extrait. Cela vérifie structure et signatures. Pour prendre une décision sur le réseau, ajoutez `--expected-chain-id` et `--expected-tip` obtenus par une voie de confiance distincte. Pour un préfixe, fournissez `--checkpoint`. Le producteur d’une archive peut remplacer aussi le point de contrôle joint. Le réviseur doit établir sa provenance indépendante et son actualité.

Pour l’examen complet, rapprochez étiquette, source, manifeste attesté, téléchargements, SBOM et inventaire OCI. Relancez la suite avec les fournisseurs exigés. Reproduisez la conservation monétaire, l’exploitation d’actifs, les transitions et les cas défavorables. Conservez JSON, environnement exact et engagements observés indépendamment. [Flux requis et inventaire](TESTNET-PRERELEASE.md) · [Matrice de reproduction](PUBLIC-TESTNET-MATRIX.md#français) · [Dossier d’audit](SOVEREIGN-EXTERNAL-REVIEW.md)

<a id="troubleshooting"></a>

## En cas de difficulté

| Symptôme | Que faire |
|---|---|
| `doctor` signale une primitive, libsodium ou une version incompatible | Contrôlez `python --version`, `openssl version -a`, les chemins et les fournisseurs chargés. Au besoin, utilisez l’image OCI assortie. |
| Divergence d’empreinte, de signature, de pair TLS ou d’identité de chaîne | Arrêtez avant de signer ou d’extraire. Récupérez séparément fichiers, engagements et certificats fiables. Vérifiez horloge, échéance, réseau et version. |
| Port occupé, pair absent, explorateur immobile | Contrôlez les quatre ports locaux consécutifs et le journal du processus. Choisissez une autre plage libre avant le lancement. Consultez la hauteur sur l’interface active; Pages montre une archive. |
| Synchronisation impossible ou compte inconnu | Vérifiez l’empreinte du profil, la fraîcheur du point attesté, la passerelle et l’inscription du compte. Pour les anciens blocs, choisissez une passerelle d’archive. |
| Délai dépassé, demande expirée, compteur périmé ou paiement incertain | Contrôlez la boîte d’envoi et le reçu certifié. Reprenez la même proposition ou le même certificat en attente. Une demande expirée ou une politique modifiée exige une nouvelle autorisation. |
| Disque presque plein, archive endommagée, votes incompatibles ou restauration manquée | Suspendez les admissions. Préservez le dernier état vérifié et les verrous. Restaurez sur une copie distincte et rejouez jusqu’à la tête de confiance. Conservez les données défaillantes pour le diagnostic. |

<a id="release"></a>

## Notes de version et limites connues

Consultez l’étiquette testée, le journal des changements, les preuves hébergées et la matrice des capacités ensemble. Le validateur Linux cible amd64. Les portefeuilles macOS et Windows sont des paquets d’évaluation contrôlée. Les nouvelles fonctions économiques et d’exécution doivent être inscrites explicitement à la genèse. Chaque ancien historique conserve ses règles. Gardez sauvegardes et engagements et répétez la migration sur une copie avant la mise à niveau. [Changements et décisions](../CHANGELOG.md#français) · [Matrice des capacités](PUBLIC-TESTNET-MATRIX.md#français) · [FRONTIER Ω](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab)
