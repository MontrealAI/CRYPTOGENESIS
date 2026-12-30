# GENESIS CONTROL Ω • Isolated TEST rules

**Unsigned review. Local experiments only.** This engine extends the existing native TEST ledger for a separate set of disposable origins. No public operating service, signer connection, live transfer, production authority or installed predecessor upgrade is available. Keep the review texts, local browser and trial records private.

## Run on a clean checkout

Use Python 3.12, Node 24, OpenSSL 3.5 and libsodium. Set MANIFEST to the independently authenticated source commitment file of the proposed review together with its four documents. A successful run checks the bytes of the manifest and texts. It does not approve their contents. Never use existing wallets or private operating material.

```sh
export PYTHONPATH="$PWD"
MODULE=research.operational_sovereignty.engine
ENGINE=research/operational_sovereignty/engine
node --test "$ENGINE"/*.test.cjs
OUTPUT="$(mktemp -d)"
python3 -BP -m "$MODULE.exercise" run "$OUTPUT/primary" "$MANIFEST" --profile constitutional-test
python3 -BP -m "$MODULE.exercise" run "$OUTPUT/comparison" "$MANIFEST" --profile inert-comparison-test
python3 -BP -m "$MODULE.continuity" "$OUTPUT/expiry" "$MANIFEST"
```

Each exercise produces a distinct origin. It uses only throwaway credentials and public verification records. Every committed action includes a separately checked quorum of validators. One local administrator controls the fixture actors. Seats, independent findings, actual notice delivery, identity and service evidence are test assumptions. Elapsed notice is simulated. Heights, seat counts, amounts and deadlines in these examples are fixture parameters.

## Read without signing

Authenticate ORIGIN, HEIGHT, TIP, EDITION and PROFILE outside the supplied archive. Select the matching HISTORY directory. A summary on the same device as the evidence is not a separate trust anchor. Use the exact module bytes and native libraries recorded by the origin.

```sh
python3 -BP -m "$MODULE.exercise" verify "$HISTORY" "$MANIFEST" \
  --origin "$ORIGIN" --height "$HEIGHT" --tip "$TIP" --profile "$PROFILE"
python3 -BP "$ENGINE/audit.py" "$HISTORY" --edition "$EDITION" \
  --origin "$ORIGIN" --height "$HEIGHT" --tip "$TIP" --profile "$PROFILE"
```

The first command re-executes the full validation logic against each certified predecessor. The second independently checks signatures, balances, fee and claim positions, custody, selected approval requirements, handoff, revision numbers and state roots with OpenSSL. It does not adjudicate the eligibility of real people or reimplement every rule. Retain the explicit finality and origin pins. A longer history alone cannot resolve a conflict. For older exercises retain their original checkout, release and source identity.

### Lost response

Pass a separately authenticated JSON checkpoint containing origin, edition, profile, height and tip. The expected JSON must have exactly claim, effect, recipient, amount and fee. Both numeric fields are integers in atoms. For the first split payment enter the original terms, as shown below.

```json
{"claim":"bridge","effect":"bridge:1","recipient":"provider","amount":40,"fee":4}
```

```sh
python3 -BP -m "$MODULE.receipt" "$HISTORY" "$MANIFEST" checkpoint.json expected.json
```

Supply additional checkpoints with repeated `--compare path.json`. An unavailable result returns UNRESOLVED. Changed terms or inconsistent checkpoints return HOLD. Either condition exits 3. Only matched effects return VERIFIED_AT_PIN with the original receipt and the current remaining obligation at that checkpoint. No result authorizes resubmission. Verify the latest available checkpoint before interpreting a balance.

## Decision model

The browser and native verifier both use rules.js. The verifier derives the context from ledger state and reconstructs the proposal at execution. The [prerequisite helper](PREREQUISITES.md) is advisory and cannot authorize a transaction.

- A funded mandate sets bounds. A separate issuance or renewal needs its own approvals. A prior strategic assent can replace only the matching strategic component on unchanged terms. It cannot replace custody, institutional votes or independent examination.
- A certified service creates a queue entry and one reservation. Every installment has a distinct stable reference. The debt survives loss, handoff and expiry. A new approval can authorize a remaining installment without duplicating the first.
- When previously constituted seats are temporarily unavailable, an expressly preserved ministerial settlement can use its valid prior approval. New institutional decisions and dependent payments wait. Independent owner activity continues. Return of the original seats needs proof and cannot reuse an obsolete transaction.
- The procedure interpreter accepts proposal-supplied bounded verification programs. It checks strict narrowing of the admission set across all 65,025 nonempty report pairs with full reports still admissible. The predecessor alone evaluates each pending proposal. Two activations precede a third ratification. The third is not activated. The demonstrated route cannot replace the underlying interpreter or adopt arbitrary constitutions.
- Signed actor records count opening, decisions, votes, owner actions, custody, recovery possession and renewal. Distinct actors at a boundary may have very different real costs. A zero routine Founder count does not measure preparation, consent, attendance, assistance or follow-up by humans.

### Remaining limits

Only narrow named-recipient instructions, a two-step installment example and independent same-holder rekey are exercised. A synthetic service identifier cannot establish real delivery. The test does not prove permanent vacancy replacement, full succession, disputed adjudication, real notice, a protected human petition, a live machine handoff, separate custody or the equivalence of a production release. Ongoing field and legal decisions remain outside the experiment.

## Guide français

**Proposition non signée. Essais locaux sans valeur.** Utilisez les versions et les commandes ci-dessus depuis la racine du dépôt. Conservez MANIFEST et ses quatre sources dans un répertoire privé. Chaque exercice crée une origine distincte avec des clés éphémères. L’ancien logiciel reste inchangé.

1. Vérifiez séparément l’origine, l’édition, la hauteur, la dernière empreinte et le profil. Rejouez les décisions avec le moteur natif. La seconde commande vérifie les signatures, les soldes et les versements par une voie distincte. Un seul administrateur contrôle ces acteurs fictifs.
2. Un budget ne permet aucun débit. La délivrance et le renouvellement exigent les consentements applicables. Seul un accord antérieur encore valable et strictement identique couvre sa propre composante. La garde et les approbations indépendantes demeurent nécessaires.
3. En cas de réponse perdue, utilisez la commande receipt avec le point de contrôle authentifié et les modalités initiales. L’exemple verse 40 atomes plus 4 de frais. Il reste 60 de principal et 5 de marge pour les frais. Le second versement requiert l’autorité alors compétente. Ne renvoyez jamais une demande pour résoudre une incertitude.
4. UNRESOLVED signifie que le résultat reste inconnu à cette hauteur. HOLD exige de préserver les preuves et de faire examiner le désaccord. VERIFIED_AT_PIN indique un reçu vérifié au point choisi. Aucun résultat n’accorde de permission.
5. Une perte temporaire de quorum bloque les actes dépendants. Seule une application antérieure expressément préservée et toujours valable peut se poursuivre dans le cadre prévu. Les pouvoirs retirés ne renaissent pas.
6. Deux changements de procédure sont certifiés avant une troisième ratification sans activation. Les programmes de contrôle sont proposés au fil de l’exercice. Le prédécesseur gouverne chaque décision. Les votes réels, l’indépendance, les coûts humains, les appareils physiques et la mise en service restent à vérifier.
