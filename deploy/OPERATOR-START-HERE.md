# SOVEREIGN Ω operator deployment kit

## English

**For GENESIS ∞ v1.0.0**, use the [Linux validator download](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/downloads.html#validator) and [verification guide](../docs/GENESIS-PARTICIPATION-EN.md#verify). Confirm your operator assignment before connecting. The following instructions apply only to historical TEST releases that ship `operator-deployment.zip`.

1. Obtain the site's approved tag (`RELEASE_TAG`), full source commit and signed manifest SHA-256 through a trusted channel. Keep the site's approval in a JSON file (`PINS`) with the string fields `tag`, `source_sha` and `manifest_sha256`. Set `PINS` to the path of that file and `RELEASE_TAG` to the approved tag.
2. In a fresh working directory on Ubuntu, run [the verification commands below](#verify) with Python 3.12 or later, curl, sha256sum and a GitHub CLI with attestation support. The commands authenticate the verifier itself. It checks the approved release commit, immutable tag, signed manifest and publisher, then downloads and hashes the operator files. To use the copy in the extracted worldwide kit, set `VERIFIER_PATH` to its `sources/scripts/verify_operator_release.py`. A successful run writes `verified/operator-release.json`. Keep it with the manifest, attestation and original downloads.
3. Extract `verified/assets/operator-deployment.zip` and enter its `SOVEREIGN` directory. Use the wheel from the same `verified/assets` directory. The installer lists its inputs with `python3 deploy/install-ubuntu-testnet.py --help`. Follow the [Ubuntu service and recovery runbook](../docs/UBUNTU-TESTNET-SERVICES.md) to stage the approved valueless testnet. Verify enrollment, custody and network trust anchors before starting services. Retain a trusted head separately and verify a backup restoration.

## Français

**Pour GENESIS ∞ v1.0.0**, consultez le [téléchargement du validateur Linux](https://montrealai.github.io/CRYPTOGENESIS/ecosystem/telechargements.html#validator) et le [guide de vérification](../docs/GENESIS-PARTICIPATION-FR.md#verify). Confirmez votre affectation avant la connexion. La procédure ci-dessous vise uniquement les anciennes versions TEST qui fournissent `operator-deployment.zip`.

1. Obtenez par un canal de confiance l’étiquette autorisée pour le site (`RELEASE_TAG`), le commit source complet et l’empreinte SHA-256 du manifeste signé. Conservez l’autorisation du site dans un fichier JSON (`PINS`) avec les champs texte `tag`, `source_sha` et `manifest_sha256`. Affectez à `PINS` le chemin de ce fichier et à `RELEASE_TAG` l’étiquette autorisée.
2. Dans un répertoire de travail neuf sous Ubuntu, exécutez [les commandes de vérification ci-dessous](#verify) avec Python 3.12 ou ultérieur, curl, sha256sum et une version de GitHub CLI qui vérifie les attestations. Les commandes authentifient le vérificateur. Il contrôle le commit autorisé, l’étiquette immuable, le manifeste signé et son auteur, puis télécharge les fichiers d’exploitation et vérifie leurs empreintes. Pour utiliser la copie de la trousse internationale décompressée, affectez à `VERIFIER_PATH` le chemin de son fichier `sources/scripts/verify_operator_release.py`. Une fois la vérification réussie, conservez le reçu `verified/operator-release.json` avec le manifeste, l’attestation et les téléchargements d’origine.
3. Décompressez `verified/assets/operator-deployment.zip` et entrez dans le répertoire `SOVEREIGN`. Utilisez le paquet Python wheel du même répertoire `verified/assets`. La commande `python3 deploy/install-ubuntu-testnet.py --help` affiche les paramètres requis. Suivez le [manuel Ubuntu des services et de la reprise](../docs/UBUNTU-TESTNET-SERVICES-FR.md) pour préparer le réseau d’essai sans valeur financière autorisé. Vérifiez l’inscription, la garde des clés et les points de confiance du réseau avant le démarrage. Conservez séparément une tête de chaîne de confiance et vérifiez une restauration de sauvegarde.

<a id="verify"></a>

## Verification · Vérification

```sh
(
  set -eu
  : "${RELEASE_TAG:?}" "${PINS:?}"
  if [ -n "${VERIFIER_PATH:-}" ]; then
    cp -- "$VERIFIER_PATH" verify_operator_release.py
  else
    curl --fail --silent --show-error --location --proto '=https' \
      'https://raw.githubusercontent.com/MontrealAI/CRYPTOGENESIS/20726feb57f93ae626bcdccce61e2908b5528905/scripts/verify_operator_release.py' \
      --output verify_operator_release.py
  fi
  printf '%s  %s\n' 48c64d75f6c9b8f72e0c9b1c25d2d0a1157a3a8c6b885764b3211244f5fd20e2 verify_operator_release.py | sha256sum --check -
  python3 -I verify_operator_release.py --tag "$RELEASE_TAG" --pins "$PINS" --output verified
)
```
