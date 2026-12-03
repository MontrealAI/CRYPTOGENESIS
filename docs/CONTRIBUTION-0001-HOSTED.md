# Contribution 0001 on three hosted boots

The work order issued for `sovereign-contribution-0001` asks a reviewer to reconstruct authenticated sums from five signed histories, verify three authorized queries in a detached process and retain the adverse controls. This qualification exercises the technical decision with synthetic reviewer and registrar identities under one project administration. Issue #5 still requires its own externally enrolled, separately administered reviewer. There is zero funding, award, payment or issue submission in this exercise. [Issued work order](https://github.com/MontrealAI/CRYPTOGENESIS/blob/f3ae6ff0ae3a81116262f3394e931bfa631c3fe5/evidence/contribution-genesis/commission-0001/proof-job.json) · [External review](https://github.com/MontrealAI/CRYPTOGENESIS/issues/5)

| Hosted job | Inputs physically delivered to the offline process | Published record |
| --- | --- | --- |
| `review-complete` | Exact historical verifier, signed commission, five original compressed histories and their support files | Boot-local reviewer signs the observed audit. A native acceptance includes the signed exact reconstruction and adverse controls. |
| `review-missing` | Same frozen verifier and work order. Four original history files arrive. The signed historical manifest names the fifth. | The scoped dissent identifies the original whose absence stopped the real historical worker. The older native acceptance format remains unchanged. |
| `verify-receipts` | Two public signed packets, full five-file delivery, current GitHub job inventory and the separate reference checks | Fresh replay, independent signature checks, three rejected packet alterations, runner/job links, boot IDs and wall times. |

The hosts run sequentially on pushes to `research/hosted-contribution-0001`. The review processes receive read-only input trees and a loopback-only network namespace. Each generates a reviewer key and a test registrar key in its local temporary directory, sends public signatures out and deletes the keys. Neither reviewer receives the other receipt or the receiver’s expected values. The first two hosts fetch four small support files pinned by the workflow and precisely four or five historical gzip files. There is no whole-repository checkout. The SSH, GitHub or cloud identity of an external reviewer is outside this scope.

Each signed receipt records start/end UTC and elapsed ordinary monotonic time around the actual call to the historical audit. Its detached workers retain their 45-second timeout and 15-second readiness probe. The receiver binds each signed interval to the published GitHub job and requires three different host boot IDs. Its preserved job snapshot captures the receiver while running. The finished workflow supplies its eventual conclusion. The earlier full-system software-emulated run that reached the genuine 45-second deadline and the prior signed dissent remain separate evidence. That earlier bilingual packet has SHA-256 `5338656a022c4d45fd1b7f7391b6e0debf6d67dc904237db9707c6968a130165`.

## Read an actual finished run

Use the exact publication commit and run ID in the Actions record. Retrieve the original `contribution-0001-receiver` artifact. It contains `complete.json`, `missing.json`, `jobs.json` and `receiver.json`. Compare its registry URL and archive SHA-256 using the independent run record. On Linux x86-64, use Python 3.11 or newer, Bubblewrap, libseccomp, libsodium and OpenSSL 3.5. The historical command resolves its OpenSSL binary at `/usr/bin/openssl` inside the read-only worker.

```sh
set -eu
D=qualification/hosted_contribution_0001
T=$(mktemp -d)
python3 -B "$D/kit.py" build-support . "$T/historical-support.zip"
cmp "$D/historical-support.zip" "$T/historical-support.zip"
python3 -B "$D/kit.py" prepare complete "$T/historical-support.zip" "$T/source" --repo .
python3 -B "$D/receiver.py" readback receipt/receiver.json receipt/complete.json receipt/missing.json receipt/jobs.json "$T/source" "$T/local-readback.json"
cat "$T/local-readback.json"
```

The checkout needs historical objects `5e05719bff622346e18e5e739d41135dea5f0440` and `f3ae6ff0ae3a81116262f3394e931bfa631c3fe5`. Omitting `--repo .` from the preparation command fetches just the four or five required public histories. To reproduce an ordinary one-boot exercise locally, generate separate role contexts with `rehearsal.py context`, prepare one input directory per role with `kit.py prepare`, run `rehearsal.py review` for each evidence delivery and `receiver.py receive` on the complete public packets. The resulting report identifies the shared host boot.

The original issuer’s Ed25519 public key is `MCowBQYDK2VwAyEAZ31wGDDuRw7hCCR6F0JRawl97FBTyWwOOZijr4TtsK0=`. The signed commission has SHA-256 `e970ac99d6200604dd3981245467743f317213fac34215f8f35930c98cd6cac6` and the published history manifest has SHA-256 `6f22d05cdcfdf519db2ccaa6fe85e1cfd7ee7bbec86df9610dcd6581e0dd6af7`. [Historical verifier](https://github.com/MontrealAI/CRYPTOGENESIS/blob/f3ae6ff0ae3a81116262f3394e931bfa631c3fe5/qualification/contribution_genesis/commission.py) · [Original histories](https://github.com/MontrealAI/CRYPTOGENESIS/tree/5e05719bff622346e18e5e739d41135dea5f0440/tests/fixtures/historical)
