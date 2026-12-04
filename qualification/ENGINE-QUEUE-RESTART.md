# Restart the evidence review queue

This qualification stores review and publication state in a private SQLite journal. It interrupts a real HARNESS review worker after three valueless Jobs are funded. A fresh worker completes the review. The controller separately certifies native settlement and refund. The journal verifies the terminal certificate as a read-only observer. The four local mTLS validators remain active during the worker restart.

## Run a fresh local qualification

From the repository root on Linux, use Python 3.12 or later and the [native compute dependencies](../sovereign_compute/requirements.txt). Set `harness_zip` to the downloaded [HARNESS 0.3.0 archive](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/releases/tag/alpha-genesis-harness-v0.3.0-rc-0c429307fc75). The pinned package identifies Flywheel source `0c429307fc75788a26cfe646ea9a5d1d146b2377`.

```sh
python3 -m pip install -r sovereign_compute/requirements.txt
printf '%s  %s\n' \
  f374a40ae311d79de8eb3309541bd0a1f123856629cfa62903b448b813adbe44 \
  "$harness_zip" | sha256sum -c -
trial_dir=$(mktemp -d)
python3 -m zipfile -e "$harness_zip" "$trial_dir/harness"
PYTHONPATH="$PWD" R09_PUBLIC_HARNESS_ARCHIVE="$harness_zip" \
  python3 -B -m qualification.engine_queue_restart run "$trial_dir/native" \
  "$trial_dir/harness/ALPHA_GENESIS_HARNESS_0.3.0"
```

`LIVE-INTERRUPTION.json` records the killed process and the journal states. `LIVE-NATIVE-RESULT.json` records the certified 14-block history, 22 TEST paid, 12 TEST refunded and zero escrow. `LIVE-READONLY-OBSERVATION.json` records reconciliation. Fresh runs have different checkpoints. This rehearsal uses public historical meter inputs, synthetic workloads and common administration. Full-network recovery, independent production operation and commercial profitability require separate evidence.

## Reproduce from a retained archive

Obtain the funded and terminal checkpoint pins through a trusted channel. Set `history` to the native archive from this restart qualification, `funded_pins` and `terminal_pins` to the confirmed pins, and `review_dir` to a new private directory. The earlier R08 archive uses the driver and procedure in its [queue verification guide](ENGINE-QUEUE.md).

```sh
python3 -B -m qualification.engine_queue_journal "$review_dir" intake "$history" "$funded_pins"
python3 -B -m qualification.engine_queue_journal "$review_dir" work "$history" "$harness_zip"
python3 -B -m qualification.engine_queue_journal "$review_dir" publish "$review_dir/advisory.json"
python3 -B -m qualification.engine_queue_journal "$review_dir" reconcile "$history" "$terminal_pins" "$harness_zip"
python3 -B -m qualification.engine_queue_journal "$review_dir" status
```

Repeating `work` recovers the committed advisory while the input identity matches. Repeating `publish` accepts identical output bytes. `status` reports the terminal checkpoint after certificate verification. The native role signatures authorize the economic actions.

## Rejouer la reprise de la file de travaux

Sur Linux, vérifiez l’empreinte SHA-256 de HARNESS 0.3.0 et lancez la commande `run` ci-dessus. Le réseau local conserve les fonds pendant l’interruption du processus de vérification. Après le redémarrage, les rôles natifs distincts autorisent les règlements de 22 TEST et le remboursement de 12 TEST. Le journal observe la preuve du règlement.

Pour rejouer une archive retenue, obtenez les engagements des deux points de contrôle par un canal de confiance distinct. Les commandes `intake`, `work` et `publish` reconstituent l’avis. La commande `reconcile` vérifie l’historique natif certifié et `status` permet de contrôler le résultat. Les unités TEST sont sans valeur et l’essai relève d’une administration commune.
