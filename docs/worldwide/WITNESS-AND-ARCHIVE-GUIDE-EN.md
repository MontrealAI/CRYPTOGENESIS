# Witnesses, observers and public archives

<a id="observer"></a>

## Run a keyless observer

Enroll a dedicated read-only observer certificate with the native peer topology. “Keyless” describes ledger signing: the observer still needs its own mTLS transport credential. Keep validator and witness wallets inaccessible. The systemd watcher reads public seals and writes a health receipt. Get the expected CA, topology, genesis and current head through independent trusted channels. Bootstrap an empty observer at trusted genesis or seed its public seals through an independently verified later checkpoint. [Installation, permissions and monitoring](../UBUNTU-TESTNET-SERVICES.md)

<a id="history"></a>

## Verify historical ownership and settlement

The release verification block downloaded and authenticated the four-validator ZIP. Retain the chain ID, witness policy digest and historical audit time from the separate returning-validator job record. HISTORY_CHAIN, HISTORY_POLICY and HISTORY_TIME are these three exact values. Use the signed ledger and independently verifiable receipt for the specific account, asset, Job or transaction being claimed. A terminal balance alone cannot identify a particular payment. [Returning-validator log](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47042889153/job/144045186944) · [Seven-validator counterpart](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47042889153/job/144050112851)

```bash
: "${HISTORY_CHAIN:?}" "${HISTORY_POLICY:?}" "${HISTORY_TIME:?}"
"$PYTHON" -I -m zipfile -e "$ASSETS/cross-host-4.zip" "$PWD/history-4"
"$PYTHON" -I -m qualification.hosted_replay "$PWD/history-4" \
  --chain-id "$HISTORY_CHAIN" --policy-digest "$HISTORY_POLICY" --at-unix "$HISTORY_TIME"
```

RC.5 historical replay returns verified, height 3, seven signed role receipts and balances 72 and 28. Its equivalent seven-validator archive has ten signed role receipts. The historical time is suitable for retrospective audit. A joining node needs a fresh authorized checkpoint. Copies of an archive and pins under one administrator supply reproducibility but leave common administrative risk. [Historical verifier](../HOSTED-CEREMONY-REPLAY.md)

<a id="witness"></a>

## Authorize and retain a checkpoint

An authorized witness reviews the exact enrolled policy and independently chooses the terminal tip. It replays the archive before signing the agreed statement covering chain, height, tip, state and validity interval. The collector assembles the matching public fragments. Each consumer checks freshness against trusted current time and a previously protected anchor, then retains the new anchor separately. For an enrolled history verifier, ARCHIVE is the public ledger, POLICY its policy file, CHECKPOINT its signed witness bundle, WITNESS_PIN the independently authenticated policy digest, and MIN_HEIGHT the locally required minimum. Run in a fresh working directory. [Witness enrollment and signing ceremony](../HISTORY.md)

```bash
: "${ARCHIVE:?}" "${POLICY:?}" "${CHECKPOINT:?}" "${WITNESS_PIN:?}" "${MIN_HEIGHT:?}"
"$PYTHON" -I -m cryptogenesis.history verify "$ARCHIVE" --policy "$POLICY" --policy-digest "$WITNESS_PIN" \
  --checkpoint "$CHECKPOINT" --minimum-height "$MIN_HEIGHT" --anchor-out newly-verified-anchor.json
```

On subsequent runs add `--previous` with the protected previous anchor. Preserve the issued expiry, provider versions and witness approvals. Reject conflicts, missing quorum, a lower trusted floor or expired evidence. Freeze the disputed files and request an authenticated checkpoint from the enrolled authorities.
