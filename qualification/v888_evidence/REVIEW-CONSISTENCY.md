# Evidence consistency · Cohérence des preuves

Offline TEST review only. A clean check retains HOLD and authorization NONE.
No change to the ledger, witness policy, constitutional instrument, custody,
review signature format, or elapsed time required for the field exercise.

## English

Apply the following checks to a read-only copy. Preserve the original
bundle and any refusal. A corrected artifact requires fresh review signatures
and independently authenticated pins. Never alter an observation to fill a gap.

| Source at #357 | Before correction | Required behavior |
|---|---|---|
| [Signed reviews](README.md#supplementary-signed-review--contrôle-complémentaire-des-signatures) and [observations](README.md#continuous-operation-review-supplement) | A correctly signed digest of zero bytes counted as an artifact, report or observation. | Require nonempty files. Reviewers still need to verify the content. |
| [Certified interval boundaries](README.md#continuous-operation-review-supplement) and [block identity](../../cryptogenesis/ledger.py#L245) | A → B → A at three increasing heights passed the interval check. | One block commitment has one height. Repeating B at the same height is valid, even across many intervals. |
| [Checkpoint at entry](FIELD.md#review-the-observed-interval) and [retained height](../../cryptogenesis/history.py#L136) | A checkpoint already verified at height 2 could accompany an opening tip at height 1. | The opening tip must reach at least the checkpoint already in force. A checkpoint checked at entry does not count as a subsequent renewal. |
| [Placement](FIELD.md#plan-privately) and [handover](FIELD.md#review-the-observed-interval) | A placement seat or support report could double as a subsequent handover review. | Require a distinct review for each change, including evidence of former-signer exclusion. |

All fixtures use disposable identities. The binding test substitutes a native
replay result to isolate the evidence checks. The chronology test operates on
synthetic checkpoint records. These tests establish neither real custody nor
a field duration. Compare the original verifier with the corrected verifier
from the directory containing this file. Use Python 3.12 and cryptography 50.0.0.

```sh
set -eu
base=478c8d7c9a52ed2b8c90e88efc44dd41636feff1
scratch=$(mktemp -d)
for f in inventory placement verify_reviews continuity native_window
do
  git show "$base:qualification/v888_evidence/$f.py" > "$scratch/$f.py"
done
cp test_inventory.py test_placement.py test_reviews.py test_continuity.py test_native_window.py "$scratch/"
# The original code should fail seven assertions across five test methods.
if ( cd "$scratch" && python3 -B -m unittest -v test_reviews test_continuity test_native_window test_placement test_inventory )
then
  echo "Unexpected baseline success" >&2
  exit 1
fi
# Verify the expected failure names before interpreting the corrected run.
python3 -B -m unittest -v test_reviews test_continuity test_native_window test_placement test_inventory
```

## Français

Vérifier une copie en lecture seule. Conserver les refus et les originaux.
Toute correction exige de nouvelles signatures et la confirmation indépendante
des empreintes. Ne jamais combler une période sans observation.

- Refuser les pièces, les rapports et les observations de zéro octet.
  Vérifier séparément le contenu de chaque fichier.
- Une même empreinte de bloc conserve sa hauteur. Plusieurs intervalles
  consécutifs peuvent conserver le même bloc à cette hauteur.
- Le sommet observé au départ doit atteindre au moins le dernier point de
  contrôle déjà vérifié. Une vérification au départ ne compte pas dans les
  renouvellements ultérieurs.
- Pour chaque relève, exiger un rapport distinct de ceux du placement
  initial et vérifier l'exclusion de l'ancien signataire.

Exécuter les commandes ci-dessus. Avec les nouveaux tests, la version
d'origine doit échouer à sept assertions réparties entre cinq méthodes.
Les 36 tests ciblés doivent réussir après correction. Ces essais isolent la
cohérence des preuves avec des identités temporaires, des heures simulées et
une reprise native simulée dans le test des liens. Ils ne démontrent ni la
garde indépendante ni les 72 heures de fonctionnement réel. La décision reste
HOLD et aucune mise en service n'est autorisée.

## Integrated receipts · Reçus intégrés

The original gap report processed 20 inconsistent copies of the public #357
[recovery receipt](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/51972909038/artifacts/17921457921).
The unmodified JSON file has SHA-256
`caefad45c502e56d12bbe4262f24bdeb7b15085d8029ea3f1bcb9a8298c8d39e`.
The mutations included one extra atom, a failed wallet restore, a missing
French run, a changed native module and a false finality count. The original
report still withheld authorization. The corrected checker compares stable
outcomes, register and module hashes, both languages, recovery and scope.
A receipt alone cannot establish the origin or truth of these statements.

From the checkout root, set BUNDLE to the verified extracted artifact.
The original receipt must produce the unchanged report. The digest of its
base archive is a separate source identity check.

```sh
set -eu
d=research/genesis_test/constitutional_testnet
export EXPECTED_HEAD=478c8d7c9a52ed2b8c90e88efc44dd41636feff1
(cd "$BUNDLE" && sha256sum -c SHA256SUMS)
test "$(cat "$BUNDLE/commit.txt")" = "$EXPECTED_HEAD"
git archive "$EXPECTED_HEAD" cryptogenesis qualification sovereign_compute | sha256sum
# 521f751b81d0097d168ec8816712aca45b480b3a9190c72e40e6c191c016b60e
python3 -IB "$d/qualification_gaps.py" "$BUNDLE/receipt.json" | cmp - "$BUNDLE/outstanding.json"
python3 -B -m unittest discover -s "$d" -p test_recovery_regression.py -v
```

Le rapport initial acceptait vingt copies incohérentes du reçu de référence
et maintenait la décision HOLD. Les corrections vérifient notamment les
montants au dernier atome, le quorum, les deux langues, les empreintes et
la restauration. Vérifier les empreintes de l’archive et du reçu avant
d’exécuter les commandes. Le résultat du reçu d’origine doit rester identique.
La provenance, la garde et la durée réelle exigent des preuves séparées.
