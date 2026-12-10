# Prepare GENESIS CONTROL Ω on Mac Studio

[English](#english) · [Français](#français)

## English

### 1. Prepare the released software

Open a native Apple Silicon Terminal and install the approved prerequisites if they are missing. [Homebrew installation](https://docs.brew.sh/Installation)

```sh
brew install python@3.13 openssl@3 libsodium gh
```

Download the reviewed helper from the operator handoff. Save it as `prepare-genesis-macos.sh` in Downloads and run it.

```sh
/bin/bash "$HOME/Downloads/prepare-genesis-macos.sh"
```

If the helper requests GitHub authentication, run `gh auth login --hostname github.com --web` in Terminal and sign in on GitHub. The helper authenticates the bootstrap wheel, then uses its exact project verifier to check all sixteen immutable release assets, `SHA256SUMS` and the publisher workflow attestation before preparing the private engine. The released GitHub CLI transport reads metadata with your authenticated session. The helper checks the complete installed engine inventory, both post-quantum signature families, OpenSSL, libsodium and the GENESIS CONTROL entry point. Keep the verified release directory for repeat verification.

Look for **SOFTWARE READY · Local launcher verified**. Retain the receipt at `~/SOVEREIGN-Genesis-v1/software/software-readiness.json`. It records the release, publisher attestation, launcher hash and actual runtime versions. Local case identifiers and signer credentials stay in the protected ceremony.

### 2. Confirm the case before opening the console

The installed launcher is `~/SOVEREIGN-Genesis-v1/bin/sovereign-genesis-control`. Compare its SHA-256 with the independently retained checksum of the reviewed helper before executing it. It repeats the complete retained-release verification and checks the isolated engine tree before opening the console. The enrolled operator supplies the independently authenticated admission policy commitment and confirms the workstation and existing or new ceremony. Use the exact inputs and retained case in the [protected procedure](FOUNDING-QUALIFICATION.md#founder-en). When both readiness indicators are verified, use the established case or select **INITIATE GENESIS ∞** once for the confirmed new case.

An interrupted software download or extraction can be retried with the same command. If the helper detects a changed retained file, keep it for review. The operator can use `--software-root` with a separate private location to prepare fresh software and continue to use the same existing ceremony folder.

## Français

### 1. Préparer le logiciel publié

Ouvrez un terminal natif Apple Silicon. Installez les dépendances approuvées au besoin, puis téléchargez le script de préparation vérifié du dossier opérateur. Enregistrez-le sous `prepare-genesis-macos.sh` dans Téléchargements et utilisez la même commande que ci-dessus. Si le script le demande, authentifiez GitHub CLI depuis le terminal.

Attendez **SOFTWARE READY · Local launcher verified**. Conservez le reçu `~/SOVEREIGN-Genesis-v1/software/software-readiness.json`. Il confirme la vérification des 16 fichiers publiés, de l’attestation de publication et des versions de l’environnement local.

### 2. Confirmer le dossier avant d’ouvrir la console

Le fichier de lancement se trouve dans `~/SOVEREIGN-Genesis-v1/bin/sovereign-genesis-control`. Recoupez son empreinte SHA-256 avec celle du script vérifié avant de l’exécuter. Il vérifie de nouveau toute la publication et les fichiers du moteur isolé. Demandez à l’opérateur habilité de confirmer le poste, le dossier existant ou la nouvelle séance, ainsi que l’empreinte indépendante de la politique d’admission. Utilisez les paramètres confirmés selon la [procédure protégée](FOUNDING-QUALIFICATION.md#founder-fr). Lorsque les deux contrôles sont vérifiés, reprenez la séance existante ou choisissez **INITIER LA GENÈSE ∞** une seule fois pour le nouveau dossier confirmé.

Vous pouvez relancer une préparation logicielle interrompue. Conservez tout fichier modifié pour examen. Une préparation dans un emplacement privé distinct peut ensuite servir à reprendre le dossier déjà autorisé.
