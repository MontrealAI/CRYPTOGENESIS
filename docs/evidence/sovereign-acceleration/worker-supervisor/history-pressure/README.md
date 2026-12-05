# Installed Prague V5 history pressure and interruption control

Two local Linux verifier lanes independently reopened the same public AGIJobManager fixture from genesis. They completed **48 cold replays in 189.508 seconds**, rechecking **2,064 certified heights** and **1,344 application outcomes**. Every completed replay matched all 43 heights, all 28 outcomes and the exact terminal checkpoint. **6,480 fresh Prague children** executed across the completed replays.

The plan interrupted three test supervisors during actual authenticated state reads, at guest launches **9, 66 and 115**. Each interruption terminated its guest and refused verification before writing a completion report. Each following fresh invocation verified the complete fixture. The preflight identified the dependency wheel’s missing public fixture files. The harness explicitly points the installed verifier at the frozen, checksum-checked reference files.

These are repeated cold, keyless checks of one valueless history under common administration. "Cold" means a new verifier process and fresh worker for each exchange. The operating system page cache was available. The reported counts describe repeated verifications. Independent security review, supported-host qualification and sustained operation by independent operators remain open.

[Prospective plan](plan.json) · [Summary and recovery metrics](summary.json) · [Compressed complete cycle records](results.json.gz)

## Reproduce

Verify the published research wheel and follow the frozen-history unpack and installation instructions. For this run, the preview directory contains `venv`, `history` with `opening.json`, `binding.json`, `genesis.json` and all 43 seals, and `reference/qualification/agijobmanager_head_to_head/` with the pinned `freeze.json` and `evidence/geth-prague-execution.json`. The comparison evidence directory contains `TERMINAL.json` and `KEYLESS-REPLAY.json`. [Frozen history and installed replay](../../REPRODUCE.md) · [Published wheel and release research evidence](../../../producer-transcendence/README.md) · [Pinned application comparison](https://github.com/MontrealAI/CRYPTOGENESIS/tree/f4900cee901fb209f21a15240bfb5b0ee905a37c/docs/evidence/civilization-genesis/adapted-comparison)

Use a new directory. Copy the plan, trial script and runner from this directory, and copy the original `supervised_replay.py` from the verified source checkout. Give the prepared launcher execute permission. The same two CPU IDs must be available for a direct reproduction. Each lane requires one spare logical CPU. The qualifier verifies the frozen reports and exact terminal before writing completion evidence.

```sh
sha256sum -c SHA256SUMS
lab=$(mktemp -d)
cp plan.json run-pressure.py supervisor_history_trial.py run-one "$lab/"
cp "$SOURCE/qualification/agijobmanager_head_to_head/acceleration/supervised_replay.py" "$lab/"
chmod 700 "$lab/run-one"
export SOVEREIGN_PREVIEW_DIR="$PREVIEW" SOVEREIGN_R20_EVIDENCE="$EVIDENCE"
export SOVEREIGN_LIBCRYPTO="$LIBCRYPTO"
printf '%s  %s\n' a4e00ad0bb09d820ba5c41672567e965d4ca03153f7842751ef243355a569805 "$LIBCRYPTO" | sha256sum -c
python "$lab/run-pressure.py" > "$lab/cycles.jsonl"
```

## Résumé français

Deux processus de vérification Linux ont achevé **48 rejeux sans clé en 189,508 s**, pour **2 064 vérifications de hauteurs certifiées** et **1 344 contrôles de résultats applicatifs**. Les trois arrêts contrôlés ont terminé le processus enfant et refusé de produire un rapport de succès. Le rejeu intégral suivant a réussi dans les trois cas. Il s’agit d’essais répétés sur un seul historique et un hôte sous administration commune. La revue de sécurité indépendante et la mise en service prolongée par des opérateurs indépendants restent requises.
