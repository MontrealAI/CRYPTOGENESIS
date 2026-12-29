# A lost acknowledgment in the developer TEST lab

This optional experiment uses one disposable wallet and one serialized loopback service. It leaves the original RC9 wheel, signed R3.11 rehearsal, historical clients and contract sources unchanged. No public endpoint, live key, new authorization or fee change is involved.

An Osaka Cast client stopped waiting even though its call was included. The six retained seals proved that transaction had settled. In a separate fresh campaign, the wallet returned an unknown delivery and the stock adapter expected a gateway report. It stopped at the opening height. Those are different outcomes. A missing response is never a sufficient reason to sign or pay again.

## Reproduce on Linux x86-64

Start with the tools, pinned dependencies and Chromium from the [existing developer journey](../../qualification/prague/developer/README.md). Authenticate the entire enclosing revision, including this directory. Use an absolute, unused scratch path and a clean checkout.

```bash
bash research/prague_admission/stage.sh "$REVIEWED_COMMIT" "$SCRATCH"
cd "$SCRATCH"
export PYTHONPATH="$SCRATCH"
python -B research/prague_admission/test_admission.py
bash qualification/prague/developer/qualify.sh --osaka
```

The last command prints the temporary evidence location. It installs locked development dependencies in the private clone. Preserve the printed evidence separately. On the same machine compare the source, approved intent, native seals, local receipt proofs, Anvil output and client records. For a second reader, authenticate the final head digest separately through a trusted channel. The local digest alone establishes no outside trust.

```bash
python -B research/prague_admission/confirm.py "$EVIDENCE/native" "$TRUSTED_HEAD_SHA256"
```

The reader requires the local locked JavaScript build artifacts for the unchanged transaction plan. Success means seven distinct native IDs match the seven ordered intent records, certificates and state proofs. It establishes no live service or independent administration.

## Scope and stopping rule

The test withholds a successful admission response. It also exercises the existing browser RPC retry. Before any native POST the adapter stores the ID, chain, actor, nonce and previous head in a create-only public marker. If the answer is lost, it reads the same ID through the same local gateway. Finite observation protects the test from hanging. A matching queue report is only evidence of admission. The stock native plan, receipt, signature and state checks still apply.

A client can repeat a matching RPC. A gateway lookup cannot resubmit an operation. Do not operate another signer, rerun a business request or make a new payment from an incomplete record. Stop on a missing marker, unknown admission, changed chain, mismatched response or incomplete proof. Preserve the original directory for read-only reconciliation. The adapter refuses to attach to an existing attempt directory. This experiment supplies neither cross-host exclusion nor recovery of a destroyed private queue.

## Français

Essai local et facultatif. Après une réponse perdue, le lecteur recherche le même identifiant, sans renvoyer l’enveloppe native. La mise en file ne prouve aucun règlement. Conserver le dossier initial en cas de doute. Seuls les reçus et l’historique vérifiés permettent de confirmer le résultat. Aucune ouverture publique ni autorisation de signer.

Response loss and the number of lookup attempts are local observations. The native ledger independently establishes which IDs settled. Authenticate the observation record separately before relying on transport claims. Preserve both failed and completed trials.
