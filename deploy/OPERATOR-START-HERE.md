# SOVEREIGN Ω operator deployment kit

## English

Use this kit to stage a **valueless testnet** on an enrolled Linux host. It contains the installer, service and backup templates, keyless history tools and bilingual Ubuntu runbook from the release source.

1. Obtain `operator-deployment.zip`, the Python wheel, `SHA256SUMS` and its Sigstore bundle from the exact release tag approved for this site on the [GitHub Releases page](https://github.com/MontrealAI/CRYPTOGENESIS/releases). All four downloads must come from that same tag. Independently establish the expected release revision and authenticate the manifest before trusting the wheel or running the installer.
2. Extract the kit and enter the `SOVEREIGN` directory. Run `python3 deploy/install-ubuntu-testnet.py --help` to inspect the required public inputs. The wheel, host runtime, enrolled role, custody material and network trust anchors are provided separately.
3. Follow the [Ubuntu service and recovery runbook](../docs/UBUNTU-TESTNET-SERVICES.md). Stage the installation first. Confirm genesis, CA and peer identities before starting services. Record a separately retained head and verify a backup restoration before relying on the network.

The release also includes the full bilingual `operator-documentation.zip` and reproducible source package.

## Français

Cette trousse sert à préparer un **réseau d’essai sans valeur financière** sur un hôte Linux inscrit. Elle contient l’installateur, les modèles de services et de sauvegarde, les outils de vérification d’historique sans clé et le manuel bilingue Ubuntu de cette version.

1. Téléchargez `operator-deployment.zip`, le paquet Python au format wheel, `SHA256SUMS` et son attestation Sigstore depuis la version exacte autorisée pour ce site sur la [page des versions GitHub](https://github.com/MontrealAI/CRYPTOGENESIS/releases). Les quatre téléchargements doivent provenir de cette même version. Établissez la révision attendue par un canal de confiance et authentifiez le manifeste avant d’utiliser le paquet ou de lancer l’installateur.
2. Décompressez la trousse et placez-vous dans le répertoire `SOVEREIGN`. Lancez `python3 deploy/install-ubuntu-testnet.py --help` pour voir les entrées publiques requises. Le paquet Python, l’environnement d’exécution, le rôle inscrit, les éléments de garde et les points de confiance du réseau sont fournis séparément.
3. Suivez le [manuel Ubuntu des services et de la reprise](../docs/UBUNTU-TESTNET-SERVICES-FR.md). Préparez d’abord l’installation. Vérifiez la genèse, l’autorité de certification et l’identité des pairs avant le démarrage. Conservez séparément le dernier point de contrôle et vérifiez une restauration avant de vous fier au réseau.

La version comprend également la documentation bilingue complète dans `operator-documentation.zip` et le paquet source reproductible.
