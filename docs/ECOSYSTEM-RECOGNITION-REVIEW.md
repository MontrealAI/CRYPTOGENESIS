# Reconcile a proposed recognition schedule · Rapprocher un projet de reconnaissance

[English](#english) · [Français](#français)

## English

This offline operator tool checks a proposed discretionary Ecosystem recognition schedule and an optional individual request against independently retained commitments. It leaves financial authority with the enrolled reserve parties. The result says `settlement_authorized: false`.

The reviewers resolve actual past relationships, overlapping identities, eligibility, ownership, custody, obligations, valuation, funding and approvals first. Use a stable random private beneficiary reference for the same person across all cohorts. A beneficiary may have several documented relationships in the schedule and one reviewed award. Identify the actual basis of that award. Distinguish direct customers, secondary holders, members, contributors and partners through the underlying records. Resolve related parties and existing enforceable commitments in protected records. The methodology and approved amounts belong to the applicable instrument and professional decision.

The independently retained policy identifies the exact program, SOV chain, Ecosystem mandate, terms, review commitments and separate principal and fee-inclusive limits. If partner awards are included, retain a distinct reviewed partner limit. The schedule covers all proposed and retained settled entitlements within the approved scope. Preserve the original status and certified settlement references. Keep one current authenticated schedule, reconcile authorized actions and serialize settlement through the existing reserve governance gates. Versioned books and external certified history establish currency of the record and retirement of earlier scopes.

```sh
python scripts/check_ecosystem_recognition.py "$POLICY" "$SCHEDULE" \
  --policy-pin "$INDEPENDENT_POLICY_PIN" --schedule-pin "$INDEPENDENT_SCHEDULE_PIN"

python scripts/check_ecosystem_recognition.py "$POLICY" "$SCHEDULE" \
  --policy-pin "$INDEPENDENT_POLICY_PIN" --schedule-pin "$INDEPENDENT_SCHEDULE_PIN" --request "$PRIVATE_REQUEST"
```

The [disposable qualification records](../tests/test_ecosystem_recognition.py) show the exact data shape. Bind `receiver_control` to independently verified control of the reviewed receiving account and authentication of the submitter. An operator comparing the request to the schedule still authenticates the original artifacts and any certified settlement through the protected workflow. For a future participant-facing flow, obtain the approved eligibility and privacy terms, claimant authentication, access and recovery design, live settlement scope and rollout approval first. A genuine original entitlement belongs to its independently reviewed original instrument and effective time.

## Français

Ce contrôle hors ligne rapproche un projet de reconnaissance de l’écosystème et, le cas échéant, une demande individuelle. Le résultat contient `settlement_authorized: false`. Les autorisations et le règlement restent sous la responsabilité des parties habilitées.

L’examinateur vérifie les relations historiques, les droits, les conflits, l’évaluation, le financement et l’autorisation. Utiliser un identifiant privé et aléatoire stable par bénéficiaire, même en présence de plusieurs relations. Inscrire un seul droit examiné par bénéficiaire et consigner le motif réel. L’approbation doit préciser les plafonds du principal et du débit, frais compris, ainsi que le plafond distinct des attributions aux partenaires lorsque ces attributions sont permises.

Les commandes ci-dessus s’appliquent aux mêmes dossiers. Le dépositaire rapproche le compte destinataire authentifié, les droits autorisés et le règlement certifié à partir de l’historique vérifié. La procédure de réclamation au public dépend des conditions adoptées, de la protection des renseignements, de la validation du règlement en production et de l’autorisation propre au programme.
