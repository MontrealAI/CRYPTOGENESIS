# Funded Frontier Capture through populated recovery

[Français](POPULATED-FRONTIER-CONTINUITY-FR.md)

This valueless campaign commissions two FC-I agreements on a fresh, sponsor-bound native ledger. Two sponsors pay for a portable balance proof for the last enrolled owner at a future checkpoint. Each signs a different minimum balance. The checkpoint exists only after the governed Prague activation and application-storage expansion. A worker builds the proof from the restored state. A keyless consumer checks it against a second state reconstructed from genesis.

| Agreement | Signed parties | Acceptance test | Native outcome |
|---|---|---|---|
| `single-unit` | Sponsor, worker and reviewer 2 | Authenticated balance of at least one unit | The worker submits, the reviewer approves, the sponsor accepts and the native escrow pays 17 units to worker-2. |
| `two-units` | Sponsor, worker and reviewer 3 | Authenticated balance of at least two units | The worker submits the same observed balance of one. The reviewer signs a negative verdict. The sponsor recovers its five units after the signed expiry height. |

The canonical proof must match the newest owner's direct account record. Its encoded size limit is 256 KiB. The public verifier has a 60-second CPU budget for checking this proof after state recovery. These bounds cover the proof evaluation. Genesis replay, enrollment and checkpoint restoration have separate costs.

## Evidence and custody

`prospective-frontier.json` contains the prospective charter, policies, public rights, proof, evidence disclosures, verdicts, signed transaction references and both portable native certificates. The disclosures contain public opening salts. Signing keys exist only in the producer process. The source commit and two separate checkpoint pins identify the history for a cold consumer.

At the outgoing runtime, escrow holds 52 units, comprising 17 and 5 for the new agreements and 15 each for two generic Jobs. A Prague-compatible vault under the outgoing EVM holds another 29. The two transitions preserve all 81 units. Each transition needs the existing governor quorum and enrolled review-domain signature. Its signed successor descriptor commits both new agreements and the original RC.5 FC-C receipt. The two new Job reviewers have their existing evidence-verdict role. They cannot govern the runtime or release money alone.

The cold receipt names every approval, the native transaction, the descriptor, constitution, reviewer-policy digest and validator signers for each motion. It records accounts, native contracts, EVM contracts, Job escrow and total supply through the productive suffix. Nine Frontier actions each cost three test units. These 27 units go to the collector. The refund certificate itemizes the commission and resolution charges. The cold receipt also checks the adverse submission and review charges against the signed native actions.

A separate abrupt-restart test sends SIGKILL immediately after the 17-unit payment. The reopened observer confirms that payment, rejects its repeated seal and still sees the other five units in escrow. It then replays the signed negative review and expiry refund to the independently pinned terminal root.

## One measured 32,776-account run

The local producer at `6209e9b5a2b7883633975c7bdce39370f7d3068f` created 4,719 certified blocks. An independently installed wheel from `39cc3a958d71b9fa5482d8c4f95864ba26c052f0` replayed that history from genesis and verified the suffix again from the witnessed snapshot. Three of four governors and three of four validators signed each transition in their respective roles. Two of three witnesses signed the recovery checkpoint. Historical verification uses the signed issuance time. Current witness availability requires a fresh observation.

| Observation | Measured result |
|---|---|
| Funding and governance heights | Commissions 4,704 and 4,705. Prague 4,706. Storage and recovery 4,707. |
| Member proof | `member-0032762`, balance 1, nonce 1. The canonical proof occupied 85,046 bytes and took 1.874 ms of CPU time to verify after recovery. |
| Payment and adverse outcome | Paid 17 at 4,716. Signed negative review at 4,718. Refunded 5 to the sponsor at 4,719. |
| Custody | Before activation, 80,502,023 in accounts, 52 in Jobs, 29 in the EVM and zero in native contracts. At the terminal root all 80,502,104 units were in accounts. |
| Public writer output | 9,065 files, 1,349,354,616 bytes, including 19 compressed seal shards. The separate historical RC.5 input is excluded. The new portable evidence capsule occupied 209,802 bytes. |
| Time on this host | The producer reported 1,362.434 s. The complete cold consumer command took 271.465 s with peak process RSS of 481,052 KiB. |
| Abrupt recovery | SIGKILL at 4,716 with 5 units still escrowed. Verified reopening took 19.409 s after the signal. The observer reached the same terminal root after 19.684 s. |

The cold consumer rejected two duplicate resolutions, a substituted payment, a mismatched policy and a proof offered for the wrong checkpoint. Campaign commit `87d5838` passed 31 adjacent and targeted tests. The versioned verifier also reproduced all deterministic receipt fields in an original 31-account RC.6 fixture and a separate 32,776-account legacy-format fixture. These are single-run measurements on one host. The raw receipt hashes, witness pin, governance commitments, fee payers and full terminal checkpoint are recorded in the [measurement file](evidence/populated-frontier-local-run.json).

## Reproduction

Use Bash, Python 3.12, the pinned Prague requirements and a Git checkout of the source to certify. `ROOT` is that checkout, `OUT` a new directory outside it and `CRYPTO` the path to an OpenSSL 3.5+ libcrypto with the required PQ providers. For the original historical input, select [the RC.5 release](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.5) and authenticate the archive before extraction.

```bash
set -eu
ROOT=$(git rev-parse --show-toplevel)
SOURCE=$(git -C "$ROOT" rev-parse HEAD)
PRIOR=2804e9019a705b4ba2ef26cc6242256f7c985040
: "${OUT:?set OUT to a new campaign directory}" "${CRYPTO:?set CRYPTO to the libcrypto path}"
mkdir -p "$OUT/pins"
python -m pip install -r "$ROOT/sovereign_compute/prague-requirements.txt"
curl -fsSL --retry 2 -o "$OUT/frontier-capture.zip" \
  https://github.com/MontrealAI/CRYPTOGENESIS/releases/download/sovereign-testnet-v0.1.0-rc.5/frontier-capture.zip
(cd "$OUT" && echo '11950ba58dcc230bab2d20d1b5a4524ebf806cbb7eed7050442f5fbd0abb814f  frontier-capture.zip' | sha256sum -c)
python - "$OUT" "$PRIOR" <<'PY'
from pathlib import Path
from sys import argv
from qualification.published_rc_replay import extract
out = Path(argv[1])
extract(out / 'frontier-capture.zip', out / 'capture', argv[2])
PY
common=(--prospective-frontier --capture-history "$OUT/capture"
        --capture-head "$ROOT/qualification/populated-capture-head.json" --capture-source "$PRIOR"
        --libcrypto "$CRYPTO")
python -m qualification.populated_continuity certify "$OUT/history" "${common[@]}"
cp "$OUT/history/head.json" "$OUT/history/recovery-pin.json" "$OUT/pins/"
pins=(--head "$OUT/pins/head.json" --recovery-pin "$OUT/pins/recovery-pin.json")
python -m qualification.populated_continuity verify "$OUT/history" "${common[@]}" \
  --candidate-source "$SOURCE" "${pins[@]}" > "$OUT/verification.json"
python -m qualification.populated_process_interruption "$OUT/history" "$OUT/observer" \
  --after-frontier-payment --libcrypto "$CRYPTO" "${pins[@]}" > "$OUT/interruption.json"
python -m unittest tests.test_populated_frontier_capture
```

The default campaign enrolls 32,776 accounts. Add `--initial 21 --next-capacity 24` to `common` for the 31-account rehearsal. The pin copies supply a repeatable local rehearsal. For a published artifact, select its source, head and witness-policy digest independently of the archive. A source checkout is required for a new producer. The installed wheel can verify public histories from another directory. RC.6 readers and fixtures keep their original unversioned continuity format. Verify an RC.6 archive with its original command, omitting the two v2-specific options.

This experiment uses one administrator, disposable keys, a local keyless observer and test units. Market demand, externally attributable value, independent institutional control and ongoing access to keys of the issued RC.5 population remain unverified. The historical FC-C certificate is evidence from RC.5. The two new awards are prospective agreements on the new chain.
