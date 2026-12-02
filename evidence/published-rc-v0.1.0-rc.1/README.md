# Published RC verification · Vérification de la version candidate publiée

GitHub published immutable release **466809596** on December 2, 2026 at 19:54:30 UTC. Its 23 files total **152,925,934 bytes**. The release tag `sovereign-testnet-v0.1.0-rc.1` points to `c8598d6683864f4c3359b02fa5f0cf04dd9d434a`. All 51 enrolled canonical jobs passed. The publisher then assembled, attested and published the files. [Public release](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.1) · [Publisher run](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/46956217702)

Fresh hosted machines downloaded the public packages and ran their installed clients. Each reproduced the historical two-block tip and a six-block wallet journey covering funding, transfer, key rotation and recovery. Linux and macOS used a four-validator mTLS fixture. Windows used in-process native certificates. The Linux run also reproduced the source and operator package, verified eight container layers and replayed seven monetary, productive, ownership and evolution evidence groups. GitHub hosted all three consumers. Independent operator commissioning and financial activation require separate authorization. [Consumer run](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/46957349316)

| Platform / plateforme | Files downloaded / fichiers téléchargés | Original Actions artifact / artefact d’origine | Preserved original bytes / copie pérenne |
|---|---:|---|---|
| Linux x86-64 | 23 | [15646928482](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/46957349316/artifacts/15646928482) | [Linux ZIP](published-rc-consumer-Linux-1.zip) |
| macOS Arm64 | 6 | [15647401105](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/46957349316/artifacts/15647401105) | [macOS ZIP](published-rc-consumer-macOS-1.zip) |
| Windows x64 | 6 | [15646802979](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/46957349316/artifacts/15646802979) | [Windows ZIP](published-rc-consumer-Windows-1.zip) |

The three ZIP digests were checked against GitHub’s artifact API. This directory also preserves the exact published checksum manifest and its detached Sigstore bundle. The manifest SHA-256 is `b430b0a95a55d727be284d38f63ab13d29b2231a8c0efe8e8026d8720f628e4e`. It lists 21 payloads. The manifest and its signature bundle account for the other two release files. [Machine-readable register](register.json) · [Checksum manifest](SHA256SUMS) · [Sigstore bundle](SHA256SUMS.sigstore.json)

## Verify locally · Vérifier localement

From this directory, Python 3.11 or later can check all preserved receipts offline. The optional `--assets` argument also hashes all 23 release files downloaded to a directory of your choice. Use the separate GitHub CLI command to authenticate the manifest to the publisher workflow, release branch and reviewed commit. Obtain trusted root material and the expected source through your normal independent channels.

Depuis ce répertoire, Python 3.11 ou une version ultérieure peut vérifier hors ligne les trois reçus archivés. L’option `--assets` permet aussi de vérifier les 23 fichiers téléchargés dans le répertoire choisi. La commande GitHub CLI authentifie le manifeste par rapport au processus de publication, à la branche et à la révision vérifiée. Obtenez les racines de confiance et la révision attendue par vos canaux indépendants habituels.

```sh
python3 verify.py
python3 verify.py --assets /path/to/downloaded-release
gh attestation verify SHA256SUMS --bundle SHA256SUMS.sigstore.json \
  --repo MontrealAI/CRYPTOGENESIS \
  --signer-workflow MontrealAI/CRYPTOGENESIS/.github/workflows/testnet-prerelease.yml \
  --source-ref refs/heads/release/sovereign-testnet-v0.1.0-rc.1 \
  --source-digest c8598d6683864f4c3359b02fa5f0cf04dd9d434a
```

## Français

GitHub a publié la version candidate immuable **466809596** le 2 décembre 2026 à 19 h 54 min 30 s UTC. Ses 23 fichiers totalisent **152 925 934 octets**. Les 51 tâches de qualification de la révision canonique ont réussi. Le processus de publication a ensuite assemblé, attesté et publié les fichiers. L’étiquette, la révision exacte, les liens publics et les reçus figurent ci-dessus.

Trois nouvelles machines hébergées ont téléchargé les paquets publics et exécuté les clients installés. Chacune a reproduit l’empreinte historique au bloc 2 et le parcours du portefeuille jusqu’au bloc 6, y compris l’approvisionnement, le transfert, la rotation des clés et la récupération. Linux et macOS ont utilisé quatre validateurs reliés par TLS mutuel. Windows a utilisé des certificats natifs dans un même processus. Linux a aussi reproduit l’archive source et le paquet opérateur, vérifié huit couches de conteneur et rejoué sept groupes de preuves sur la monnaie, la production, la propriété et l’évolution. GitHub a hébergé les trois vérifications. La mise en service par des opérateurs indépendants et l’activation financière relèvent d’autorisations distinctes.

Les empreintes des trois ZIP correspondent aux valeurs fournies par l’API GitHub. Le manifeste signé décrit 21 charges utiles. Le manifeste lui-même et sa signature détachée portent le nombre de fichiers publiés à 23. Les copies archivées ci-dessus restent consultables après l’expiration des artefacts temporaires.
