# Disaster recovery

<a id="recovery"></a>

## Back up and restore public history

Use the authenticated operator kit and its paired wheel. GENESIS is the approved native genesis file, SEALS the directory of public certified rounds, PIN_FILE the separately retained public head with chain ID, height and tip, ARCHIVE_ROOT the chosen public backup location, and RESTORE_PARENT a writable recovery workspace. Native public seal archives and the witnessed JSONL ledger format have distinct verifiers. Confirm this site uses the native seal profile.

```bash
: "${GENESIS:?}" "${SEALS:?}" "${PIN_FILE:?}" "${ARCHIVE_ROOT:?}" "${RESTORE_PARENT:?}"
test -d "$RESTORE_PARENT"
test ! -e "$RESTORE_PARENT/observer"
"$PYTHON" -IB "$KIT/qualification/testnet_history_ops.py" health --genesis "$GENESIS" --seals "$SEALS" --pin "$PIN_FILE"
"$PYTHON" -IB "$KIT/qualification/testnet_history_ops.py" backup --genesis "$GENESIS" --seals "$SEALS" \
  --pin "$PIN_FILE" --archive-root "$ARCHIVE_ROOT"
"$PYTHON" -IB "$KIT/qualification/testnet_history_ops.py" recover --archive-root "$ARCHIVE_ROOT" \
  --pin "$PIN_FILE" --observer "$RESTORE_PARENT/observer"
```

Confirm the recovered chain ID, certified height, tip and state root against the retained checkpoint and independent observer. Copy the public backup off-site, then restore it on another authorized system into a new destination; record actual RPO (maximum evidence lost), RTO (elapsed recovery time) and operator cost. A hard link or snapshot on the same disk shares its loss risk. Never restore a signer from the public backup. Keep private recovery material with its enrolled custodian.

<a id="incident"></a>

## Contain, recover and upgrade

1. Preserve the signed inputs, last independently accepted head, observation time, precise command and open financial obligations. Hash the public incident evidence. Send restricted details through enrolled channels.
2. If the observer reports conflicting certified successors, stop admission and quarantine the conflicting proofs. If signer continuity is uncertain, fence that signer before starting any replacement. Notify the incident lead and independent witnesses.
3. Rebuild a keyless observer from off-site public evidence, compare its retained head, then verify the open obligations and exactly-once outcomes. Require an independent custodian’s confirmation and an authorized decision to resume.
4. For an upgrade, verify and stage the separately signed new source in a separate root. Back up the public history, rehearse rollback of software and compatibility with finalized state, and retain a recovery point. Restore software only when it understands current certified state. Where a governed transition has activated, recover forward under its rules. Never rewind a signer or an epoch transition. [Governed recovery](../NATIVE-PROTOCOL-CONTINUITY.md) · [Validator replacement](../VALIDATOR-REPLACEMENT.md)
