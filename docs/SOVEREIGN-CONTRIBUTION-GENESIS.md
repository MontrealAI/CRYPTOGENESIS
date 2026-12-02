# SOVEREIGN Ω · Contribution 0001

MONTREAL.AI commissions a separate operator to verify aggregates from five public, signed CRYPTOGENESIS histories. This volunteer work order has a zero budget. The replay checks the archived signatures, reconstructs the authorized projection, authenticates an aggregate packet in a detached process and exercises adverse controls. The work is scoped to the committed histories.

## Signed work order

The authenticated commission is in [commission.json](../evidence/contribution-genesis/commission-0001/commission.json). Use its digest from the GitHub recruitment issue as the trust pin. The commission fixes the source revision, historical manifest, query schedule and artifact digests. Its [GoalOS proof job](../evidence/contribution-genesis/commission-0001/proof-job.json) states the acceptance criteria. The source reviewer receives the openings for this public test fixture. The detached worker's workspace contains the anchor, request and packet.

## Independent replay

Run from the repository root on a Linux host administered by the reviewer. Install Python 3.12 or later, OpenSSL 3.5 or later, libsodium, Bubblewrap and libseccomp. Fetch the exact code revision linked from the recruitment issue. The reviewer may choose an additional independent implementation and submit discrepancies.

```sh
bundle=evidence/contribution-genesis/commission-0001
pin=e970ac99d6200604dd3981245467743f317213fac34215f8f35930c98cd6cac6

python3 -m qualification.contribution_genesis.commission audit "$bundle" --commission-sha "$pin"
```

On the recruitment issue, provide the account that will sign the review, the administrative separation for the host and the dedicated public key. Keep the signing key in the reviewer's own custody. When the technical result is acceptable, use a dedicated review key. Replace the account name in the command with the one enrolled in the issue.

```sh
umask 077
openssl genpkey -algorithm ED25519 -out contribution-0001-review-key.pem
openssl pkey -in contribution-0001-review-key.pem -pubout -outform DER | openssl base64 -A
python3 -m qualification.contribution_genesis.commission sign-review "$bundle" \
  --commission-sha "$pin" --reviewer REVIEWER_ACCOUNT \
  --signing-key contribution-0001-review-key.pem --output signed-review.json
```

Publish the signed review and relevant public replay receipts through an artifact link in the issue. Use the issue to report failures, dissent or review limitations. The issuer checks the signed result against the enrolled key and verifies the reviewer's separate administrative control before accepting the Job. Acceptance of the Job and the mock settlement are separate records.

## Français

MONTREAL.AI sollicite un réviseur bénévole qui administre son propre compte, son propre poste et sa propre clé de vérification. La mission vérifie des agrégats calculés sur cinq historiques publics signés. Le budget est de zéro. Le mandat fixe les fichiers d’origine et les plages à vérifier. Exécutez le rejeu et les contrôles défavorables, puis transmettez le résultat signé ou vos observations dans le billet de recrutement. Conservez la clé privée sur votre poste.
