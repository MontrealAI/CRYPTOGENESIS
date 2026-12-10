# SOVEREIGN Ω v1.0.0 — GENESIS ∞

[English](GENESIS-PARTICIPATION-EN.md) · [Version officielle](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-v1.0.0) · [Téléchargements, inventaire et reçus par plateforme](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/telechargements.html#stable-release)

Choisissez le portefeuille pour navigateur ou une application de bureau. [Authentifiez le fichier](#verify) avant de l’ouvrir.

<a id="sov"></a>

## Comprendre le SOV

**Le SOV est la monnaie native de SOVEREIGN Ω.** La chaîne de blocs tient les soldes et règle les paiements directement en SOV. Les [règles monétaires de la version 1.0.0](https://github.com/MontrealAI/CRYPTOGENESIS/blob/9ace5995a423c160bb2f865d4da60416dd1628dc/cryptogenesis/sov_constitution.py#L9-L37) prévoient une émission initiale de 1 000 000 000 SOV, avec neuf décimales. Seul le registre du réseau permet de vérifier les soldes réels.

**Puis-je envoyer des SOV aujourd’hui ?** Selon le [registre public du réseau](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/etat.html#genesis), l’adoption de la Constitution, la mise en service du réseau de production et la Genèse financière sont encore en attente. Attendez l’ouverture officielle du réseau avant d’envoyer ou d’accepter des SOV.

À l’ouverture du réseau, vérifiez le [profil réseau autorisé](WALLET-BROWSER.md#sov-profile) à l’aide de l’empreinte obtenue par une voie indépendante. Signez le paiement sur votre appareil. Une fois le paiement certifié par les validateurs, le destinataire peut en vérifier le règlement dans son portefeuille.

Vous pouvez dès maintenant [faire un essai local](#first-test). Les unités TEST sont sans valeur financière. Ces exercices ne créditent aucun SOV sur votre compte.

<a id="verify"></a>

## Authentifier votre téléchargement

Téléchargez depuis la version officielle et authentifiez chaque fichier sélectionné avant de l’ouvrir, de l’extraire ou de l’installer. Confirmez la révision et l’empreinte du manifeste par un canal indépendant. Le [registre public des versions](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/public-state.json) consigne l’inventaire exact, les tailles en octets, les empreintes et les preuves.

### Vérifier un fichier dans le navigateur

1. Téléchargez [`SHA256SUMS`](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/telechargements.html#verification) et [les fichiers du portefeuille](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/telechargements.html#wallets) depuis la version officielle. Pour le navigateur, prenez les deux fichiers, le portefeuille et le relais.
2. Confirmez l’empreinte SHA-256 de `SHA256SUMS` par une voie de confiance indépendante. La valeur publiée est `a851a67ab510f706c60d6feaecedd69a5238169cebe4c0aaa1c8392a833f94ab`.
3. Ouvrez le [vérificateur de fichiers](https://montrealai.github.io/CRYPTOGENESIS/verify-release.html#fr). Collez l’empreinte confirmée, choisissez `SHA256SUMS`, puis un fichier téléchargé sans l’ouvrir. Vérifiez chaque fichier séparément, y compris le relais. En cas d’échec, arrêtez-vous.

Cette vérification compare le fichier sur votre appareil à la liste des empreintes. Elle ne suffit pas à authentifier l’éditeur. Ne saisissez jamais vos mots de récupération dans le vérificateur ni dans le relais.

### Vérifier la version immuable avec GitHub CLI

Dans le dossier des téléchargements, exécutez ces commandes avec une version de confiance de GitHub CLI qui prend en charge la vérification des versions. Cet exemple vérifie les deux fichiers du navigateur. Pour un paquet de bureau, utilisez son nom exact avec `gh release verify-asset`.

```sh
gh release verify sovereign-v1.0.0 --repo MontrealAI/CRYPTOGENESIS
gh release verify-asset sovereign-v1.0.0 ./SOVEREIGN-WALLET-9ace5995a423-browser.html --repo MontrealAI/CRYPTOGENESIS
gh release verify-asset sovereign-v1.0.0 ./SOVEREIGN-WALLET-9ace5995a423-browser-relay.html --repo MontrealAI/CRYPTOGENESIS
```

### Vérifier les 16 fichiers

- Étiquette `sovereign-v1.0.0`, identifiant de version `476059085`.
- Révision `9ace5995a423c160bb2f865d4da60416dd1628dc`.
- Arbre Git `547200bd59a9a94bc8dc9c20e7cccfc497dce5ce`.
- `repository-software-manifest.json` (`--manifest-sha256`) · `86bfe76d71b0ac5cbede1b738de5f16015a8ab2d8e35203192923ef41fba1e51`.

La version fournit aussi la liste `SHA256SUMS` signée par l’éditeur, son attestation `SHA256SUMS.sigstore.json` et le manifeste `repository-software-manifest.json`. Pour vérifier les 16 fichiers, authentifiez la trousse ZIP du vérificateur avec la commande précédente, puis lisez ses instructions. Installez le paquet Python authentifié dans un environnement neuf sous Python 3.12 ou ultérieur.

```sh
python -m qualification.repository_distribution fetch ./logiciel-verifie \
  --source 9ace5995a423c160bb2f865d4da60416dd1628dc \
  --tree 547200bd59a9a94bc8dc9c20e7cccfc497dce5ce \
  --manifest-sha256 86bfe76d71b0ac5cbede1b738de5f16015a8ab2d8e35203192923ef41fba1e51 \
  --release-id 476059085
```

Choisissez un répertoire de destination neuf. Si l’authentification échoue, arrêtez-vous avant d’ouvrir le fichier. Conservez le vérificateur, la liste des empreintes, l’attestation et les engagements obtenus indépendamment avec votre copie hors ligne. Le [dossier des opérations de publication](SOVEREIGN-PRODUCTION-PUBLICATION.md#diffusion-avec-attestation-du-dépôt) décrit séparément la publication et l’admission native.

<a id="browser"></a>

## Ouvrir le portefeuille navigateur

Choisissez le fichier `-browser.html` pour la signature locale et `-browser-relay.html` pour les requêtes publiques au réseau. Authentifiez les deux fichiers. Ouvrez le signataire depuis le fichier téléchargé sur votre appareil. Pour vous exercer, créez des mots de récupération jetables et gardez-les sur votre appareil. Utilisez un profil TEST authentifié par un canal indépendant et son empreinte avant l’inscription ou un paiement. Les fichiers portables sont distribués sans profil de réseau intégré. Le site public et le relais traitent des données publiques. Gardez les mots de récupération, le secret facultatif et les clés privées dans le signataire local vérifié.

Suivez le [guide du portefeuille navigateur](WALLET-BROWSER.md#français) pour l’inscription, la signature et les preuves de règlement. Un exploitant TEST autorisé peut vous remettre un profil TEST et les modalités d’inscription. Le [paiement sur le réseau TEST local](#first-test) fonctionne sans passerelle publique ni parrain.

<a id="native"></a>

## Choisir un paquet natif

| Paquet | Installation et utilisation |
| --- | --- |
| Portefeuille Linux x86-64, `.tar.gz` | Prévoyez Python 3.12 ou ultérieur avec pip, OpenSSL 3.5 ou ultérieur avec les fournisseurs cryptographiques requis, et libsodium. Extrayez l’archive, exécutez `./install-wallet` dans `SOVEREIGN-WALLET` et ouvrez le portefeuille depuis le menu des applications. Le script utilise son paquet Python intégré et installe le portefeuille pour l’utilisateur courant. |
| Portefeuille macOS, `-macos.zip` | Le même ZIP contient le lanceur pour Apple Silicon et Intel et déclare macOS 14 comme version minimale. Prévoyez OpenSSL 3 et libsodium de Homebrew, ainsi que la version de Python prise en charge. `brew install python@3.13 openssl@3 libsodium` prépare un poste Homebrew courant. Ouvrez l’application extraite depuis Applications si la politique de l’appareil le permet. Cette archive ne porte ni signature Apple Developer ID ni notarisation. |
| Portefeuille Windows x64, `-windows-x64.zip` | Extrayez l’archive, exécutez `Install-Wallet.cmd` dans le dossier extrait et ouvrez **SOVEREIGN Wallet** depuis le menu Démarrer. L’installation se fait par utilisateur et inclut Python, OpenSSL et libsodium. |
| Paquet Python, `.whl` | Installez le paquet authentifié dans un environnement virtuel neuf avec `python -m pip install --no-index --no-deps ./cryptogenesis_omega-0.1.0-py3-none-any.whl`. Il se nomme `cryptogenesis_omega-0.1.0-py3-none-any.whl` dans cette version. Exécutez `python -m cryptogenesis doctor` avant un essai natif. |
| Validateur Linux x86-64 | Le binaire ELF requiert la bibliothèque partagée et la bibliothèque standard correspondant à CPython 3.14, des bibliothèques système compatibles, OpenSSL 3.5 ou ultérieur et libsodium. Utilisez le registre des dépendances de cette version. Exécutez `./sovereign-validator-linux-amd64 doctor` après avoir authentifié le fichier et fourni l’environnement requis. L’exploitation persistante exige une inscription autorisée. |
| Archive source et fichiers de référence | L’archive source `.tar.gz` authentifiée, le registre des dépendances et la nomenclature logicielle permettent d’examiner et de développer la révision exacte. Le [guide des applications et des agents](BUILD-AND-AGENTS-FR.md#developers) précise les prérequis des interfaces et des exemples. |

Conservez les réglages de sécurité du système. Si Gatekeeper, SmartScreen ou une politique administrative bloque la première ouverture, suivez les règles de votre environnement ou utilisez le portefeuille navigateur portable vérifié. Le lancement en environnement hébergé n’établit pas l’acceptation de la première ouverture interactive sur un appareil particulier. Les [reçus d’installation et d’opération TEST sans valeur financière](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/telechargements.html#platform-results) couvrent Linux x86-64, macOS Apple Silicon, macOS Intel et Windows x64. La tâche Linux a aussi exercé le validateur et les deux fichiers navigateur publiés.

<a id="first-test"></a>

## Effectuer et vérifier un paiement TEST local

Utilisez un poste Linux et installez le paquet v1.0.0 authentifié dans un environnement virtuel neuf. Les portefeuilles pour ordinateur et navigateur utilisent leurs propres profils de réseau authentifiés. L’exercice en ligne de commande crée Alice et Bob avec des clés jetables et des soldes sur un registre local à quatre processus. Choisissez un nouveau répertoire privé et ouvrez deux terminaux. Aucun achat, dépôt, robinet public ni passerelle externe n’est nécessaire.

1. Dans le terminal A, activez l’environnement et vérifiez que `python -m cryptogenesis doctor` indique `"ok": true`. Exécutez le premier bloc des [commandes de l’exercice](GENESIS-PARTICIPATION-EN.md#first-test-commands) depuis le répertoire privé. Laissez le service fonctionner.
2. Dans le terminal B, activez le même environnement et ouvrez le même répertoire. Exécutez le second bloc. Il enregistre l’état de départ, transfère une unité TEST locale à Bob et rejoue indépendamment le certificat à partir de la chaîne et du sommet obtenus par votre exercice.
3. Confirmez `"verified": true`, `"terminal_tip_checked": true` et la hauteur 1. Arrêtez le service avec **Ctrl+C** dans le terminal A. Gardez les portefeuilles de l’exercice privés.

Pour vérifier une archive reçue, obtenez la chaîne et le sommet par un canal authentifié indépendant. Le [guide d’exploitation historique](START-HERE-FR.md#quick-start) conserve la reproduction RC.4 et sa procédure de redémarrage.
