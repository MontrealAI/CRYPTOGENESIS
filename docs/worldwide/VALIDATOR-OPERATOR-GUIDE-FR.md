# Guide de l’exploitant validateur

<a id="release"></a>

## Exemple historique du 3 décembre 2026 · authentifier et installer RC.5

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
for name in SHA256SUMS SHA256SUMS.sigstore.json "$WHEEL_NAME" operator-deployment.zip operator-documentation.zip provenance.json cross-host-4.zip cross-host-7.zip; do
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
for name in ("cryptogenesis_omega-0.1.0-py3-none-any.whl", "operator-deployment.zip", "operator-documentation.zip", "provenance.json", "cross-host-4.zip", "cross-host-7.zip"):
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

Résultat attendu : identité du processus de publication authentifiée, six fichiers marqués OK et diagnostic `ok: true` pour les algorithmes activés. Si l’attestation, l’empreinte, le fournisseur ou l’horloge divergent, arrêtez l’installation. Récupérez l’original signé par un canal fiable. Qualifiez le moteur installé sur chaque hôte réel. [Version publiée](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.5)

<a id="select-release"></a>

## Choisir, authentifier et installer une version publiée

Choisissez l’étiquette voulue, par exemple `sovereign-testnet-v0.1.0-rc.6` ou `sovereign-testnet-v0.1.0-rc.7`, après sa publication immuable. Exécutez ces commandes sous Bash sur Linux, depuis le dépôt révisé ou un kit international préalablement authentifié et décompressé. Demandez à l’autorité de publication son fichier `operator-release-pins.json`, conservé antérieurement, avec l’étiquette exacte `tag`, les 40 caractères de `source_sha` et les 64 caractères de `manifest_sha256`. Authentifiez ce dossier par un canal distinct et placez-le dans le répertoire de travail. À l’invite, entrez l’étiquette demandée séparément. Le script vérifie la publication immuable, l’étiquette Git effective et l’identité Sigstore du processus, de sa branche et de la révision. Il authentifie ensuite le paquet Python, le kit de déploiement, la documentation des exploitants, la provenance des producteurs et les archives à quatre et sept validateurs. Pour RC.7, il authentifie aussi le kit international autonome. Une substitution d’étiquette ou d’empreinte arrête la procédure. Le répertoire de sortie doit être neuf. [Examiner le sélecteur](../../scripts/verify_operator_release.py) · [Preuves de publication et de consommation sur trois plateformes](../PUBLISHED-RC-VERIFICATION.md)

```bash
set -eu
umask 077
read -r -p 'Release tag / Étiquette : ' TAG
PINS="$PWD/operator-release-pins.json"
SELECTOR="$PWD/scripts/verify_operator_release.py"
if [ ! -f "$SELECTOR" ]; then SELECTOR="$PWD/sources/scripts/verify_operator_release.py"; fi
OUTPUT="$PWD/selected-release"
python3 -I "$SELECTOR" --tag "$TAG" --pins "$PINS" --output "$OUTPUT"
ASSETS="$OUTPUT/assets"
WHEEL_NAME=cryptogenesis_omega-0.1.0-py3-none-any.whl
RELEASE=$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["source_sha"])' "$OUTPUT/operator-release.json")
WHEEL_SHA256=$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["operator_assets"][sys.argv[2]])' "$OUTPUT/operator-release.json" "$WHEEL_NAME")
python3 -m venv "$OUTPUT/venv"
PYTHON="$OUTPUT/venv/bin/python"
"$PYTHON" -I -m pip install --no-index --no-deps "$ASSETS/$WHEEL_NAME"
"$PYTHON" -I -m cryptogenesis doctor > "$OUTPUT/provider-doctor.json"
"$PYTHON" -I - "$OUTPUT" <<'PYTHON'
import json, platform, sys
from importlib.metadata import version
from pathlib import Path
out = Path(sys.argv[1])
release = json.loads((out / "operator-release.json").read_bytes())
doctor = json.loads((out / "provider-doctor.json").read_bytes())
required = {"ml-dsa-65", "slh-dsa-sha2-128f"}
if doctor.get("ok") is not True or not required <= {row["algorithm"] for row in doctor["algorithms"] if row.get("ok") is True}:
    raise SystemExit("required provider check failed")
receipt = {"release": release, "installed_wheel_version": version("cryptogenesis-omega"), "python": platform.python_version(), "platform": platform.platform(), "openssl": doctor["openssl"], "required_suites": sorted(required), "outcome": "wheel installed and provider diagnostic passed"}
(out / "operator-installation.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
PYTHON
"$PYTHON" -I -m zipfile -e "$ASSETS/operator-deployment.zip" "$OUTPUT/verified-kit"
KIT="$OUTPUT/verified-kit/SOVEREIGN"
```

Conservez étiquette choisie, identifiant de publication, manifeste signé, attestation, empreintes des artefacts, `provider-doctor.json` et `operator-installation.json`. Le reçu d’installation consigne le résultat réel du paquet et de son fournisseur sur cet hôte. Pour accepter le site, ajoutez le reçu de préparation, un point de contrôle indépendant de **la même version et de la même cohorte**, un reçu de restauration et la décision authentifiée de l’exploitant. Comparez l’empreinte du kit international RC.7 à son entrée dans `operator-release.json`. Une publication absente, une empreinte divergente ou un fournisseur indisponible laisse le site en attente. L’exemple RC.5 ci-dessus utilise une version publiée. Obtenez de l’autorité de publication les empreintes propres à chaque étiquette ultérieure.

Le 3 décembre 2026, l’installation RC.6 a authentifié la publication `468111196` et exercé ML-DSA-65 et SLH-DSA-SHA2-128f. L’exercice RC.5 reste disponible à titre comparatif. [Installation RC.6 et contrôles de substitution](../../evidence/worldwide-operator-selector-rc6.json) · [Reçu historique RC.5](../../evidence/worldwide-operator-selector-rc5.json)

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

Avant l’activation, consultez [l’état de la sauvegarde planifiée pour la version](DISASTER-RECOVERY-FR.md#scheduled-backups). La minuterie horaire RC.6 d’origine a démarré un service qui a quitté avec le code 1 sous Ubuntu. Appliquez la correction propre à la version et répétez l’essai sur l’hôte visé avant de vous fier aux sauvegardes planifiées. Les commandes ci-dessous démarrent le pair inscrit et la surveillance, puis affichent l’état du service de sauvegarde et de sa minuterie pour le diagnostic.

```bash
: "${ROLE:?}"
PEER="cryptogenesis-native-peer@$ROLE.service"
WATCH="sovereign-testnet-watch@$ROLE.service"
BACKUP="sovereign-testnet-backup@$ROLE.service"
TIMER="sovereign-testnet-backup@$ROLE.timer"
sudo systemctl enable --now "$PEER" "$WATCH"
systemctl is-active "$PEER" "$WATCH"
systemctl show "$BACKUP" -p InvocationID -p Result -p ExecMainStatus
systemctl show "$TIMER" -p ActiveState -p LastTriggerUSec
sudo cat "/var/lib/sovereign-history-input/$ROLE/health.json"
```

Comparez la chaîne, la hauteur et la tête de la surveillance au point de contrôle conservé indépendamment. Pour accepter une sauvegarde, exigez une véritable invocation du service, une sortie réussie, l’instantané achevé et une restauration sans clé jusqu’à la même tête. L’état `active (waiting)` de la minuterie renseigne uniquement sur la planification. Vérifiez le site après un redémarrage contrôlé et obtenez la confirmation d’un observateur administré séparément avant de déclarer le réseau opérationnel.
