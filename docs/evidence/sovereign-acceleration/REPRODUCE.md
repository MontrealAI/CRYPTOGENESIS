# Reproduce the acceleration experiment

Use a new output directory on Linux with Python 3.12, OpenSSL 3.5 or newer and the repository's Prague dependencies. The worker probe also uses Linux pidfds and seccomp. The archived tests used OpenSSL 3.5.9. Use the existing frozen reference history and check the original manifest first. Verify the newly published evidence with `sha256sum -c SHA256SUMS` in this evidence directory. [Original public archives and manifest](https://github.com/MontrealAI/CRYPTOGENESIS/tree/f4900cee901fb209f21a15240bfb5b0ee905a37c/docs/evidence/civilization-genesis/adapted-comparison)

Set `CANDIDATE` to your new checkout of this research commit, and `BASELINE` to a checkout of `f4900cee901fb209f21a15240bfb5b0ee905a37c`. Both contain the frozen application driver and Geth reference. Extract the three `native-h*.tar.gz` archives into the same new directory. Set `PUBLIC` to the directory containing `genesis.json` and `seals`, `EVIDENCE` to the directory with the original checkpoint and readback JSON files, and `OUT` to your new output directory. Set `LIBCRYPTO` to the absolute path of the reviewed OpenSSL libcrypto on the test system.

```bash
python -m pip install -e "$BASELINE[prague]" eth-abi==5.2.0
I="$CANDIDATE/qualification/agijobmanager_head_to_head/acceleration"
export PYTHONNOUSERSITE=1

replay_frozen() {
  source_root="$1"
  result_file="$2"
  shift 2
  PYTHONPATH="$source_root" python "$I/profile_replay.py" \
    --history "$PUBLIC" \
    --opening "$EVIDENCE/opening.json" \
    --opening-sha256 ed749120fc4d4752df7fe20ce7530a9a8e17b4f2cca194095a92b4758474ddd1 \
    --binding "$EVIDENCE/binding.json" \
    --binding-sha256 d52e80c5ea94f7f8b5680f5ac0511bac752c4e1be993e2db5de18abae2e4437c \
    --terminal "$EVIDENCE/TERMINAL.json" \
    --terminal-sha256 87fa003f7794a862ca1ca66bc0ff43c734a6e10873cc1e187df8b7ea41b63cee \
    --reference "$EVIDENCE/KEYLESS-REPLAY.json" \
    --reference-sha256 df892791c6e06e3a44f02d51f2994b0248e86a0b325e2cc316a32056d6b01c36 \
    --output "$result_file" "$@"
}

replay_frozen "$BASELINE" "$OUT/stock.json"
replay_frozen "$BASELINE" "$OUT/evp.json" --libcrypto "$LIBCRYPTO"
replay_frozen "$CANDIDATE" "$OUT/previews-evp.json" --libcrypto "$LIBCRYPTO"
replay_frozen "$BASELINE" "$OUT/preloaded-only.json" --preloaded-worker
replay_frozen "$CANDIDATE" "$OUT/combined.json" --libcrypto "$LIBCRYPTO" --preloaded-worker

PYTHONPATH="$CANDIDATE" python "$I/transfer_control.py" "$OUT/fresh-transfers" --libcrypto "$LIBCRYPTO"
PYTHONPATH="$CANDIDATE" python "$I/state_control.py" "$OUT/fresh-contract"
PYTHONPATH="$CANDIDATE" python "$I/prague_forkserver_probe.py" \
  --public "$PUBLIC" --libcrypto "$LIBCRYPTO" --output "$OUT/worker-h16.json"
(cd "$CANDIDATE" && python -m unittest -v tests.test_sovereign_completion tests.test_survivor_retirement)
```

The h16 probe reads `opening.json` inside `PUBLIC`; copy the pinned original there if you extracted it separately. The initial profiler files in [reference-instruments](reference-instruments) preserve the code used for the first timing arms. For a fresh wheel test, build from the research source, install to an empty environment with the versions in [installed-requirements.txt](installed-requirements.txt), and run `restore_replay.py` with the argument paths below. The local wheel in the report was built from the frozen baseline plus the four preview source and test files in [the patch](ROUTES-PREVIEW-REUSE.patch). Match source payloads and installed runtime paths before comparing results.

```bash
python "$I/restore_replay.py" \
  --history "$PUBLIC" --terminal "$EVIDENCE/TERMINAL.json" \
  --terminal-sha256 87fa003f7794a862ca1ca66bc0ff43c734a6e10873cc1e187df8b7ea41b63cee \
  --libcrypto "$LIBCRYPTO" --destination "$OUT/observer" --output "$OUT/restore.json"
```

The frozen replay verifier imports the R20 driver to check its independently pinned workload. If the installed wheel lacks the frozen JSON files, put `native_lifecycle.py`, `freeze.json` and `evidence/geth-prague-execution.json` in an otherwise empty `qualification/agijobmanager_head_to_head` directory on `PYTHONPATH`. Keep the runtime modules in the wheel. The observer path must be new.

## Reproduction en français

Utilisez une installation Linux avec Python 3.12, OpenSSL 3.5 ou ultérieur et les dépendances Prague du dépôt. Le mécanisme expérimental utilise aussi les descripteurs de processus Linux et seccomp. Vérifiez les sommes de contrôle et extrayez les trois archives de certificats dans le même nouveau dossier. Le dossier `PUBLIC` doit contenir `genesis.json` et `seals`. Les valeurs `EVIDENCE`, `OUT` et `LIBCRYPTO` désignent les données historiques, un dossier de sortie neuf et la bibliothèque OpenSSL vérifiée.

Exécutez les commandes ci-dessus pour comparer le rejeu d’origine, EVP, la réduction d’un aperçu de proposition et la préparation d’un nouveau processus par appel. Les résultats doivent correspondre au relevé économique original et au même point de contrôle final. Les deux essais supplémentaires créent un nouveau réseau jetable et vérifient les transferts, la migration du stockage, les frais et les refus. Le dernier exemple vérifie la restauration dans une base neuve et sa réouverture. Effectuez les essais de performance sans charge concurrente pour obtenir vos propres mesures comparables.
