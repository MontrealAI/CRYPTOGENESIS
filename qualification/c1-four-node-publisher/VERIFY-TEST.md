# Four-NODE TEST · Verify and stage / Vérifier et préparer

**Private TCP transport only.** Staging grants no permission to start a NODE,
connect AWS, open a public service, sign, operate a validator or settle TEST.
A local CID check establishes content integrity only.

**Transport TCP privé uniquement.** La préparation ne permet ni démarrage,
ni connexion AWS, ni service public, ni signature, ni validation, ni paiement.
La vérification locale d’un CID confirme uniquement l’intégrité du contenu.

## 1 · Authenticate / Authentifier

Use the exact ZIP, a trusted GitHub CLI with attestation support, and the
independently approved release record. Read this procedure at the pinned
protected revision before trusting anything in a downloaded archive.
Run verification on an approved staging workstation. Obtain the protected
publisher commit and ZIP digest from the approved record, independently of
the download. The transport input commit and the publisher commit differ.
Stop if either pin, the record, or an attestation is missing.

Utiliser le ZIP exact et une version fiable de GitHub CLI qui vérifie les
attestations. Lire cette procédure à la révision protégée approuvée. Sur un
poste de préparation autorisé, obtenir la révision de publication et
l’empreinte du ZIP dans le registre approuvé, indépendamment du téléchargement.
La révision du transport source est différente. S’il manque une preuve,
une empreinte ou le registre de publication, arrêter.

```bash
set -euo pipefail
: "${PUBLISHER_COMMIT:?}" "${ZIP_SHA256:?}"
[[ "$PUBLISHER_COMMIT" =~ ^[0-9a-f]{40}$ && "$ZIP_SHA256" =~ ^[0-9a-f]{64}$ ]]
ZIP=SOVEREIGN-C1-Four-NODE-TEST-Runtime.zip
echo "$ZIP_SHA256  $ZIP" | sha256sum -c -
gh attestation verify "$ZIP" --repo MontrealAI/CRYPTOGENESIS \
  --signer-workflow MontrealAI/CRYPTOGENESIS/.github/workflows/c1-four-node-publisher.yml \
  --source-ref refs/heads/test/four-node-operational-publisher \
  --source-digest "$PUBLISHER_COMMIT" --deny-self-hosted-runners
```

## 2 · Stage offline / Préparer hors ligne

Only after separate placement authorization, transfer the verified ZIP once
and use the same independently authenticated digest. Keep credentials away
from the target. Use a fresh private directory on Ubuntu 24.04 x86-64 as a
dedicated non-root installer. Retain all notices. Stop on any error.

Après autorisation distincte du placement, transférer une seule fois le ZIP
vérifié. Garder les identifiants hors de la machine cible. Réutiliser la même
empreinte authentifiée. Préparer un dossier privé neuf sous Ubuntu 24.04
x86-64 avec un compte dédié sans privilèges. Conserver tous les avis.
Arrêter à la première erreur.

```bash
set -euo pipefail
umask 077
: "${ZIP_SHA256:?}"
[[ "$ZIP_SHA256" =~ ^[0-9a-f]{64}$ ]]
ZIP=SOVEREIGN-C1-Four-NODE-TEST-Runtime.zip
echo "$ZIP_SHA256  $ZIP" | sha256sum -c -
mkdir installer
unzip -p "$ZIP" prepare_four_node_runtime.py > installer/stage.py
python3 -IB installer/stage.py --verified-sha256 "$ZIP_SHA256" "$ZIP" ./transport
(cd transport && sha256sum --quiet -c FILES.sha256)
```

## 3 · Stop before commissioning / Attendre la mise en service

There is no automatic startup. Verify the installed inventory before each
authorized start. Read the installed OPERATIONS.md and the approved host
plan before enrollment. The source ZIP is a reproducibility input. Its
upstream operations document describes an older publisher. Use the installed
document and the outer ZIP verification above. Preserve the ZIP and its
authentication evidence off the trial host.

Le démarrage reste manuel. Vérifier l’inventaire installé avant chaque
démarrage autorisé. Lire le fichier OPERATIONS.md installé et le plan de
l’hôte avant l’inscription. Le ZIP source sert à reproduire le paquet. Sa
documentation d’origine décrit une publication antérieure. Suivre les
instructions installées et la vérification du ZIP complet ci-dessus.
Conserver ce ZIP et ses preuves sur un autre hôte.

A trusted host administrator must expose one immutable installation to the
service accounts. On 00003 use one read-only installation for both roles.
A dedicated group can receive read access to files, traverse access to
directories and execute access to node only. Never grant service accounts
write access to the installation. Keep the two private state directories
separate, mode 0700, one per dedicated user. Account for both roles, the
download, all writes, metadata and overhead under one host budget. Require
measured headroom, independent shutdown and a witnessed withdrawal plan.
Never copy operating state into a package or workflow.

Une seule installation immuable par hôte. Sur 00003, partager en lecture
seule les fichiers du programme entre les deux comptes de service. Un groupe
dédié peut lire les fichiers, parcourir les dossiers et exécuter uniquement
node. Aucun droit d’écriture dans l’installation. Séparer les dossiers
d’état privés, mode 0700, un par compte. Appliquer à l’hôte une limite
commune qui inclut les deux rôles, le téléchargement, toutes les écritures,
les métadonnées et les frais de fonctionnement. Mesurer la marge réelle,
prévoir un arrêt indépendant et faire constater le retrait. Aucune donnée
d’exploitation dans un paquet ou un flux de compilation.
