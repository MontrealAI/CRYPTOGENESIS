# Witnesses, observers and public archives

<a id="observer"></a>

## Run a keyless observer

Enroll a dedicated read-only observer certificate with the native peer topology. “Keyless” describes ledger signing: the observer still needs its own mTLS transport credential. Keep validator and witness wallets inaccessible. The systemd watcher reads public seals and writes a health receipt. Get the expected CA, topology, genesis and current head through independent trusted channels. Bootstrap an empty observer at trusted genesis or seed its public seals through an independently verified later checkpoint. [Installation, permissions and monitoring](../UBUNTU-TESTNET-SERVICES.md)

<a id="history"></a>

## Verify historical ownership and settlement

Authenticate the exact release with the [release selector](VALIDATOR-OPERATOR-GUIDE-EN.md#select-release) or the dated RC.5 example. Keep its `TAG`, `RELEASE`, `ASSETS` and `PYTHON` variables in this Bash session. The authenticated `provenance.json` names the returning validators for both cohorts, including the attempt that actually produced each bundle. Identify the custodian or job corresponding to the selected release before choosing the archival checkpoint. The following command prints producer identities only.

```bash
"$PYTHON" -I - "$ASSETS/provenance.json" "$TAG" "$RELEASE" <<'PYTHON'
import json, sys
from pathlib import Path
record = json.loads(Path(sys.argv[1]).read_bytes())
if (record["tag"], record["source"]) != (sys.argv[2], sys.argv[3]):
    raise SystemExit("provenance tag or source differs")
producer = record["qualified_main_runs"]["host-ceremony"]
for count in (4, 7):
    suffix = f" / {count} validators / v{count - 1}"
    jobs = [job for job in producer["jobs"] if job["name"].endswith(suffix)]
    if len(jobs) != 1:
        raise SystemExit("missing or ambiguous returning-validator job")
    job = jobs[0]
    expected_url = f"https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/{producer['id']}/job/{job['id']}"
    if job["url"] != expected_url:
        raise SystemExit("unexpected producer job URL")
    print(count, "validators / validateurs", "attempt", job["attempt"], expected_url)
PYTHON
```

Read that producer’s separately retained verification record, through an authenticated channel independent of the archive you are about to replay. For a retrospective CI audit, the returning validator’s printed `chain_id`, `witness_policy_digest`, `verified_at_unix`, `tip`, `state_root` and `height` supply `HISTORY_CHAIN`, `HISTORY_POLICY`, `HISTORY_TIME`, `HISTORY_TIP`, `HISTORY_ROOT` and `HISTORY_HEIGHT` respectively. Set `COHORT` to 4 or 7 for that exact producer; the default is 4. Obtain `HISTORY_HEIGHT` from the same record. The two GitHub deliveries share a hosting administrator. Independent organizations should keep and authenticate their own checkpoint copies.

```bash
COHORT=${COHORT:-4}
case "$COHORT" in 4|7) ;; *) exit 2 ;; esac
: "${HISTORY_CHAIN:?}" "${HISTORY_POLICY:?}" "${HISTORY_TIME:?}"
: "${HISTORY_TIP:?}" "${HISTORY_ROOT:?}" "${HISTORY_HEIGHT:?}"
AUDIT=$(mktemp -d)
"$PYTHON" -I -m zipfile -e "$ASSETS/cross-host-$COHORT.zip" "$AUDIT/archive"
"$PYTHON" -I -m qualification.hosted_replay "$AUDIT/archive" \
  --chain-id "$HISTORY_CHAIN" --policy-digest "$HISTORY_POLICY" --at-unix "$HISTORY_TIME" > "$AUDIT/replay.json"
"$PYTHON" -I - "$AUDIT/replay.json" "$HISTORY_TIP" "$HISTORY_ROOT" "$HISTORY_HEIGHT" "$COHORT" <<'PYTHON'
import json, sys
from pathlib import Path
receipt = json.loads(Path(sys.argv[1]).read_bytes())
expected = (sys.argv[2], sys.argv[3], int(sys.argv[4]), int(sys.argv[5]))
actual = (receipt["tip"], receipt["state_root"], receipt["height"], receipt["validator_count"])
if actual != expected or receipt["verified"] is not True:
    raise SystemExit("terminal record differs from the independently retained head")
print("Retained verified receipt / Reçu vérifié conservé", sys.argv[1])
PYTHON
```

**Historical RC.5 result, 3 December 2026.** Its four-validator replay verified height 3, seven signed role receipts and balances 72 and 28. The seven-validator replay verified ten signed role receipts. Those producer URLs and audit times apply only to that release and cohort. A joining node requires a fresh authorized checkpoint. For an ownership or settlement claim also verify the particular account, asset, Job or transaction receipt. [RC.5 four-validator job](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47042889153/job/144045186944) · [RC.5 seven-validator job](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47042889153/job/144050112851) · [Historical verifier](../HOSTED-CEREMONY-REPLAY.md)

**RC.6 replay, 3 December 2026.** Attempt 1 of the qualified hosted ceremony returned seven signed role receipts for the 4-validator cohort and ten for the 7-validator cohort. The installed wheel replayed both archives through height 3. A changed terminal commitment was refused in each cohort. Authenticate the release and its own returning-validator log before selecting the historical audit time. [Four validators](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47158450345/job/144438877288) · [Seven validators](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47158450345/job/144443271616) · [Complete replay record (ZIP)](../../evidence/worldwide-operator-selector-rc6.zip)

<a id="witness"></a>

## Authorize and retain a checkpoint

An authorized witness reviews the exact enrolled policy and independently chooses the terminal tip. It replays the archive before signing the agreed statement covering chain, height, tip, state and validity interval. The collector assembles the matching public fragments. Each consumer checks freshness against trusted current time and a previously protected anchor, then retains the new anchor separately. For an enrolled history verifier, ARCHIVE is the public ledger, POLICY its policy file, CHECKPOINT its signed witness bundle, WITNESS_PIN the independently authenticated policy digest, and MIN_HEIGHT the locally required minimum. Run in a fresh working directory. [Witness enrollment and signing ceremony](../HISTORY.md)

```bash
: "${ARCHIVE:?}" "${POLICY:?}" "${CHECKPOINT:?}" "${WITNESS_PIN:?}" "${MIN_HEIGHT:?}"
"$PYTHON" -I -m cryptogenesis.history verify "$ARCHIVE" --policy "$POLICY" --policy-digest "$WITNESS_PIN" \
  --checkpoint "$CHECKPOINT" --minimum-height "$MIN_HEIGHT" --anchor-out newly-verified-anchor.json
```

On subsequent runs add `--previous` with the protected previous anchor. Preserve the issued expiry, provider versions and witness approvals. Reject conflicts, missing quorum, a lower trusted floor or expired evidence. Freeze the disputed files and request an authenticated checkpoint from the enrolled authorities.
