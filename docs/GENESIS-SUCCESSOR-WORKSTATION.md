# SOVEREIGN Ω vΩ.∞ — GENESIS TRANSCENDENCE ∞

[English](#english) · [Français](#français)

## English

### Enrolled operator preparation

Use the exact successor handoff after official publication. The independently retained software pins file contains the schema `sovereign.genesis-workstation-pins.v1` and six fields. These are `release_tag`, the published integer `release_id`, the exact Git `source` and `tree`, `manifest_sha256` and `launcher_sha256`. Authenticate the launcher fingerprint through the operator handoff before executing the downloaded helper. Keep the native admission policy commitment in a separate authenticated file. The local software receipt cannot supply either authorization.

On Mac Studio use native Apple Silicon Terminal and the approved Python 3.12 or later, OpenSSL 3.5 or later, current GitHub CLI and libsodium. The default tool locations are the native Homebrew paths. The Ubuntu fallback uses the same isolated Python invocation and full release verifier. Ubuntu installations with an older system OpenSSL need the separately approved newer executable. Place the corresponding absolute `--openssl`, `--github-cli` and `--libsodium` options before the command when the enrolled runtime uses alternate paths. GitHub CLI can use the enrolled operator's established session. Recovery words and signing credentials belong only on their designated devices.

From the independently authenticated helper and pin file, run `python3 -I -S -B <helper> --pins <software-pins> prepare`. The helper verifies the immutable release and Git tree, the bootstrap wheel against the independently pinned manifest, the complete installed release, the publisher attestation, and the cryptographic self-tests. It creates the launcher and local software receipt under `~/SOVEREIGN-Genesis-Releases/<release-tag>/`. The software paths are separate from any ceremony folder.

Require **SOFTWARE READY · Local launcher verified**. Retain the exact reported launcher hash, release identity, asset count, workstation architecture and provider versions from `software/software-readiness.json`. Compare the installed launcher's SHA-256 to the separately retained value before executing it. The `verify` command reauthenticates the local files and publisher provenance. `check-receipt` is a pin comparison for an archived software receipt.

### Case and Founder handoff

Confirm the physical workstation, the enrolled roles and the existing-case disposition through the protected operator intake. For an existing successor case, the enrolled operator opens the verified launcher in the following form. Replace `--resume-case` with `--new-case` only when the authorized review confirms the unused destination and clears the disposition of any earlier case. A new workspace has no founding effect until the protected ceremony actions occur.

```sh
python3 -I -S -B "$verified_successor_launcher" --pins "$successor_software_pins" open \
  --publication-pin-file "$independent_native_policy" \
  --resume-case "$enrolled_successor_case"
```

Use the authenticated values assigned by the enrolled operator for these paths. The launcher verifies the complete retained distribution and engine again on open. A resumed case binds the same release, tree, source, manifest and independent native policy. If the terminal closes before initiation, retry the same uninitiated workspace with the same pins. A legacy ceremony remains under its original release and custody. Provide the Founder with the enrolled machine and the verified local console for the protected decisions. Hosted Apple Silicon or a Linux trial supplies evidence for its own environment. The physical Mac Studio or designated fallback needs its own operator confirmation and local receipt.

## Français

### Préparation par l’opérateur habilité

Utilisez le dossier de la version successeure exacte après sa publication officielle. Le fichier d’empreintes logicielles conservé indépendamment porte le schéma `sovereign.genesis-workstation-pins.v1`. Il contient `release_tag`, `release_id` (l’identifiant de publication entier), `source` et `tree` (les références Git exactes), `manifest_sha256` et `launcher_sha256`. Authentifiez l’empreinte du lanceur auprès du dossier opérateur avant d’exécuter le script téléchargé. Conservez l’engagement de la politique d’admission native dans un fichier distinct et authentifié. Le reçu logiciel local sert à constater la préparation.

Sur le Mac Studio, utilisez un terminal Apple Silicon natif et les versions approuvées de Python (3.12 ou ultérieure), d’OpenSSL (3.5 ou ultérieure), de GitHub CLI et de libsodium. Le poste Ubuntu de relève utilise la même commande Python isolée et le même vérificateur intégral. Si les dépendances approuvées se trouvent ailleurs, fournissez leur chemin absolu avec `--openssl`, `--github-cli` et `--libsodium` avant la sous-commande. Gardez les mots de récupération et les identifiants de signature sur les dispositifs désignés.

Depuis le script authentifié et le fichier d’empreintes indépendantes, exécutez `python3 -I -S -B <script> --pins <empreintes-logicielles> prepare`. Le script vérifie la distribution immuable, l’arbre Git, le paquet initial, l’attestation et les essais cryptographiques. Le reçu `software/software-readiness.json` et le lanceur se trouvent dans `~/SOVEREIGN-Genesis-Releases/<étiquette>/`. Exigez **SOFTWARE READY · Local launcher verified**. Après contrôle de l’empreinte du lanceur installé, utilisez `verify` pour revérifier les fichiers et l’attestation. La commande `check-receipt` compare un reçu conservé aux empreintes.

### Séance et remise au Fondateur

Confirmez le poste physique, les rôles habilités et le dossier à reprendre dans le processus protégé. Utilisez la commande d’ouverture ci-dessus avec le lanceur installé et l’engagement de politique native conservé séparément. Utilisez `--resume-case` pour le dossier successeur existant. Utilisez `--new-case` uniquement après confirmation de la destination libre et du traitement de toute séance antérieure. La reprise vérifie l’identité de la distribution et l’autorisation liée au dossier. Remettez au Fondateur le poste désigné et la console locale vérifiée. Le Mac Studio ou le poste Ubuntu de relève désigné doit produire son propre reçu local sous la responsabilité de son opérateur.
