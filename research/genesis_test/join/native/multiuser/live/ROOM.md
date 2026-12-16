# TEST room qualification

The [complete capability register](../inherit/CAPABILITIES.md) remains the v3.3.3 baseline. The table records the narrower hosted surface. An interface without a successful observed result remains unqualified.

| Path | Native operation | Room interface | Authority | Acceptance and current limit |
|---|---|---|---|---|
| Account | sponsor_account | Get TEST | Guest proof of possession and fixture sponsor | Hosted grant h7 in the interrupted run. Require unique address and exactly one credit. |
| Payments | Ledger._apply and Reader.send | Send, Receive, Verify | Holder | Check amount, fee, nonce and receipt. Preserve pending ID across interruption. No automatic transfer resubmission. |
| Restore | Reader, history.authenticate | Encrypted file import | Holder on same chain | Require exact address, verified history and prior payment. Physical recovery open. |
| Observer | verify_certified and submission.browser_settlement | Watch live and receipt URL | No signing keys | Check CID bytes, pinned chain, increasing height, signatures and replayed state. Halt on conflict. |
| Compute | profile_progression.activate and native.apply | First block, selected ordinary Job actions | Governors and stage reviewer, then named Job roles | Conditional subset only. Compare to Wasmtime on the same inputs. An unsupported block expression remains outside this port. |
| Escrow | job_commission, job_submit | Fixture sequence and wallet Job form | Sponsor and worker | Require 40 locked and exact evidence commitment. Worker output is a reconciliation of a certified prefix. |
| Review | job_review, job_accept | Sequence and Job form | Designated reviewer and sponsor | Require matching evidence and verdict. No independent human acceptance. |
| Settlement | job_settle | Sequence and Job form | Authorized worker | One settlement, zero remaining escrow and conservation of balances including fees. No production claim. |
| Exceptions | job_dispute, job_cancel, job_refund | Job terms and preview | Contract rules and authorized roles | Native validation required. Hosted exception paths not yet qualified. |
| Membership | replace_validator | Private operator sequence | Governors and new seat | Require incoming seat replay and a changed signer set. Independent administration and a cold restart open. |
| Upgrade | advance_profile, admit_capability | Commerce then storage growth | Governors and stage or component authorizer | Preserve escrow through the change. Check 80 to 81 pages after settlement. |
| Contracts | deploy, invoke, upgrade | Separate laboratory differential runner | Contract authority | No general visitor contract access. See the [bounded comparison](../inherit/journey/differential.py) and its remaining abstention. |
| Financial actions | Production-only authority | Absent | None in TEST | Excluded. |

## Evidence boundaries

The 12-block local control and each remote run are distinct disposable histories. Never splice their results. The first hosted renderer failed at h5 with escrow open. Two subsequent starts failed before publishing. Reducing idle workers alone did not resolve the issue. On a separate run the hosted observer verified a pending payment, its transition to finalized and a guest grant at h7. The browser controller then failed during replacement. Both closed prefixes remain evidence. Memory pressure coincided with failures. It is not an established sole cause. The updated driver separates validator contexts. All runs are single-host tests even with separate contexts.

The first reconciliation assertion counted spendable balances only. It correctly failed on the interrupted 40 TEST obligation. The corrected invariant sums all ledger accounts including the fee account plus open Job escrow. There is no balancing credit or snapshot import.

The separated-context driver reached h10 and then lost the renderer after acceptance. The final state still owes 40 TEST. A subsequent version uses smaller JavaScript heap settings. The memory pressure counter rose during these runs. The host has not qualified for continuous service.

The upstream Chromium and WebKit comparisons cover 74 inputs on the pinned 19-block history. The worker and strict adapter hashes match the hosted files. Both comparisons report the remaining unsupported structured block. The separate payment-only history suite now restores 256 blocks and verifies h5, including interruption at h46. This does not remove the 40-block limit for this room.

The lower-memory Chromium attempt lost a renderer after h5. The subsequent WebKit 26.5 preflight ran to h12. Use JOIN_WEBKIT=1 with an installed matching Playwright WebKit to select this controller. Real Linux WebKit is distinct from physical Safari.

[Keyless pilot bundle](evidence/pilot.tar.xz) · [native comparison and events](evidence/hosted-pilot.json) · [cold HTTPS](evidence/cold-pilot.json) · [local Helia](evidence/helia-pilot.json). The bundle SHA-256 is 5119406ebce3af89840268f3bc1d6955bafadab6e98da0da5116801000f877f6. Extract to a clean directory, then use verify_run.py on that directory with the pilot argument. Do not use it to initialize a signer.

The hosted preflight had **11 distinct scripted changes plus one bootstrap**. Checkpoint and execution agreed on the entire sealed history. Job funds remained locked through replacement and Commerce activation. The signatures retained on this history were A/B/C throughout. Seat E replayed and executed but the recorded certificates do not require its signature. A guest browser timed out attempting a grant on this run. The history contains only the scripted grant. No blind retry. An independent reader opened the settlement in both languages after the host process stopped. The cold reader fetched all 38 required objects from the deployed HTTPS store and checked 7,794,275 bytes by local Helia pin and restart.

The standing operator adds a readiness check before binding, caps access at checkpoint expiry and validates the queue shape. No artificial activity renews a stale checkpoint. No observed twenty-action viewing session is claimed.
