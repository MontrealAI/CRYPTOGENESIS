# Founder continuity · Continuité du fondateur

**Isolated TEST only.** No live signing, publication, software upgrade or change to any existing history. The procedures use the separate derivative built in the [installation guide](../installation/README.md). The original kits stay intact. Check the private source and every checkpoint against a separately trusted record. Do not reuse any real credential. Each positive example uses its own disposable history.

**Essais locaux uniquement.** Aucune signature réelle, publication, mise à niveau ni modification des historiques existants. Utiliser la version dérivée du [guide d’installation](../installation/README.md). Conserver les trousses originales. Comparer les documents privés et chaque point de contrôle à une référence fiable obtenue séparément. Aucune clé réelle. Chaque exemple positif utilise son propre historique jetable.

## Inspect the evidence / Examiner les preuves

Keep the same private shell and paths as the installation guide. Set MANIFEST to the absolute path of the authenticated source manifest, OPEN to the opening exercise directory, CLAIM to the Founder continuity directory and DIST to the dispute history. Select the actual profile of the record. Each evidence directory has its own checkpoint. The three commands after installation are read-only.

Conserver les chemins du guide d’installation. MANIFEST indique le chemin absolu du manifeste authentifié. OPEN désigne le dossier de l’ouverture, CLAIM celui de la continuité du fondateur et DIST celui de la contestation. Choisir le profil réel de chaque dossier et vérifier son propre point de contrôle. Les trois commandes après installation ne modifient pas les preuves.

```sh
PROFILE=constitutional-test
SITE=$(mktemp -d)
python3 -IBm pip --isolated install --disable-pip-version-check --no-compile --no-index \
  --no-deps --target "$SITE" "$BOX"/build/*.whl
export PYTHONPATH="$SITE"
python3 -BPS -m omega316.opening_test "$OPEN" "$MANIFEST" --profile "$PROFILE" --checkpoints "$OPEN/checkpoints.json"
python3 -BPS "$HERE/founder_recovery.py" "$CLAIM" "$MANIFEST" --profile "$PROFILE" --checkpoints "$CLAIM/checkpoint.json"
python3 -BPS -m omega316.holds "$DIST" "$MANIFEST" --profile "$PROFILE" --disputes --verify "$DIST/dispute-review.json"
```

Use `inert-comparison-test` for its own records. The selected rules and refusals should match across these examples. Never assume that identical outputs imply real independence. In the opening example, check that the earlier attestation and the subsequent seal remain separate. The Founder exercise distinguishes temporary capacity loss from actual return of eligible seats. A second process under the same administrator is still common control.

Employer `inert-comparison-test` pour les dossiers propres à ce profil. Comparer les règles et les refus sans déduire l’indépendance d’une simple concordance. L’attestation préalable et le sceau d’ouverture sont distincts. L’essai de continuité distingue l’absence temporaire du retour effectif de titulaires admissibles. Deux processus gérés par la même personne restent sous contrôle commun.

## Review limits / Limites

The read-only checks in `requirements.cjs` and `capacity.cjs` report missing preconditions. The supplying verifier remains responsible for authenticating every fact, including the full roster, independence, event, remedy and certified predecessor. A review does not establish eligibility or finality. A blocked decision is not a vacancy. A restored seat supplies no assent to pending business. Test absence of a quorum separately from disagreement, permanent loss, conflict of interest and expiry.

Les contrôles de `requirements.cjs` et de `capacity.cjs` indiquent les conditions manquantes. Le vérificateur doit authentifier les faits, la composition complète, l’indépendance, l’événement, les recours et le prédécesseur certifié. L’examen ne confère ni admissibilité ni finalité. Le blocage d’une décision ne crée pas de vacance. Le rétablissement d’un siège ne vaut pas accord sur les dossiers en cours. Distinguer absence de quorum, désaccord, perte permanente, conflit d’intérêts et expiration.

The selector describes runtime states. First constitution is a transition. Before any native effect, assess the prior instrument separately. In particular, trust in a previously constituted review body does not establish that Governors ever existed. Check the earlier basis and constitution of that review body on their own evidence.

Le sélecteur décrit les états en cours de fonctionnement. La première constitution est une transition. Avant tout effet natif, examiner séparément l’instrument antérieur. L’existence préalable d’un collège d’examen ne prouve pas celle d’un collège de gouverneurs. Vérifier sur pièces le fondement et la constitution du collège concerné.
