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
python3 -BPS -m omega318.opening_test "$OPEN" "$MANIFEST" --profile "$PROFILE" --checkpoints "$OPEN/checkpoints.json"
python3 -BPS "$HERE/founder_recovery.py" "$CLAIM" "$MANIFEST" --profile "$PROFILE" --checkpoints "$CLAIM/checkpoint.json"
python3 -BPS -m omega318.holds "$DIST" "$MANIFEST" --profile "$PROFILE" --disputes --verify "$DIST/dispute-review.json"
```

Use `inert-comparison-test` for its own records. The selected rules and refusals should match across these examples. Never assume that identical outputs imply real independence. In the opening example, check that the earlier attestation and the subsequent seal remain separate. The Founder exercise distinguishes temporary capacity loss from actual return of eligible seats. A second process under the same administrator is still common control.

Employer `inert-comparison-test` pour les dossiers propres à ce profil. Comparer les règles et les refus sans déduire l’indépendance d’une simple concordance. L’attestation préalable et le sceau d’ouverture sont distincts. L’essai de continuité distingue l’absence temporaire du retour effectif de titulaires admissibles. Deux processus gérés par la même personne restent sous contrôle commun.

## Review limits / Limites

The read-only checks in `requirements.cjs` and `capacity.cjs` report missing preconditions. The supplying verifier remains responsible for authenticating every fact, including the full roster, independence, event, remedy and certified predecessor. A review does not establish eligibility or finality. A blocked decision is not a vacancy. A restored seat supplies no assent to pending business. Test absence of a quorum separately from disagreement, permanent loss, conflict of interest and expiry.

Les contrôles de `requirements.cjs` et de `capacity.cjs` indiquent les conditions manquantes. Le vérificateur doit authentifier les faits, la composition complète, l’indépendance, l’événement, les recours et le prédécesseur certifié. L’examen ne confère ni admissibilité ni finalité. Le blocage d’une décision ne crée pas de vacance. Le rétablissement d’un siège ne vaut pas accord sur les dossiers en cours. Distinguer absence de quorum, désaccord, perte permanente, conflit d’intérêts et expiration.

The selector describes runtime states. First constitution is a transition. Before any native effect, assess the prior instrument separately. In particular, trust in a previously constituted review body does not establish that Governors ever existed. Check the earlier basis and constitution of that review body on their own evidence.

Le sélecteur décrit les états en cours de fonctionnement. La première constitution est une transition. Avant tout effet natif, examiner séparément l’instrument antérieur. L’existence préalable d’un collège d’examen ne prouve pas celle d’un collège de gouverneurs. Vérifier sur pièces le fondement et la constitution du collège concerné.

<a id="review"></a>

## Reviewer availability / Disponibilité des examinateurs

Use the private local input set above. Obtain an authenticated checkpoint separately for each profile and its own origins. Set REVIEW to the corresponding private evidence directory and ANCHOR to the trusted checkpoint file. Use a fresh local installation. These commands exercise only a disposable TEST extension.

Utiliser les entrées privées locales indiquées plus haut. Obtenir séparément un point de contrôle authentifié pour chaque profil et ses propres origines. Affecter à REVIEW le répertoire de preuves et à ANCHOR le fichier de contrôle de confiance. Employer une installation locale neuve. Ces commandes vérifient seulement une extension TEST isolée.

```sh
python3 -BPS -m omega318.reviewer_trial "$REVIEW" "$MANIFEST" --profile "$PROFILE" --checkpoints "$ANCHOR"
```

Inspect the authenticated predecessor, the authority for each appointment and the unchanged threshold. Verify independent control and the applicable remedy. Distinguish lost coverage, ordinary disagreement, approved replacement and the later decision on the merits. If a required proof is missing, preserve the original history and report exactly what remains unresolved. No key recovery or role change follows from viewing the evidence.

Examiner le prédécesseur authentifié, le fondement de chaque nomination et le seuil inchangé. Vérifier l’indépendance des personnes qui exercent le contrôle et le recours applicable. Distinguer la perte de couverture, le désaccord, le remplacement autorisé et la décision ultérieure sur le fond. Si une preuve manque, conserver l’historique et préciser ce qui reste en suspens. La consultation des preuves n’entraîne ni récupération de clé ni changement de rôle.

## Seat shortfall and actual votes / Sièges manquants et votes effectifs

Set SHORT to the private directory for one profile. Use its own independently authenticated checkpoint file as SHORT_ANCHOR. The reader verifies six separate disposable histories. It repeats the retained denials and checks the signed records, candidate order, disjoint panel quorums, notice, claims, balances and actual votes. Keep each profile and history separate.

Définir SHORT comme chemin du dossier privé du profil choisi. Utiliser son propre fichier de contrôle authentifié séparément comme SHORT_ANCHOR. Le lecteur vérifie six historiques jetables distincts. Il reproduit les refus conservés et contrôle les actes signés, l’ordre des candidatures, les quorums des deux groupes distincts, le préavis, les créances, les soldes et les votes effectifs. Garder les profils et les historiques séparés.

```sh
python3 -BPS -m omega318.shortfall_trial "$SHORT" "$MANIFEST" --profile "$PROFILE" --checkpoints "$SHORT_ANCHOR"
```

Use `--generate` in place of `--checkpoints "$SHORT_ANCHOR"` only to create fresh disposable evidence in a new directory. Each run creates new keys and different origins. Authenticate each checkpoint independently before relying on a replay. No external service, existing wallet or real credential is needed.

Pour créer de nouvelles preuves jetables dans un dossier neuf, remplacer `--checkpoints "$SHORT_ANCHOR"` par `--generate`. Chaque exécution crée de nouvelles clés et des origines distinctes. Authentifier chaque point de contrôle indépendamment avant de se fier au résultat. Aucun service externe, portefeuille existant ou moyen d’authentification réel n’est nécessaire.

| History / Historique | Check / Vérification |
| --- | --- |
| `partial` | H11 fills one seat. Three seats are staffed but only two are available. H13 records a return. H14 requires three new votes. The original balance settles at H19. / H11 pourvoit un siège. Trois sièges sont occupés mais deux seulement sont disponibles. H13 consigne un retour. H14 exige trois nouveaux votes. Le solde initial est réglé à H19. |
| `strict` | Four votes are binding from opening. H4 requires both replacements and H5 all four votes. / Quatre votes sont exigés dès l’ouverture. H4 requiert les deux remplacements et H5 les quatre votes. |
| `both` | H10 restores reviewer capacity only. The Governors return separately at H12. H13 requires fresh approval. / H10 rétablit seulement la capacité des réviseurs. Les gouverneurs reviennent séparément à H12. H13 exige une nouvelle autorisation. |
| `permanent` | Two permanent Governor losses remain unresolved. H10 restores one reviewer, H11 records the new review and H12 permits an unrelated owner payment. No Governor reserve plan was enrolled. / Deux vacances permanentes chez les gouverneurs restent sans solution. H10 rétablit un réviseur, H11 consigne le nouvel examen et H12 permet un paiement personnel indépendant. Aucun plan de réserve des gouverneurs n’a été admis. |
| `expiry` | A return at H25 crosses automatic expiry. H26 requires fresh signatures. H28 constitutes Governors. H29 settles the original claim. / Un retour à H25 coïncide avec l’expiration automatique. H26 exige de nouvelles signatures. H28 constitue le collège des gouverneurs. H29 règle la créance initiale. |
| `alternate` | H4 seats the enrolled alternate. Recusal remains effective on that report. H5 uses three eligible votes. No exceptional replacement occurs. / H4 active le suppléant déjà inscrit. La récusation demeure applicable au rapport. H5 compte trois votes admissibles. Aucun remplacement exceptionnel n’a lieu. |

In `report.json`, count the seats still held after permanent losses and ordinary substitution under `structural`. Compare with `threshold`. The difference, if positive in favour of the threshold, is `shortfall`. Only that exact number of eligible vacant seats may be filled. At installation `requested` and `filled` refer to the transition. Other counts describe the resulting roster. `available` excludes applicable conflicts and absences. `validVotes` counts actual affirmative reviewer ballots on that action. Review of authority, appointment and finality each require their own evidence.

Dans `report.json`, `structural` compte les sièges occupés après les pertes permanentes et la suppléance ordinaire. Si le seuil `threshold` dépasse cet effectif, la différence donne `shortfall`. Seul ce nombre exact de sièges vacants admissibles peut être pourvu. À l’installation, `requested` et `filled` décrivent le changement et les autres nombres décrivent le collège obtenu. `available` exclut les conflits et absences applicables. `validVotes` compte les votes favorables effectifs des réviseurs pour cet acte. Le contrôle de l’autorité, la nomination et la finalité exigent chacun leurs propres preuves.

The witness signs a separate record of attempted requests. Some fail before any approval can be prepared. These observations never certify an action. A shared administrator controls all disposable keys. The exercise cannot establish independent people, real losses, actual delivery or production qualification.

Le témoin signe un relevé distinct des demandes tentées. Certaines échouent avant toute préparation d’approbation. Ces observations ne certifient aucun acte. Toutes les clés jetables relèvent de la même administration. Cet essai n’établit ni l’indépendance des personnes, ni des pertes réelles, ni la remise effective des avis, ni une qualification de production.
