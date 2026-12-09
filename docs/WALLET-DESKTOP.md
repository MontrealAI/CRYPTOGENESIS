# SOVEREIGN KEY Ω — Desktop Wallet

[English](#english) · [Français](#français)

## English

Download the **separately authenticated Desktop Wallet** for your operating system.

| Platform | Open the wallet |
| --- | --- |
| macOS 14 or later | Open the signed and notarized DMG. Drag **SOVEREIGN Wallet** into **Applications**, then open it from Applications. Choose the Apple Silicon or Intel download that matches your Mac. |
| Windows x64 | Open the signed installer. Choose English or French and select **Install**. Open **SOVEREIGN Wallet** from Start. |
| Ubuntu 24.04 Desktop, x86-64 | Open the authenticated Debian package in your graphical software installer. Open **SOVEREIGN Wallet** from the applications menu. |

The app opens the wallet in your default browser through an authenticated local session. Its packaged Python, OpenSSL and libsodium provide the wallet runtime. Keep your normal system security settings.

For a separately verified sovereign macOS ZIP, choose the archive for your chip, extract it and launch the app from Finder. Confirm the exact bytes with the authenticated SOVEREIGN manifest first. If macOS blocks the verified app solely because its developer cannot be verified, use the per-app **Open Anyway** action in **System Settings → Privacy & Security** if your device policy permits it. This route still requires clean first-launch qualification on both Mac architectures for the exact archive offered. [Apple’s first-launch procedure](https://support.apple.com/en-ca/102445)

### Verify the first installer

Obtain the release policy and its trusted commitment independently of the download source. Download the installer and its signed platform approval from any authorized copy. From a verifier you already trust, check the package before opening it:

```sh
sovereign-wallet-update --policy release-policy.json --policy-pin "$POLICY_PIN" \
  --approval "$APPROVAL" --package "$INSTALLER" --platform "$PLATFORM"
```

Select `macos-arm64`, `macos-x64`, `windows-x64` or `linux-amd64`. The command works offline and prints the verified source, release sequence, platform and SHA-256. Use the corresponding native installation steps after verification. A portable browser verifier is also available for checking file bytes against an independently authenticated checksum manifest. [Browser checksum verifier](../explorer/verify-release.html)

1. Choose **Create wallet**, enter a name and a passphrase of at least 16 characters, then select **Create wallet**. Keep a copy of the encrypted backup if you will need to move this vault to another device.
2. To restore that vault, choose **Recover wallet**, select the encrypted backup and enter its passphrase. An existing RC.13 encrypted vault backup uses the same format.
3. For an on-chain account, connect to an authenticated TEST network in **Network**. An existing account can sponsor new account registration. The wallet shows certified balances and history after verification.
4. Use **Wallet updates** in **Network** to check for a release authorized by the installed release quorum. The wallet checks the selected platform, approval, expiry, sequence and downloaded bytes before opening the installer. Your operating system handles the installation.

If the default release source is unavailable, choose **Use a release mirror** and enter the HTTPS directory of an independent mirror. Review the source and release shown before opening the installer. Both transports use the release policy already authenticated by your installed wallet and the same locally retained update floor.

**Scope.** The Desktop Wallet is a separate software edition for controlled TEST use. Recovery from 24 words follows the separately qualified TEST procedure. The consumer vault recovery above uses an encrypted backup. [Wallet recovery scope](WALLET-KEY-RC13.md)

## Français

Téléchargez le **Portefeuille pour ordinateur authentifié séparément** pour votre système.

| Plateforme | Ouvrir le portefeuille |
| --- | --- |
| macOS 14 ou version ultérieure | Ouvrez le DMG signé et notarié. Glissez **SOVEREIGN Wallet** dans **Applications**, puis ouvrez-le depuis Applications. Choisissez le téléchargement Apple Silicon ou Intel correspondant à votre Mac. |
| Windows x64 | Ouvrez le programme d’installation signé. Choisissez le français ou l’anglais, puis sélectionnez **Installer**. Ouvrez **SOVEREIGN Wallet** depuis le menu Démarrer. |
| Ubuntu 24.04 pour ordinateur, x86-64 | Ouvrez le paquet Debian authentifié avec votre gestionnaire de logiciels graphique. Ouvrez **SOVEREIGN Wallet** depuis le menu des applications. |

Le portefeuille s’ouvre dans votre navigateur par défaut au moyen d’une session locale authentifiée. Python, OpenSSL et libsodium sont intégrés au programme. Conservez les réglages de sécurité habituels de votre système.

Pour une archive ZIP souveraine macOS authentifiée séparément, choisissez le fichier qui correspond à votre puce, décompressez-le et ouvrez l’application avec le Finder. Vérifiez d’abord l’archive exacte à l’aide du manifeste SOVEREIGN authentifié. Si macOS bloque l’application vérifiée uniquement parce que son développeur ne peut pas être vérifié, utilisez **Ouvrir quand même** dans **Réglages Système → Confidentialité et sécurité**, si la politique de l’appareil le permet. Le premier lancement de l’archive distribuée doit être qualifié sur les deux architectures Mac. [Procédure de premier lancement d’Apple](https://support.apple.com/fr-ca/102445)

### Vérifier le premier installateur

Obtenez la politique de publication et son engagement de confiance indépendamment du site de téléchargement. Téléchargez l’installateur et son approbation signée. Utilisez la [commande de vérification](#verify-the-first-installer) avec un vérificateur déjà authentifié. Elle fonctionne hors ligne et indique la source, la version, la plateforme et le SHA-256 vérifiés. Ouvrez ensuite l’installateur selon les instructions de votre système. [Vérificateur d’empreinte dans le navigateur](../explorer/verify-release.html#fr)

1. Choisissez **Créer un portefeuille**, puis saisissez un nom et une phrase secrète d’au moins 16 caractères. Conservez une copie de la sauvegarde chiffrée si vous devez déplacer ce coffre vers un autre appareil.
2. Pour retrouver ce coffre, choisissez **Récupérer un portefeuille**, sélectionnez la sauvegarde chiffrée, puis saisissez sa phrase secrète. Les sauvegardes chiffrées de la RC.13 utilisent le même format.
3. Pour utiliser un compte sur la chaîne, connectez-vous à un réseau TEST authentifié dans **Réseau**. Un compte existant peut parrainer l’inscription d’un nouveau compte. Le portefeuille affiche les soldes et l’historique certifiés après vérification.
4. Dans **Réseau**, ouvrez **Mises à jour du portefeuille**. Le portefeuille vérifie le quorum de publication, la plateforme, l’expiration, le numéro de version et les octets téléchargés avant d’ouvrir le programme. L’installation est gérée par votre système.

Si la source habituelle est inaccessible, choisissez **Utiliser un miroir de publication** et saisissez le répertoire HTTPS d’un miroir indépendant. Vérifiez la source et la version affichées avant d’ouvrir le programme d’installation. Les deux voies utilisent la politique de publication déjà authentifiée par le portefeuille installé et le même numéro de version minimal conservé sur l’appareil.

**Périmètre.** Ce portefeuille est une édition logicielle distincte destinée à TEST. La récupération par 24 mots suit la procédure TEST qualifiée séparément. La récupération graphique du coffre décrite ici utilise une sauvegarde chiffrée. [Périmètre de récupération](WALLET-KEY-RC13.md#français)

## Release qualification

The desktop workflow builds the four candidates on their native platforms, downloads their exact bytes to fresh hosted jobs, and exercises their bundled cryptographic providers and the English creation and French recovery journeys. The macOS candidate uses an ad hoc signature for packaging checks. Windows candidates are unsigned. The resulting artifacts are qualification evidence.

A separate release uses tags of the form `sovereign-wallet-desktop-1` and attaches the exact source, dependency pins, provenance, checksums and receipts. A trusted reviewer supplies the update policy and its independent pin when staging every release build. The installers are authorized as exact bytes under the pinned wallet release quorum. Each signed platform approval goes into the `wallet-updates` branch under its platform name such as `macos-arm64.json` after those bytes and their release have been verified. The wallet keeps its latest verified update sequence in private state.

An independent operator can mirror those original signed approval documents as `<directory>/<platform>.json` and the original installer bytes as `<directory>/sovereign-wallet-desktop-<sequence>/<filename>`. Serve both from the same HTTPS origin. The verifier uses the mirror for transport and uses the installed release quorum for authority. Obtain the initial trust pin and verifier from an independently authenticated source before using this option. Platform installer checks continue to apply.

For macOS, the release form of `package-wallet-dmg.sh` uses a Developer ID Application identity, team ID and an authorized `notarytool` keychain profile. Configure those in the protected signing environment. Retain the app and disk image signature and stapling receipts.

On the protected Windows runner, use `package-wallet-windows.ps1 -Release` with the pinned Inno Setup compiler, the absolute SDK `-SignTool` path and the enrolled `-PublisherSubject` certificate subject. Pass the independently enrolled update policy pin as `-PolicyPin`. Set `-SignCommand` to the organization's approved Inno signing command. The command ends in Inno's literal `$f` input placeholder. Configure the publisher and RFC 3161 SHA-256 timestamp in the signing service's command. The runner authenticates to the service using its protected identity. Retain the JSON receipt emitted by the packager for the installer and uninstaller. The packager verifies both embedded signatures with Windows and releases the installer after checking the final hash against the signing receipt. [Inno signing arguments](https://jrsoftware.org/inno-setup/documentation/topic_setup_signtool.htm) · [Microsoft SignTool verification](https://learn.microsoft.com/en-us/windows/win32/seccrypto/signtool)

Verify the actual public downloads on clean supported installations with their ordinary security settings. On Mac, exercise Finder download quarantine, drag-and-drop installation and Gatekeeper on both architectures. On Windows, exercise the download, SmartScreen and the graphical per-user wizard. On Ubuntu Desktop, exercise the graphical package installer and applications menu. Record creation, recovery, restart, the supported TEST payment journey and update acceptance from the public URLs before promoting the release.
