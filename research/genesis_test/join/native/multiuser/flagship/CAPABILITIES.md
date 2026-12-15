# JOIN-1 · v3.3.3 TEST capability register

**Live service on hold.** The public archive verifies prior receipts. The private browser laboratory creates synthetic TEST duties. Operator commands below are lab interfaces only. No user should enter a recovery file on the archive site.

**Mise en service suspendue.** Le site public vérifie des reçus historiques. Les fonctions de portefeuille et de validation s’exécutent dans un laboratoire privé. Aucun fonds réel ni inscription publique.

Native source `e555d866a85fbebf918fcf0761ec62bbf0dba388`, core SHA-256 `61831e8a5c3da034da613a8f90c169a5fc2c7cb1d94197ba2fe6c3791e80a2cd`. Browser source descends from `acbea54444e95a3d32cf03a73dbdf3463aa8dbc7`. Check the browser bundle against evidence/build.json. The two older payment histories cannot activate Compute. The 11-block control and the browser rehearsals are different histories.

The private rehearsal uses native `pq-only-valueless-v1`, `standard-dual-pq-rounds-v2`, TEST with zero decimals, 10,000 units including escrow and fees, four validator seats and four governors. It uses ML-DSA-65 and SLH-DSA-SHA2-128f. Compute v4 is staged. Limits are four actions, 262,144 bytes and 250,000 fuel per configured batch, 80 storage pages and 7,962,624 reserved bytes. A matching configuration is not evidence of full resource enforcement. The 40-seal app limit still precludes long-lived service.

## Scope and acceptance

Paths are relative to the pinned native source or this laboratory. Signing requires the actual role policy. A governing proposal uses three of four governors and the applicable additional possession or stage proof. Validator certification and witness authentication are separate checks.

| Capability | Native entry | Browser or operator | Authority | Acceptance and present boundary |
|---|---|---|---|---|
| Create, restore, receive | port.Reader, visitor_id, policy | phone.js Create / Restore, Receive | Local wallet holder | Distinct addresses. Encrypted backup into a fresh profile. Same address, balance and nonce. Show a dash for an absent account. No physical device evidence. |
| Grant | ledger sponsor_account | Get TEST, permit_guest | Sponsor and applicant proof | One grant per applicant in overlapping flow. Native trial checks the balance and sponsor authorization. No persistent faucet or abuse budget. |
| Send and resume | Reader.send, transaction_id | Send, pending ID lookup | Holder | Transfer to an enrolled account with amount, fee and total. Original ID remains pending until found in authenticated history. Older four identical retries are separate evidence. An unsubmitted saved ID can remain pending. |
| Verify and share | port.replay, submission.browser_settlement | Verify, activity, read-only receipt link | Public reader with separately authenticated pins | Reject wrong history, insufficient quorum and missing or altered data. No live-head assertion from expired checkpoints. |
| Fund | native_sdk.proposal, simulate, native_jobs.apply job_commission | Fund a Job, preview, sign | Sponsor | Exact head and fee. Four distinct parties. Debit only after confirmation. Private structured JSON terms. |
| Work and submission | job_submit | Submit work, reconcile_work, Party.operation | Named worker | Recompute the pinned input report and bind its dual evidence commitment. Matching evidence is required. |
| Review | job_review | Review evidence, Party.operation and review_followup | Reviewer or arbiter after dispute | Verify output against specification. Distinct roles, one controller. Independent human quality review remains open. |
| Accept and settle | job_accept, job_settle | Accept work, Settle | Sponsor accepts. Worker or sponsor settles. | Match exact approved evidence, carry escrow over a change, pay once and refuse further settlement. |
| Challenge | job_dispute, job_review | Dispute, Review evidence | Worker or sponsor, then named arbiter | Submit before expiry, require new verdict. Authorized and unauthorized previews only, no complete certified dispute. |
| Cancel and refund | job_cancel, job_refund | Cancel, Refund | Worker cancellation of open ordinary Job. Sponsor or worker refund after eligible expiry or failed predecessor. | Open cancellation and premature refund previews in separate control. Positive certified refund outstanding. |
| Milestones | native_jobs.job_milestones via native.apply | None in this wallet | Sponsor | Check ordered obligations and predecessor failure before enabling. Untested. |
| Voting and replay | StandardNativeLedger, verify_certified, Seat.step | lab.js block, role workers | Enrolled active seats | Browser proposals, execution, dual certificates, two-seat pause sample. Independent quorum, cold signer recovery and ongoing witness availability unproven. |
| Seat handover | governance_requirements, replace_validator | lab.js change, prove, bind | Governors and incoming key holders | Fresh keys, former seat closed, new seat counts. Second lawful replacement. Stale profile fencing after complete loss remains open. |
| Seat expansion or contraction | add_validator, retire_validator | No interface | Governance when opted in | Disabled at this genesis. A new identity may replace a seat. No discretionary expansion. |
| Compute and Commerce | profile_progression.requirements and activate | lab.js upgrade | Governors plus stage policy | Ordered stages with exact source, parent, state root and evidence. Reject missing proof and stale transactions. No further stages under this genesis. |
| Wasm deploy, invoke, upgrade and query | native.apply, native_sdk.simulate, isolated_vm | operations.py contract and compare | Authorized contract principal | Bounded arithmetic only. Compare fees, fuel boundaries, malformed inputs, epoch and upgrade preview. Native accepts programs this worker cannot run. Unsupported programs halt local execution. General runtime blocked. |
| Commerce, metering and assets | omega_commerce, omega_meter, omega_protocol | Stage activation only | Configured principals | Native settings loaded. Asset, usage billing and market workflows unqualified. |
| Broader governance and succession | ledger governance_requirements, admit_capability, evolution_registry | No general browser interface | As opted in by genesis | Missing evolution registry on this history. See the [separate registry trial](../inherit/README.md). The two stages plus seat changes do not demonstrate arbitrary governed runtime upgrades. Key rotation, family retirement and governor succession require separate qualification. |
| Proof routes and failover | history.authenticate and verify_certified | peers.js, WebSocket, retain.mjs | Proof readers, independent custodians needed | Treat WebRTC bytes separately from relay messages. WebKit bootstrap and HTTP fallback matched on loopback. Chromium used relay. Independent IPFS availability remains open. Test provider loss and cold reads from another domain. |
| Financial-only operations | financial_authority, financial Compute profiles and protected releases | Excluded | Outside TEST | No SOV, financial reserves, launch signatures or production opening. |

## Operating decision

There is no intended community genesis pinned for use. Do not import a laboratory origin, use a payment-only origin, or restart a balance history from its output. The chosen community genesis must admit the required governed successor path, provide authenticated fresh witness checkpoints and be executable by every intended validator. Verify the exact identity before accepting any persistent balance.

| Duty | Current record | Required for a durable service |
|---|---|---|
| Archive publication | SOVEREIGN receipt site under the publishing account, one provider | Independent mirror custodian, capacity and retention commitment |
| Community origin, routes and relay | Unassigned | C$0 DNS or provider continuity, route renewal, health checks and migration owner |
| Validator signing and witnesses | Single-controller disposable fixtures only | Named independent operators, exclusive journals and keys, approved witness policy and fencing |
| Raw proof retention | Git archive and same-host test copies | Independent IPFS custodians, measured cold recovery after original host disconnection |
| Incident response and cutover | Unassigned | Named lead and backup, explicit shutdown approval, restoration window and escalation |

Use [#184](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7751634198) for the existing operating handoff. Keep routes, credentials and participant information private. At a loss of confidence stop signing and display pending. Recover keyless first, match genesis and all retained checkpoints, reconcile balances and escrow, establish fresh quorum and exclusive signing continuity or certified replacement. Test a stale signer refusal and a new payment before resuming. If these conditions fail, keep the archive reachable and the network halted. The original host must only be stopped with operator approval. A fresh browser context on one host cannot substitute for the physical cellular and independent-network trial.
