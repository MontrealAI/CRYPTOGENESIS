# Témoins, observateurs et archives publiques

<a id="observer"></a>

## Exploiter un observateur sans clé de signature

Inscrivez un certificat lecteur distinct dans la topologie native. « Sans clé de signature » concerne le registre : l’observateur utilise son propre identifiant mTLS. Rendez inaccessibles les clés des validateurs et témoins. Le service lit les certificats publics et écrit un reçu de santé. Obtenez autorité, topologie, genèse et tête actuelle par des canaux fiables indépendants. Amorcez l’observateur vide à la genèse approuvée ou fournissez le préfixe public complet validé jusqu’à un point ultérieur. [Installation, autorisations et surveillance](../UBUNTU-TESTNET-SERVICES-FR.md)

<a id="history"></a>

## Vérifier propriété et règlement historiques

Authentifiez l’étiquette choisie avec le [sélecteur de version](VALIDATOR-OPERATOR-GUIDE-FR.md#select-release) ou l’exemple RC.5 daté. Conservez ses variables `TAG`, `RELEASE`, `ASSETS` et `PYTHON` dans cette session Bash. Le fichier `provenance.json` authentifié désigne le validateur de retour des deux cohortes et la tentative ayant effectivement produit chaque archive. Identifiez le dépositaire ou la tâche correspondant à la version choisie avant de retenir le point de contrôle. La commande suivante affiche les identités des producteurs.

```bash
"$PYTHON" -I - "$ASSETS/provenance.json" "$TAG" "$RELEASE" <<'PYTHON'
import json, sys
from pathlib import Path
record = json.loads(Path(sys.argv[1]).read_bytes())
if (record["tag"], record["source"]) != (sys.argv[2], sys.argv[3]):
    raise SystemExit("provenance tag or source differs")
producer = record["qualified_main_runs"]["host-ceremony"]
for count in (4, 7):
    suffix = f" / {count} validators / v{count - 1}"
    jobs = [job for job in producer["jobs"] if job["name"].endswith(suffix)]
    if len(jobs) != 1:
        raise SystemExit("missing or ambiguous returning-validator job")
    job = jobs[0]
    expected_url = f"https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/{producer['id']}/job/{job['id']}"
    if job["url"] != expected_url:
        raise SystemExit("unexpected producer job URL")
    print(count, "validators / validateurs", "attempt", job["attempt"], expected_url)
PYTHON
```

Lisez le relevé de vérification conservé séparément par ce producteur via un canal authentifié distinct de l’archive à rejouer. Pour un audit rétrospectif de l’intégration continue, les champs `chain_id`, `witness_policy_digest`, `verified_at_unix`, `tip`, `state_root` et `height` imprimés par le validateur de retour donnent respectivement `HISTORY_CHAIN`, `HISTORY_POLICY`, `HISTORY_TIME`, `HISTORY_TIP`, `HISTORY_ROOT` et `HISTORY_HEIGHT`. Fixez `COHORT` à 4 ou 7 selon le producteur retenu. La valeur par défaut est 4. Relevez `HISTORY_HEIGHT` dans le même dossier. Les deux canaux GitHub ont un administrateur d’hébergement commun. Des organisations indépendantes conservent et authentifient leur propre copie de l’engagement.

```bash
COHORT=${COHORT:-4}
case "$COHORT" in 4|7) ;; *) exit 2 ;; esac
: "${HISTORY_CHAIN:?}" "${HISTORY_POLICY:?}" "${HISTORY_TIME:?}"
: "${HISTORY_TIP:?}" "${HISTORY_ROOT:?}" "${HISTORY_HEIGHT:?}"
AUDIT=$(mktemp -d)
"$PYTHON" -I -m zipfile -e "$ASSETS/cross-host-$COHORT.zip" "$AUDIT/archive"
"$PYTHON" -I -m qualification.hosted_replay "$AUDIT/archive" \
  --chain-id "$HISTORY_CHAIN" --policy-digest "$HISTORY_POLICY" --at-unix "$HISTORY_TIME" > "$AUDIT/replay.json"
"$PYTHON" -I - "$AUDIT/replay.json" "$HISTORY_TIP" "$HISTORY_ROOT" "$HISTORY_HEIGHT" "$COHORT" <<'PYTHON'
import json, sys
from pathlib import Path
receipt = json.loads(Path(sys.argv[1]).read_bytes())
expected = (sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]))
actual = (receipt["tip"], receipt["state_root"], receipt["height"], receipt["validator_count"])
if actual != expected or receipt["verified"] is not True:
    raise SystemExit("terminal record differs from the independently retained head")
print("Retained verified receipt / Reçu vérifié conservé", sys.argv[1])
PYTHON
```

**Résultat historique RC.5 du 3 décembre 2026.** Le rejeu à quatre validateurs a vérifié la hauteur 3, sept reçus de rôles signés et des soldes de 72 et 28. La cohorte de sept validateurs a vérifié dix reçus signés. Les liens de producteurs et heures d’audit correspondants valent pour cette seule version et cette cohorte. Un nœud qui rejoint le réseau exige un point de contrôle actuel et autorisé. Pour vérifier une propriété ou un règlement, examinez également le reçu du compte, de l’actif, du Job ou de la transaction. [Tâche RC.5 à quatre validateurs](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47042889153/job/144045186944) · [Tâche RC.5 à sept validateurs](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47042889153/job/144050112851) · [Vérificateur historique](../HOSTED-CEREMONY-REPLAY.md)

**Rejeu de RC.6 du 3 décembre 2026.** La première tentative de la cérémonie hébergée qualifiée a produit sept reçus de rôles signés pour la cohorte de quatre validateurs et dix pour celle de sept. Le paquet installé a rejoué les deux archives jusqu’à la hauteur 3. Une substitution de tête terminale a été refusée dans chaque cohorte. Authentifiez la version et son journal du dernier validateur revenu en ligne avant de choisir l’heure d’audit historique. [Quatre validateurs](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47158450345/job/144438877288) · [Sept validateurs](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47158450345/job/144443271616) · [Dossier complet du rejeu (ZIP)](../../evidence/worldwide-operator-selector-rc6.zip)

<a id="witness"></a>

## Autoriser et conserver un point de contrôle

Un témoin autorisé vérifie la politique exacte et choisit la tête indépendamment. Il rejoue l’archive avant de signer l’énoncé commun liant chaîne, hauteur, tête, état et période de validité. Le collecteur assemble les fragments publics concordants. Chaque lecteur vérifie la fraîcheur avec une horloge fiable et son ancrage antérieur puis conserve séparément le nouvel ancrage. ARCHIVE désigne le registre public, POLICY la politique, CHECKPOINT l’attestation signée, WITNESS_PIN l’empreinte de politique obtenue indépendamment, MIN_HEIGHT la hauteur minimale exigée localement. Utilisez un répertoire de travail neuf. [Inscription et signatures des témoins](../HISTORY.md)

```bash
: "${ARCHIVE:?}" "${POLICY:?}" "${CHECKPOINT:?}" "${WITNESS_PIN:?}" "${MIN_HEIGHT:?}"
"$PYTHON" -I -m cryptogenesis.history verify "$ARCHIVE" --policy "$POLICY" --policy-digest "$WITNESS_PIN" \
  --checkpoint "$CHECKPOINT" --minimum-height "$MIN_HEIGHT" --anchor-out newly-verified-anchor.json
```

Lors des vérifications suivantes, ajoutez `--previous` avec l’ancrage protégé précédent. Conservez l’expiration, les versions des fournisseurs et les approbations. Refusez un conflit, un quorum insuffisant, un franchissement du plancher de confiance ou une preuve expirée. Figez les fichiers litigieux et demandez une attestation authentifiée aux autorités inscrites.
