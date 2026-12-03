# Guide de l’exploitant validateur

<a id="release"></a>

## Authentifier et installer RC.5

Dans un répertoire de travail vide sous Linux, utilisez un client GitHub fiable avec vérification d’attestations, curl, sha256sum, Python 3.12+ avec venv, OpenSSL 3.5+ doté du fournisseur requis et libsodium. Ces commandes authentifient une version d’essai publiée et l’installent dans le répertoire de travail. Pour l’exploitation, confirmez les empreintes de la version et du manifeste par le canal de publication de votre organisation. Un site hors ligne peut importer les mêmes fichiers depuis un miroir approuvé.

```bash
set -eu
umask 077
REPO=MontrealAI/CRYPTOGENESIS
TAG=sovereign-testnet-v0.1.0-rc.5
RELEASE=2804e9019a705b4ba2ef26cc6242256f7c985040
MANIFEST_SHA256=630ec3244430cb862f610a1ec60ca1a6395150d21876ae07ba81499eeff69e5f
WHEEL_NAME=cryptogenesis_omega-0.1.0-py3-none-any.whl
WHEEL_SHA256=cf22e431b3c72d2ab5b4a88e5521a1dee14dd6264771a76ca4b0414bf44bc36d
ASSETS="$PWD/release"
mkdir -p "$ASSETS"
for name in SHA256SUMS SHA256SUMS.sigstore.json "$WHEEL_NAME" operator-deployment.zip cross-host-4.zip; do
  curl -fsSL --retry 2 "https://github.com/$REPO/releases/download/$TAG/$name" -o "$ASSETS/$name"
done
gh attestation verify "$ASSETS/SHA256SUMS" --bundle "$ASSETS/SHA256SUMS.sigstore.json" --repo "$REPO" \
  --signer-workflow "$REPO/.github/workflows/testnet-prerelease.yml" \
  --source-ref "refs/heads/release/$TAG" --source-digest "$RELEASE" --deny-self-hosted-runners
printf '%s  %s\n' "$MANIFEST_SHA256" "$ASSETS/SHA256SUMS" | sha256sum --check --strict
(cd "$ASSETS" && python3 -I - <<'PYTHON'
import hashlib
from pathlib import Path
pins = {name: digest for digest, name in (line.split() for line in Path("SHA256SUMS").read_text().splitlines())}
for name in ("cryptogenesis_omega-0.1.0-py3-none-any.whl", "operator-deployment.zip", "cross-host-4.zip"):
    with Path(name).open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != pins[name]:
            raise SystemExit("SHA-256 mismatch: " + name)
    print(name, "OK")
PYTHON
)
python3 -m venv "$PWD/sovereign-venv"
PYTHON="$PWD/sovereign-venv/bin/python"
"$PYTHON" -I -m pip install --no-index --no-deps "$ASSETS/$WHEEL_NAME"
"$PYTHON" -I -m cryptogenesis doctor
"$PYTHON" -I -m zipfile -e "$ASSETS/operator-deployment.zip" "$PWD/verified-kit"
KIT="$PWD/verified-kit/SOVEREIGN"
```

Résultat attendu : identité du processus de publication authentifiée, trois fichiers marqués OK et diagnostic `ok: true` pour les algorithmes activés. Si l’attestation, l’empreinte, le fournisseur ou l’horloge divergent, arrêtez l’installation. Récupérez l’original signé par un canal fiable. Qualifiez le moteur installé sur chaque hôte réel. [Version publiée](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.5)

<a id="validator"></a>

## Préparer un validateur inscrit

Utilisez Bash et conservez les variables de la vérification de version. L’autorité d’inscription fournit le chemin absolu du répertoire public INPUT, contenant genesis.json, genesis-possession.json, topology.json, ca.pem et le certificat du rôle inscrit. ROLE est son nom exact et LISTEN l’adresse numérique de liaison autorisée. CHAIN_ID, TOPOLOGY_SHA256 et CA_SHA256 sont confirmés séparément pour le réseau existant. L’activation exige un interpréteur et des répertoires parents contrôlés par root. Cette première passe écrit uniquement dans un nouveau répertoire de préparation.

```bash
: "${ROLE:?}" "${LISTEN:?}" "${INPUT:?}" "${CHAIN_ID:?}" "${TOPOLOGY_SHA256:?}" "${CA_SHA256:?}"
STAGE=$(mktemp -d)
args=(--role "$ROLE" --listen "$LISTEN" --python "$PYTHON" --release "$RELEASE"
      --wheel "$ASSETS/$WHEEL_NAME" --wheel-sha256 "$WHEEL_SHA256" --chain-id "$CHAIN_ID"
      --topology-sha256 "$TOPOLOGY_SHA256" --ca-sha256 "$CA_SHA256" --genesis "$INPUT/genesis.json"
      --possession "$INPUT/genesis-possession.json" --topology "$INPUT/topology.json"
      --ca "$INPUT/ca.pem" --certificate "$INPUT/$ROLE.pem")
"$PYTHON" -IB "$KIT/deploy/install-ubuntu-testnet.py" --root "$STAGE" "${args[@]}"
```

Le reçu identifie le rôle et la chaîne avec `service_started: false` et `financial_authority: false`. Répéter les mêmes entrées préserve la configuration publique. Un fichier divergent arrête la préparation : conservez et examinez les entrées. L’exploitant fournit séparément portefeuille de validation, clés mTLS autorisées, certificat observateur inscrit et point de contrôle selon les procédures de garde. Un certificat public ne remplace pas l’inscription privée.

<a id="operate"></a>

## Démarrer les services et confirmer le fonctionnement

Sur l’hôte systemd autorisé, suivez le guide Ubuntu pour les chemins appartenant à root, identités, permissions et clés. Les droits root servent à installer les unités, configurer les identités et démarrer les services. Examinez d’abord les fichiers rendus dans STAGE. L’installateur réel contrôle le chemin Python administré : n’activez pas une unité avec l’interpréteur temporaire ci-dessus. Limitez le port convenu aux pairs et observateurs inscrits. Conservez le canal de gestion hors bande, une horloge fiable et le contact d’astreinte. [Installation et vérifications de garde](../UBUNTU-TESTNET-SERVICES-FR.md)

```bash
: "${ROLE:?}"
PEER="cryptogenesis-native-peer@$ROLE.service"
WATCH="sovereign-testnet-watch@$ROLE.service"
BACKUP="sovereign-testnet-backup@$ROLE.service"
TIMER="sovereign-testnet-backup@$ROLE.timer"
sudo systemctl enable --now "$PEER" "$WATCH"
sudo systemctl start "$BACKUP"
sudo systemctl enable --now "$TIMER"
systemctl is-active "$PEER" "$WATCH" "$TIMER"
sudo cat "/var/lib/sovereign-history-input/$ROLE/health.json"
```

Attendez des unités actives, une sauvegarde réussie et un contrôle récent dont l’identité de chaîne, la hauteur et la tête correspondent au point de contrôle conservé séparément. Vérifiez après un redémarrage contrôlé, suivez un travail admis jusqu’à certification et exigez la confirmation d’un observateur indépendant avant de déclarer le réseau opérationnel. Un hôte seul ne qualifie pas un réseau international.
