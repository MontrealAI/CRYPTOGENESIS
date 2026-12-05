# Verify the evidence-linked testnet queue

The queue rehearsal joined public historical meter scheduling, HARNESS evidence reuse and native Job settlement. Four local validators certified 14 blocks. The accepted submissions earned 22 TEST, and a deliberately altered submission was rejected and its 12 TEST were refunded. The verifier rechecks five refusal controls and reconciles every fee, payment and refund. Conventional exact memoization reached the same decisions. The rehearsal used valueless TEST and shared administrative control.

Run the verifier from the repository root with Python 3.12 or later and the [native compute dependencies](../sovereign_compute/requirements.txt). Obtain the retained `run01` directory from the evidence package and confirm its chain ID, height, tip and state root through a separate trusted channel. Save the confirmed values as `recipient-checkpoint.json`. Fetch and extract the [source-bound HARNESS 0.3.0 release](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/releases/tag/alpha-genesis-harness-v0.3.0-rc-0c429307fc75) and check its download before use.

```sh
python3 -m pip install -r sovereign_compute/requirements.txt
printf '%s  %s\n' \
  f374a40ae311d79de8eb3309541bd0a1f123856629cfa62903b448b813adbe44 \
  "$harness_zip" | sha256sum -c -
python3 -m zipfile -e "$harness_zip" "$harness_destination"
python3 -B -m qualification.engine_queue verify \
  /path/to/run01 "$harness_destination/ALPHA_GENESIS_HARNESS_0.3.0" \
  --pins /path/to/recipient-checkpoint.json
```

A successful replay reports `PASS_CONTROLLED_PUBLIC_VALUELESS_QUEUE`. The driver SHA-256 for the retained producer is `b36c4847a6fe06147a6ac1de4ca673ebf77ee46b728bf36d76800198033484d4`. The verifier requires each of the five original refusal cases once and reconstructs its exact signed intent from its certified checkpoint. The archive retains the recorded measurements, certifications and negative controls in addition to the expected checkpoint.

To execute a new testnet rehearsal on a supported local Linux host, set the module import path for its worker subprocesses and use a fresh output path. This operation creates four disposable local mTLS validators and produces a different checkpoint with its own resource measurements.

```sh
PYTHONPATH="$PWD" python3 -B -m qualification.engine_queue live \
  /path/to/fresh-campaign "$harness_destination/ALPHA_GENESIS_HARNESS_0.3.0"
```

## Vérifier la file de travaux du réseau d’essai

Le scénario combine des relevés historiques publics, le réemploi de preuve avec HARNESS et le règlement de mandats natifs. Deux résultats vérifiés ont obtenu 22 TEST. Le résultat altéré a été rejeté et ses 12 TEST ont été remboursés. Une méthode classique de mise en cache exacte obtient les mêmes décisions. Les participants relevaient d’une administration commune et les unités TEST étaient sans valeur.

Obtenez le répertoire `run01` et vérifiez les engagements du point de contrôle par un canal de confiance distinct. Téléchargez l’archive HARNESS 0.3.0, comparez son empreinte SHA-256 puis extrayez-la. À la racine du dépôt, exécutez la commande `verify` ci-dessus. Le rejeu reconstitue les 14 blocs ainsi que les frais, les paiements et le remboursement. Il exige exactement un exemplaire de chacun des cinq refus prévus et reconstitue son intention signée à partir du point de contrôle certifié.
