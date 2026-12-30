# GENESIS CONTROL Ω · Isolated TEST engine

**Experimental, unsigned, valueless.** This extension runs against repository libraries. The native ledger verifies both signature families and the existing validator threshold. It runs an isolated state machine, with separate trust anchors for each exercise. It cannot connect to an operating network, upgrade a wallet, authorize real funds or establish an adopted rule. Keep review material outside Git and outside the public web root.

## Reproduce locally

Use the checked repository root, Node 24, Python 3.12, OpenSSL 3.5 and libsodium. Set MANIFEST to the privately held review manifest next to the four original source files. Authenticate that manifest independently first. The runner checks those four digests and signs the manifest identity into the TEST instrument. This proves binding to the supplied bytes. It gives no opinion on whether the instruments are valid or complete.

```sh
export PYTHONPATH="$PWD"
MODULE=research.operational_sovereignty.engine
ENGINE=research/operational_sovereignty/engine
node --test "$ENGINE/rules.test.cjs"
OUTPUT="$(mktemp -d)"
python3 -BP -m "$MODULE.exercise" run "$OUTPUT/primary" "$MANIFEST" --profile constitutional-test
python3 -BP -m "$MODULE.exercise" run "$OUTPUT/comparison" "$MANIFEST" --profile inert-comparison-test
python3 -BP -m "$MODULE.continuity" "$OUTPUT/expiry" "$MANIFEST"
```

Each command creates a fresh directory. Every run has new disposable signing material in process memory. Only public proof and synthetic records are written. Retain the origin, edition SHA-256, height, tip and profile from each summary through a separate authenticated channel. A local summary and the archive it accompanies share a producer. Do not treat that pairing as an independent checkpoint.

## Replay without a signing key

Set HISTORY, ORIGIN, TIP, EDITION, HEIGHT and PROFILE from the intended archive and trusted checkpoint. Use the exact implementation named in the origin's build record. The first command re-executes the transition function with the native ledger. The second reads the origin, canonical records and both signature families directly with Python and OpenSSL. It independently checks finality, state commitments, payment order, balances, nonces, earned claims and the handoff timeline. It does not reproduce the complete eligibility analysis.

```sh
python3 -BP -m "$MODULE.exercise" verify "$HISTORY" "$MANIFEST" \
  --origin "$ORIGIN" --height "$HEIGHT" --tip "$TIP" --profile "$PROFILE"
python3 -BP "$ENGINE/audit.py" "$HISTORY" --edition "$EDITION" \
  --origin "$ORIGIN" --height "$HEIGHT" --tip "$TIP" --profile "$PROFILE"
```

If a response is lost, obtain the pinned history first. The exercise reconciles an earned claim with its original terms and receipt after replay. Preserve a conflict for independent review. Never create a replacement payment to resolve uncertainty.

## Decision and evidence interfaces

The browser and ledger share rules.js. The browser gives a local explanation only. The Python transition recomputes the actor requirements through decision.cjs against the certified predecessor and applies state-specific checks. The exercise uses named recipients, one order per service, deterministic TEST evidence, a fee-inclusive ceiling, full reservation and current custody. The final eligible appointment carries a readiness assessment and triggers handoff in the same certificate. No additional founder instruction or vote by an unconstituted body is accepted. A subsequent temporary loss exercises return of the original seat holders. The procedural exercise uses the existing chartered evidence machine, simulated UTC days and two predeclared successors. The predecessor checks coverage, notice and ratification again at activation.

| Entry point | Input and result |
| --- | --- |
| OmegaRules.explain | Workflow ID and current facts. Returns bilingual guidance in the selected language, clauses, reasons and HOLD or REVIEW. |
| OmegaRules.exposure | Nonnegative integer strings in atoms. Returns total, remaining and a reason. A positive payment amount is required. |
| OmegaRules.requirements | Bounded action and facts derived from prior state. Returns capacities, requisite roles and full thresholds or a refusal code. |
| OmegaRules.decisionWindow | Ordered certified elapsed times, the original window and the ruling. Returns the first closing height or a reason. This is an isolated calculation. |
| OperatingLedger.proposal | An enumerated action, typed terms and synthetic UTC. Returns an unsigned, one-boundary proposal. |
| OperatingLedger.prepare_block and commit | Revalidate actions at both boundaries. A partial certificate leaves the ledger unchanged. |
| exercise.replay and audit.audit | Verify separately pinned public records without private material. |

An approval is specific to its action, current origin, edition, profile, revision, role, exact predecessor, evidence, epoch and validity. Never sign opaque browser output. Missing or conflicting evidence requires a hold. Examples include NO_AUTHORITY, QUORUM_MISSING, CONFLICT_OF_INTEREST, STALE_DECISION, EXCEEDS_LIMIT and FRESH_DISPOSITION_REQUIRED. The program does not submit decisions to external services.

## Limits

One process controls the fixtures. Identity, eligibility, external events, operational readiness and delivery of notice are test assumptions. The opening accepts a limited same-holder rekey plan. Succession, stewardship, hearings, actual mission assignment, witness replacement, general software changes, program execution outside the bounded procedure and installed network activation remain outside this experiment. A clock calculation alone cannot authorize a contested recovery. Different keys do not establish independent administration. Recorded Founder actions count accepted signature-bearing records including opening, appointments, recovery possession and renewal. Refused attempts are listed separately. These counts exclude actual human preparation and support time. No field usability or production claim follows.

# Guide français · Essai isolé sans valeur

**Expérimental et non signé.** Le moteur exerce une extension du registre dans un environnement local. Il ne se connecte à aucun réseau actif. Chaque exécution crée une origine distincte avec des clés d’essai éphémères. Ne publiez ni le dossier de révision ni les preuves confidentielles.

1. Depuis la racine du dépôt vérifié, utilisez Node 24, Python 3.12, OpenSSL 3.5 et libsodium. Faites authentifier le manifeste séparément. Définissez MANIFEST avec son chemin privé. Placez les quatre sources exactes à côté. Exécutez les commandes de la première section.
2. Conservez séparément l’origine, l’empreinte de l’édition, le profil, la hauteur et le dernier certificat. Gardez l’historique intact. Avec ces valeurs et la version exacte du code, exécutez les deux commandes de relecture. La première recalcule chaque transition. La seconde vérifie directement les signatures, la finalité, les soldes, les créances et le transfert de pouvoirs.
3. Vérifiez les conditions, le bénéficiaire, le montant, les frais, le solde réservé et la garde. Le navigateur explique la décision. Seul le moteur d’essai vérifie l’effet certifié dans cette expérience. HOLD signifie que des conditions manquent. REVIEW autorise seulement l’examen. Ne signez jamais un contenu opaque.
4. En cas de réponse perdue, recherchez la référence d’origine et vérifiez les modalités exactes et le reçu après relecture. Conservez tout désaccord pour examen indépendant. Ne payez pas une seconde fois.
5. La dernière nomination admissible déclenche la transition dans son propre certificat lorsque les preuves de préparation sont réunies. Les créances acquises subsistent. Les paiements suspendus exigent l’autorité applicable au règlement. L’exercice de restauration renouvelle les moyens de secours des cinq comptes, chacun selon sa politique.

Un seul opérateur contrôle les données fictives. L’identité, l’indépendance, les preuves externes et le temps UTC sont simulés. L’exercice couvre uniquement un rétablissement du même titulaire et deux modifications de procédure délimitées. Il ne qualifie ni la succession, ni les litiges, ni la mise en service. Les interventions comptabilisées sont des dossiers signés d’essai. Le travail humain complet et les résultats sur appareils réels restent à mesurer.
