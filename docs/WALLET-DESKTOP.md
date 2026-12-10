# SOVEREIGN KEY Ω — Desktop Wallet

[English](#english) · [Français](#français)

## English

Install the current [GENESIS ∞ v1.0.0 desktop wallet](GENESIS-PARTICIPATION-EN.md#native). It opens an authenticated local session in your default browser. Use the [portable browser wallet](GENESIS-PARTICIPATION-EN.md#browser) if you prefer to avoid a native installation.

The immutable release has a Linux `.tar.gz`, one macOS ZIP for Apple Silicon and Intel, and a Windows x64 ZIP with a bundled runtime. The Linux and macOS packages need a compatible local runtime. Follow the [v1.0.0 platform instructions](GENESIS-PARTICIPATION-EN.md#native) and keep your device’s security policy in place. The signed installer formats below belong to the separate desktop release channel.

### Formats for the separately authorized desktop channel

| Platform | Open the wallet |
| --- | --- |
| macOS 14 or later | Open the signed and notarized DMG. Drag **SOVEREIGN Wallet** into **Applications**, then open it from Applications. Choose the Apple Silicon or Intel download that matches your Mac. |
| Windows x64 | Open the signed installer. Choose English or French and select **Install**. Open **SOVEREIGN Wallet** from Start. |
| Ubuntu 24.04 Desktop, x86-64 | Open the authenticated Debian package in your graphical software installer. Open **SOVEREIGN Wallet** from the applications menu. |

The app opens the wallet in your default browser through an authenticated local session. Its packaged Python, OpenSSL and libsodium provide the wallet runtime. Keep your normal system security settings.

For an independently verified ZIP from this channel, use the approved package for your device and follow its first-launch instructions. Hosted automated launch and interactive Gatekeeper acceptance have separate evidence. [Apple’s first-launch guidance](https://support.apple.com/en-ca/102445)

### Verify the first installer

For the official GENESIS ∞ ZIP and TAR packages, use the [immutable release and publisher attestation procedure](GENESIS-PARTICIPATION-EN.md#verify). For a separately authorized desktop-channel installer, obtain the release policy and its trusted commitment independently of the download source. Download the installer and its signed platform approval from any authorized copy. From a verifier you already trust, check the package before opening it.

```sh
sovereign-wallet-update --policy release-policy.json --policy-pin "$POLICY_PIN" \
  --approval "$APPROVAL" --package "$INSTALLER" --platform "$PLATFORM"
```

Select `macos-arm64`, `macos-x64`, `windows-x64` or `linux-amd64`. The command works offline and prints the verified source, release sequence, platform and SHA-256. Use the corresponding native installation steps after verification. A portable browser verifier is also available for checking file bytes against an independently authenticated checksum manifest. [Browser checksum verifier](https://montrealai.github.io/CRYPTOGENESIS/verify-release.html)

1. Choose **Create wallet**, enter a name and a passphrase of at least 16 characters, then select **Create wallet**. Keep a copy of the encrypted backup if you will need to move this vault to another device.
2. To restore that vault, choose **Recover wallet**, select the encrypted backup and enter its passphrase. An existing RC.13 encrypted vault backup uses the same format.
3. For an on-chain account, connect to an authenticated TEST network in **Network**. An existing account can sponsor new account registration. The wallet shows certified balances and history after verification.
4. Use **Wallet updates** in **Network** to check for a release authorized by the installed release quorum. The wallet checks the selected platform, approval, expiry, sequence and downloaded bytes before opening the installer. Your operating system handles the installation.

If the default release source is unavailable, choose **Use a release mirror** and enter the HTTPS directory of an independent mirror. Review the source and release shown before opening the installer. Both transports use the release policy already authenticated by your installed wallet and the same locally retained update floor.

**Scope.** The separate desktop release channel and TEST recovery procedures have their own qualification. Recovery from 24 words follows the separately qualified TEST procedure. The vault recovery above uses an encrypted backup. [Historical wallet recovery scope](WALLET-KEY-RC13.md)

## Français

Installez le [portefeuille pour ordinateur GENESIS ∞ v1.0.0](GENESIS-PARTICIPATION-FR.md#native). Il ouvre une session locale authentifiée dans votre navigateur par défaut. Le [portefeuille navigateur portable](GENESIS-PARTICIPATION-FR.md#browser) permet de participer sans installation native.

La version immuable fournit une archive `.tar.gz` pour Linux, un ZIP macOS pour Apple Silicon et Intel, ainsi qu’un ZIP Windows x64 avec son environnement d’exécution. Les paquets Linux et macOS requièrent un environnement local compatible. Suivez les [instructions de GENESIS ∞](GENESIS-PARTICIPATION-FR.md#native) et conservez la politique de sécurité de l’appareil. Les formats d’installation signés ci-dessous appartiennent au canal distinct du portefeuille pour ordinateur.

### Formats du canal pour ordinateur autorisé séparément

| Plateforme | Ouvrir le portefeuille |
| --- | --- |
| macOS 14 ou version ultérieure | Ouvrez le DMG signé et notarié. Glissez **SOVEREIGN Wallet** dans **Applications**, puis ouvrez-le depuis Applications. Choisissez le téléchargement Apple Silicon ou Intel correspondant à votre Mac. |
| Windows x64 | Ouvrez le programme d’installation signé. Choisissez le français ou l’anglais, puis sélectionnez **Installer**. Ouvrez **SOVEREIGN Wallet** depuis le menu Démarrer. |
| Ubuntu 24.04 pour ordinateur, x86-64 | Ouvrez le paquet Debian authentifié avec votre gestionnaire de logiciels graphique. Ouvrez **SOVEREIGN Wallet** depuis le menu des applications. |

Le portefeuille s’ouvre dans votre navigateur par défaut au moyen d’une session locale authentifiée. Python, OpenSSL et libsodium sont intégrés au programme. Conservez les réglages de sécurité habituels de votre système.

Pour un ZIP de ce canal vérifié indépendamment, utilisez le paquet approuvé pour votre appareil et suivez ses instructions de première ouverture. Le lancement automatisé et l’acceptation interactive par Gatekeeper relèvent de preuves distinctes. [Instructions de première ouverture d’Apple](https://support.apple.com/fr-ca/102445)

### Vérifier le premier installateur

Pour les archives officielles de GENESIS ∞, utilisez la [procédure de vérification de la version immuable et de l’attestation](GENESIS-PARTICIPATION-FR.md#verify). Pour un installateur autorisé par le canal distinct, obtenez la politique de publication et son engagement de confiance indépendamment du site de téléchargement. Téléchargez l’installateur et son approbation signée. Utilisez la [commande de vérification](#verify-the-first-installer) avec un vérificateur déjà authentifié. Elle fonctionne hors ligne et indique la source, la version, la plateforme et le SHA-256 vérifiés. Ouvrez ensuite l’installateur selon les instructions de votre système. [Vérificateur d’empreinte dans le navigateur](https://montrealai.github.io/CRYPTOGENESIS/verify-release.html#fr)

1. Choisissez **Créer un portefeuille**, puis saisissez un nom et une phrase secrète d’au moins 16 caractères. Conservez une copie de la sauvegarde chiffrée si vous devez déplacer ce coffre vers un autre appareil.
2. Pour retrouver ce coffre, choisissez **Récupérer un portefeuille**, sélectionnez la sauvegarde chiffrée, puis saisissez sa phrase secrète. Les sauvegardes chiffrées de la RC.13 utilisent le même format.
3. Pour utiliser un compte sur la chaîne, connectez-vous à un réseau TEST authentifié dans **Réseau**. Un compte existant peut parrainer l’inscription d’un nouveau compte. Le portefeuille affiche les soldes et l’historique certifiés après vérification.
4. Dans **Réseau**, ouvrez **Mises à jour du portefeuille**. Le portefeuille vérifie le quorum de publication, la plateforme, l’expiration, le numéro de version et les octets téléchargés avant d’ouvrir le programme. L’installation est gérée par votre système.

Si la source habituelle est inaccessible, choisissez **Utiliser un miroir de publication** et saisissez le répertoire HTTPS d’un miroir indépendant. Vérifiez la source et la version affichées avant d’ouvrir le programme d’installation. Les deux voies utilisent la politique de publication déjà authentifiée par le portefeuille installé et le même numéro de version minimal conservé sur l’appareil.

**Périmètre.** Le canal distinct du portefeuille et les procédures de récupération TEST ont leurs propres qualifications. La récupération par 24 mots suit la procédure TEST qualifiée séparément. La récupération graphique du coffre décrite ici utilise une sauvegarde chiffrée. [Périmètre historique de récupération](WALLET-KEY-RC13.md#retrouver-un-compte-test-natif-avec-24-mots)

## Release qualification

The desktop workflow builds the four candidates on their native platforms, downloads their exact bytes to fresh hosted jobs, and exercises their bundled cryptographic providers and the English creation and French recovery journeys. The macOS candidate uses an ad hoc signature for packaging checks. Windows candidates are unsigned. The resulting artifacts are qualification evidence.

A separate release uses tags of the form `sovereign-wallet-desktop-1` and attaches the exact source, dependency pins, provenance, checksums and receipts. A trusted reviewer supplies the update policy and its independent pin when staging every release build. The installers are authorized as exact bytes under the pinned wallet release quorum. Each signed platform approval goes into the `wallet-updates` branch under its platform name such as `macos-arm64.json` after those bytes and their release have been verified. The wallet keeps its latest verified update sequence in private state.

An independent operator can mirror those original signed approval documents as `<directory>/<platform>.json` and the original installer bytes as `<directory>/sovereign-wallet-desktop-<sequence>/<filename>`. Serve both from the same HTTPS origin. The verifier uses the mirror for transport and uses the installed release quorum for authority. Obtain the initial trust pin and verifier from an independently authenticated source before using this option. Platform installer checks continue to apply.

For macOS, the release form of `package-wallet-dmg.sh` uses a Developer ID Application identity, team ID and an authorized `notarytool` keychain profile. Configure those in the protected signing environment. Retain the app and disk image signature and stapling receipts.

On the protected Windows runner, use `package-wallet-windows.ps1 -Release` with the pinned Inno Setup compiler, the absolute SDK `-SignTool` path and the enrolled `-PublisherSubject` certificate subject. Pass the independently enrolled update policy pin as `-PolicyPin`. Set `-SignCommand` to the organization's approved Inno signing command. The command ends in Inno's literal `$f` input placeholder. Configure the publisher and RFC 3161 SHA-256 timestamp in the signing service's command. The runner authenticates to the service using its protected identity. Retain the JSON receipt emitted by the packager for the installer and uninstaller. The packager verifies both embedded signatures with Windows and releases the installer after checking the final hash against the signing receipt. [Inno signing arguments](https://jrsoftware.org/inno-setup/documentation/topic_setup_signtool.htm) · [Microsoft SignTool verification](https://learn.microsoft.com/en-us/windows/win32/seccrypto/signtool)

Verify the actual public downloads on clean supported installations with their ordinary security settings. On Mac, exercise Finder download quarantine, drag-and-drop installation and Gatekeeper on both architectures. On Windows, exercise the download, SmartScreen and the graphical per-user wizard. On Ubuntu Desktop, exercise the graphical package installer and applications menu. Record creation, recovery, restart, the supported TEST payment journey and update acceptance from the public URLs before promoting the release.
