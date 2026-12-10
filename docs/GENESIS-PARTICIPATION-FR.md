# SOVEREIGN Ω v1.0.0 — GENESIS ∞

[English](GENESIS-PARTICIPATION-EN.md) · [Version officielle](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-v1.0.0) · [Téléchargements, inventaire et reçus par plateforme](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/telechargements.html#stable-release)

Commencez avec le [portefeuille pour navigateur](#browser) ou choisissez une [application de bureau](#native). [Vérifiez chaque fichier](#verify) avant de l’ouvrir. Pour vous exercer avec deux comptes temporaires sous Linux, suivez [l’exercice TEST local](#first-test).

<a id="sov"></a>

## Comprendre le SOV

**Le SOV est la cryptomonnaie native conçue pour les transferts, les frais de réseau et le règlement sur SOVEREIGN Ω.** Les [règles monétaires de la version 1.0.0](https://github.com/MontrealAI/CRYPTOGENESIS/blob/9ace5995a423c160bb2f865d4da60416dd1628dc/cryptogenesis/sov_constitution.py#L9-L37) prévoient une offre initiale fixe de 1 000 000 000 SOV, avec neuf décimales et [sans émission après la Genèse](https://github.com/MontrealAI/CRYPTOGENESIS/blob/9ace5995a423c160bb2f865d4da60416dd1628dc/cryptogenesis/ledger.py#L1537-L1544). Ces règles n’établissent ni les soldes en circulation ni une valeur de marché.

La seule détention de SOV n’est pas conçue pour conférer une participation au capital, une créance, des dividendes, une part des bénéfices ni des droits sur les actifs ou les réserves d’une organisation. Aucune valeur, liquidité, rentabilité ni possibilité de rachat n’est promise. Le traitement juridique dépend de l’activité et du droit applicable. Consultez le [périmètre de lancement et les vérifications](SOVEREIGN-LAUNCH-SCOPE-REVIEW.md#français).

**Puis-je envoyer des SOV aujourd’hui ?** Selon le [registre public du réseau](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/etat.html#genesis), l’adoption de la Constitution, la mise en service du réseau de production et la Genèse financière sont encore en attente. Attendez l’ouverture officielle du réseau avant d’envoyer ou d’accepter des SOV.

À l’ouverture du réseau, vérifiez le [profil réseau autorisé](WALLET-BROWSER.md#sov-profile) à l’aide de l’empreinte obtenue par une voie indépendante. Signez le paiement sur votre appareil. Une fois le paiement certifié par les validateurs, le destinataire peut en vérifier le règlement dans son portefeuille.

Vous pouvez dès maintenant [faire un essai local](#first-test). Les unités TEST sont sans valeur financière. Ces exercices ne créditent aucun SOV sur votre compte.

<a id="verify"></a>

## Authentifier votre téléchargement

Utilisez la version officielle et conservez les noms de fichiers d’origine. Le [registre public des versions](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/public-state.json) répertorie les fichiers, leur taille et leur empreinte SHA-256. Vérifiez un fichier dans le navigateur ou utilisez GitHub CLI pour vérifier la version immuable. **En cas d’échec, arrêtez-vous avant d’ouvrir, d’extraire ou d’installer le fichier.**

### Vérifier un fichier dans le navigateur

1. Téléchargez [`SHA256SUMS`](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/telechargements.html#verification) et [les fichiers du portefeuille](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/telechargements.html#wallets) depuis la version officielle. Pour le navigateur, prenez les deux fichiers, le portefeuille et le relais.
2. Confirmez l’empreinte SHA-256 de `SHA256SUMS` par une voie de confiance indépendante. La valeur publiée est `a851a67ab510f706c60d6feaecedd69a5238169cebe4c0aaa1c8392a833f94ab`.
3. Ouvrez le [vérificateur de fichiers](https://montrealai.github.io/CRYPTOGENESIS/verify-release.html#fr). Collez l’empreinte confirmée, choisissez `SHA256SUMS`, puis un fichier téléchargé sans l’ouvrir. Vérifiez chaque fichier séparément, y compris le relais. En cas d’échec, arrêtez-vous.

Cette vérification compare le fichier sur votre appareil à la liste des empreintes. Elle ne suffit pas à authentifier l’éditeur. Ne saisissez jamais vos mots de récupération dans le vérificateur ni dans le relais.

### Vérifier la version immuable avec GitHub CLI

Ouvrez un terminal dans le dossier des téléchargements. Vérifiez que votre version de confiance de GitHub CLI reconnaît `gh release verify --help` et `gh release verify-asset --help`. Si une commande manque, mettez GitHub CLI à jour. Cet exemple vérifie la version et les deux fichiers du navigateur. Pour une application de bureau, utilisez le nom exact du fichier avec `gh release verify-asset`.

```sh
gh release verify sovereign-v1.0.0 --repo MontrealAI/CRYPTOGENESIS
gh release verify-asset sovereign-v1.0.0 ./SOVEREIGN-WALLET-9ace5995a423-browser.html --repo MontrealAI/CRYPTOGENESIS
gh release verify-asset sovereign-v1.0.0 ./SOVEREIGN-WALLET-9ace5995a423-browser-relay.html --repo MontrealAI/CRYPTOGENESIS
```

<a id="inventory"></a>

### Vérifier les 16 fichiers

Cette vérification facultative télécharge la version complète. Pour essayer un paiement, vous pouvez [passer à l’exercice local](#first-test). Pour vérifier toute la version, confirmez les renseignements suivants par une voie indépendante.

- Étiquette `sovereign-v1.0.0`, identifiant de version `476059085`.
- Révision `9ace5995a423c160bb2f865d4da60416dd1628dc`.
- Arbre Git `547200bd59a9a94bc8dc9c20e7cccfc497dce5ce`.
- `repository-software-manifest.json` (`--manifest-sha256`) · `86bfe76d71b0ac5cbede1b738de5f16015a8ab2d8e35203192923ef41fba1e51`.

Téléchargez la [trousse ZIP du vérificateur](https://github.com/MontrealAI/CRYPTOGENESIS/releases/download/sovereign-v1.0.0/SOVEREIGN-GENESIS-VERIFIER-9ace5995a423.zip) et le [paquet Python](https://github.com/MontrealAI/CRYPTOGENESIS/releases/download/sovereign-v1.0.0/cryptogenesis_omega-0.1.0-py3-none-any.whl) dans le même dossier. Ouvrez-y un terminal. Il vous faut un accès Internet et une version de GitHub CLI capable de vérifier les versions et les attestations. Vérifiez que `gh attestation verify --help` mentionne `--deny-self-hosted-runners`. Les trois vérifications suivantes doivent réussir avant de poursuivre.

```sh
gh release verify sovereign-v1.0.0 --repo MontrealAI/CRYPTOGENESIS
gh release verify-asset sovereign-v1.0.0 ./SOVEREIGN-GENESIS-VERIFIER-9ace5995a423.zip --repo MontrealAI/CRYPTOGENESIS
gh release verify-asset sovereign-v1.0.0 ./cryptogenesis_omega-0.1.0-py3-none-any.whl --repo MontrealAI/CRYPTOGENESIS
```

Lisez `README.fr.txt` dans la trousse ZIP authentifiée. Cet exemple utilise le paquet Python vérifié séparément. Dans le même dossier, utilisez un terminal Linux avec Python 3.12 ou ultérieur, `venv` et pip. Le bloc s’arrête en cas d’erreur et crée un dossier `genesis-audit`. Si ce nom existe déjà, recommencez dans un nouveau dossier de travail.

```sh
(
set -eu
umask 077
wheel="$PWD/cryptogenesis_omega-0.1.0-py3-none-any.whl"
mkdir ./genesis-audit
cd ./genesis-audit
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --no-index --no-deps "$wheel"
python -m qualification.repository_distribution fetch ./verified-software \
  --source 9ace5995a423c160bb2f865d4da60416dd1628dc \
  --tree 547200bd59a9a94bc8dc9c20e7cccfc497dce5ce \
  --manifest-sha256 86bfe76d71b0ac5cbede1b738de5f16015a8ab2d8e35203192923ef41fba1e51 \
  --release-id 476059085
)
```

Le vérificateur contrôle la signature de l’éditeur sur `SHA256SUMS` à l’aide de `SHA256SUMS.sigstore.json`. Cherchez `"asset_count": 16`, `"attestation_verified": true` et `"immutable_release_verified": true`. Le résultat attendu `"financial_activation": false` confirme la portée de cette vérification logicielle. Les fichiers vérifiés se trouvent dans `genesis-audit/verified-software`.

Si l’authentification échoue, arrêtez-vous avant d’ouvrir le fichier. Conservez le vérificateur, la liste des empreintes, l’attestation et les engagements obtenus indépendamment avec votre copie hors ligne. Le [dossier des opérations de publication](SOVEREIGN-PRODUCTION-PUBLICATION.md#diffusion-avec-attestation-du-dépôt) décrit séparément la publication et l’admission native.

<a id="browser"></a>

## Ouvrir le portefeuille navigateur

Choisissez le fichier `-browser.html` pour la signature locale et `-browser-relay.html` pour les requêtes publiques au réseau. Authentifiez les deux fichiers. Ouvrez le signataire depuis le fichier téléchargé sur votre appareil. Pour vous exercer, créez des mots de récupération jetables et gardez-les sur votre appareil. Utilisez un profil TEST authentifié par un canal indépendant et son empreinte avant l’inscription ou un paiement. Les fichiers portables sont distribués sans profil de réseau intégré. Le site public et le relais traitent des données publiques. Gardez les mots de récupération, le secret facultatif et les clés privées dans le signataire local vérifié.

Suivez le [guide du portefeuille navigateur](WALLET-BROWSER.md#français) pour l’inscription, la signature et les preuves de règlement. Un exploitant TEST autorisé peut vous remettre un profil TEST et les modalités d’inscription. Le [paiement sur le réseau TEST local](#first-test) fonctionne sans passerelle publique ni parrain.

<a id="native"></a>

## Choisir un paquet natif

| Paquet | Installation et utilisation |
| --- | --- |
| Portefeuille Linux x86-64, `.tar.gz` | Prévoyez Python 3.12 ou ultérieur avec pip, OpenSSL 3.5 ou ultérieur avec les fournisseurs cryptographiques requis, et libsodium. Extrayez l’archive, exécutez `./install-wallet` dans `SOVEREIGN-WALLET` et ouvrez le portefeuille depuis le menu des applications. Le script utilise son paquet Python intégré et installe le portefeuille pour l’utilisateur courant. |
| Portefeuille macOS, `-macos.zip` | Le même ZIP contient le lanceur pour Apple Silicon et Intel et déclare macOS 14 comme version minimale. Prévoyez OpenSSL 3 et libsodium de Homebrew, ainsi que Python 3.12 ou ultérieur. `brew install python@3.13 openssl@3 libsodium` prépare un poste Homebrew courant. Ouvrez l’application extraite depuis Applications si la politique de l’appareil le permet. Cette archive ne porte ni signature Apple Developer ID ni notarisation. |
| Portefeuille Windows x64, `-windows-x64.zip` | Extrayez l’archive, exécutez `Install-Wallet.cmd` dans le dossier extrait et ouvrez **SOVEREIGN Wallet** depuis le menu Démarrer. L’installation se fait par utilisateur et inclut Python, OpenSSL et libsodium. |
| Paquet Python, `.whl` | Installez le paquet authentifié dans un environnement virtuel neuf avec `python -m pip install --no-index --no-deps ./cryptogenesis_omega-0.1.0-py3-none-any.whl`. Exécutez `python -m cryptogenesis doctor` avant un essai natif. |
| Validateur Linux x86-64 | Le binaire ELF requiert la bibliothèque partagée et la bibliothèque standard correspondant à CPython 3.14, des bibliothèques système compatibles, OpenSSL 3.5 ou ultérieur et libsodium. Utilisez le registre des dépendances de cette version. Exécutez `./sovereign-validator-linux-amd64 doctor` après avoir authentifié le fichier et fourni l’environnement requis. L’exploitation persistante exige une inscription autorisée. |
| Archive source et fichiers de référence | L’archive source `.tar.gz` authentifiée, le registre des dépendances et la nomenclature logicielle permettent d’examiner et de développer la révision exacte. Le [guide des applications et des agents](BUILD-AND-AGENTS-FR.md#developers) précise les prérequis des interfaces et des exemples. |

Conservez les réglages de sécurité du système. Si Gatekeeper, SmartScreen ou une politique administrative bloque la première ouverture, suivez les règles de votre environnement ou utilisez le portefeuille navigateur portable vérifié. Le lancement en environnement hébergé n’établit pas l’acceptation de la première ouverture interactive sur un appareil particulier. Les [reçus d’installation et d’opération TEST sans valeur financière](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/telechargements.html#platform-results) couvrent Linux x86-64, macOS Apple Silicon, macOS Intel et Windows x64. La tâche Linux a aussi exercé le validateur et les deux fichiers navigateur publiés.

<a id="first-test"></a>

## Effectuer et vérifier un paiement TEST local

Sous Linux, cet exercice lance quatre validateurs sur votre ordinateur. Vous envoyez 1 TEST d’Alice à Bob, puis vérifiez le résultat sur place. Les deux comptes sont temporaires. Aucune passerelle publique, aucun dépôt ni aucun parrain ne sont nécessaires. Gardez cet exercice séparé de votre portefeuille personnel.

**Avant de commencer** · Prévoyez Python 3.12 ou ultérieur avec `venv` et pip, OpenSSL 3.5 ou ultérieur avec les fournisseurs cryptographiques requis, libsodium et quatre ports locaux libres, de 8761 à 8764. Ouvrez deux terminaux sur le même ordinateur. Exécutez chaque bloc une seule fois et arrêtez-vous en cas d’erreur.

<a id="first-test-commands"></a>

### 1. Terminal A · Préparer l’exercice

Téléchargez le [paquet Python](https://github.com/MontrealAI/CRYPTOGENESIS/releases/download/sovereign-v1.0.0/cryptogenesis_omega-0.1.0-py3-none-any.whl) et ouvrez le terminal A dans son dossier. Vérifiez la version et le paquet avec ces deux commandes ou utilisez la [vérification dans le navigateur](#verify) pour le paquet. Poursuivez uniquement si la vérification réussit.

```sh
gh release verify sovereign-v1.0.0 --repo MontrealAI/CRYPTOGENESIS
gh release verify-asset sovereign-v1.0.0 ./cryptogenesis_omega-0.1.0-py3-none-any.whl --repo MontrealAI/CRYPTOGENESIS
```

Dans le même terminal, créez un dossier privé et installez le paquet vérifié hors ligne. Si `~/sovereign-test-v1` existe déjà, conservez-le et choisissez un nouveau nom dans les trois blocs ci-dessous.

```sh
(
set -eu
umask 077
wheel="$PWD/cryptogenesis_omega-0.1.0-py3-none-any.whl"
mkdir "$HOME/sovereign-test-v1"
cd "$HOME/sovereign-test-v1"
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --no-index --no-deps "$wheel"
python -m cryptogenesis doctor
)
```

### 2. Terminal A · Démarrer les validateurs

Vérifiez que le résultat global de `python -m cryptogenesis doctor` indique `"ok": true`. En cas d’échec, vérifiez les versions de Python et d’OpenSSL et les bibliothèques installées avant de poursuivre.

```sh
(
set -eu
umask 077
cd "$HOME/sovereign-test-v1"
. .venv/bin/activate
python -m cryptogenesis init --pq-only --directory localnet
python -m cryptogenesis network --directory localnet --base-port 8761
)
```

Attendez le message `"status": "running"` et gardez le terminal A ouvert. Si un port est occupé, choisissez un autre groupe de quatre ports consécutifs. Relancez seulement la commande `network` depuis le dossier de l’exercice, avec le même environnement virtuel actif.

### 3. Terminal B · Payer Bob et vérifier le certificat

Ce bloc ouvre le même environnement, vérifie que le registre est neuf, envoie 1 TEST et contrôle les soldes, la chaîne et le dernier bloc.

```sh
(
set -eu
umask 077
cd "$HOME/sovereign-test-v1"
. .venv/bin/activate
python -m cryptogenesis status --directory localnet > before.json
python - <<'PY'
import json
from pathlib import Path
before = json.loads(Path("before.json").read_text())
if before["height"] != 0:
    raise SystemExit("Expected height 0 / Hauteur 0 attendue")
PY
python -m cryptogenesis transfer --directory localnet --sender alice --recipient bob --amount 1 > transfer.json
python -m cryptogenesis status --directory localnet > after.json
python - <<'PY'
import json
from pathlib import Path
from cryptogenesis.archive import write_archive
from cryptogenesis.network import Coordinator

head, blocks = Coordinator(Path("localnet")).snapshot()
before, receipt, after = (json.loads(Path(name).read_text())
                          for name in ("before.json", "transfer.json", "after.json"))
if not (before["chain_id"] == head.chain_id == after["chain_id"]
        and head.height == after["height"] == 1
        and head.tip == after["tip"] == receipt["block_id"]
        and after["accounts"]["alice"]["balance"] == before["accounts"]["alice"]["balance"] - 1
        and after["accounts"]["bob"]["balance"] == before["accounts"]["bob"]["balance"] + 1):
    raise SystemExit("Unexpected result / Résultat inattendu")
write_archive(Path("certified.jsonl"), head.genesis, blocks)
print("Alice", after["accounts"]["alice"]["balance"], "Bob", after["accounts"]["bob"]["balance"])
PY
chain=$(python -c 'import json; print(json.load(open("before.json"))["chain_id"])')
tip=$(python -c 'import json; print(json.load(open("transfer.json"))["block_id"])')
python -m cryptogenesis verify certified.jsonl --expected-chain-id "$chain" --expected-tip "$tip"
)
```

**Résultat attendu** · Alice détient 999 TEST et Bob, 1 TEST. Cherchez `"verified": true`, `"terminal_tip_checked": true` et `"height": 1`. La vérification utilise l’identifiant et le dernier bloc de votre chaîne locale. La valeur `"anchor_freshness_verified": false` est attendue, car cet exercice ne fournit aucun point de contrôle récent provenant d’une source indépendante.

Arrêtez le service avec **Ctrl+C** dans le terminal A. Un validateur peut afficher `KeyboardInterrupt` à l’arrêt. Attendez le message `Stopped.` et le retour de l’invite de commande. Gardez les portefeuilles de l’exercice privés. Pour vérifier une archive reçue, obtenez l’identifiant de la chaîne et du dernier bloc par une voie indépendante et authentifiée. Le [guide d’exploitation historique](START-HERE-FR.md#quick-start) conserve la reproduction RC.4 et sa procédure de redémarrage. [Commandes en anglais](GENESIS-PARTICIPATION-EN.md#first-test-commands)
