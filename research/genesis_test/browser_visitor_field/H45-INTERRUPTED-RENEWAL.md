# Community TEST 00001 interrupted renewal

## Field evidence on 23 December 2026

The original four seats reached the H3 comparison. The attended owner console completed renewal. Two original approvals, original Genesis, the finalized original 100 TEST grant and 10,000 TEST were verified on replay. The independent rebuild matched. The locked service received the H3 snapshot. The owner exchange ended before independent HTTPS acceptance.

Relative times use provider STOP as zero. The gateway service has its own earlier deadline.

| Seconds | Evidence |
|---:|---|
| −31, −30 | First gateway access refresh and tunnel |
| −26 | First seat staging claim recorded |
| −23, −22 | First seat access refresh and tunnel |
| −12, −11 | Second gateway access refresh and tunnel |
| −10 | Configured service close time |
| −9, −8 | Early provider STOP and three rule revocations |
| +14 to +25 | Fallback cleanup found the rules already absent. Fallback STOP ran at +22 |
| +33 | All five stopped, baseline restored, no remaining window schedules |

The second locked probe returned exit 1. Its stderr was discarded. The second tunnel had only one second before the service cutoff. That is strong evidence of a deadline race. The exact failed guest check cannot be recovered from the retained trace. There is no evidence that the owner entered a wrong digest. An input staging record does not prove a validator started or admitted a transaction.

## Reproduction without activation

Use the originally authenticated v3.3.3 baseline and reviewed field sources from commit 9387f5014eb980f649b3a889fa7028420e5fbe40. Run from this directory with BASELINE set to the absolute candidate/baseline directory and PYTHON set to the measured interpreter. Keep the bundled crypto library bindings from the installation.

```sh
"$PYTHON" -ISB -c 'import sys,unittest
sys.path[:0]=[".",sys.argv.pop(1)]
unittest.main(module=None)' "$BASELINE" \
 test_fresh_h45_interlock test_fresh_h45_session test_fresh_h45_assembly \
 test_fresh_h45_review_link test_fresh_h45_cutover test_fresh_h45_desk \
 test_fresh_h45_owner_input test_fresh_h45_supervise_desk \
 test_fresh_h45_external test_fresh_h45_publication
```

35 checks passed in the engineering workspace. The publication test uses isolated socket pairs, a temporary mailbox and fixture documents. It checks all nine observation steps and all three snapshot positions. It does not generate a witness, execute live funds movement or prove native H4/H5 finality.

In the authenticated operator runtime, use fresh_h45_loopback.exercise(window_directory, checked_operator_data, independently_retained_snapshot_sha256) with the original private archive, seat index, verified source files and desk/proof-3. This requires a checkpoint still covering the test window. Do not backdate the clock. The function regenerates the original snapshot in temporary storage and compares each object, then runs the handler and independent verifier over local TLS. The temporary certificate and entry value are isolated to the test. It checks rejection of absent approvals, a stop beyond validity, an incorrect leaf and a wrong entry. The incorrect leaf can cause an expected server-side broken pipe when the verifier closes. All 22 page assets and 13 proof objects passed. This establishes proof recovery, not an encrypted disk restore or reachable public endpoint.

## Recovery before any further admission

1. Keep the original directories and all claims. Verify stopped hosts, baseline firewall, retired access and no scheduled work left over. Preserve private records independently. Do not publish them.
2. Before new previews, use fresh_h45_recovery.interrupted with the original controller claims directory, prior run, independently recorded original decision, rebuilt decision and digest of the retained H3 checkpoint. Require exactly the two controller run records, twelve source and twelve preview records, and one first-seat staging marker matching the rebuilt decision. This was verified in the operator runtime. Bind the exact returned inventory digest into the next safety check. Reject drift or any additional marker. The old single-run guard is incompatible. Never clear that guard without the exact replacement. The private template remains inert.
3. Compare the returned owner digest privately against the original Ubuntu renewal journal. H45-Owner-Console.sh pins H45-Attend.sh and the verifier. Enforce a single matching private renewal file for this recovery, empty sponsor storage and a distinct new run. The recovery launcher refuses a missing journal. A sponsor, admission, registration, payment or ambiguous record requires separate receipt reconciliation before doing anything else.
4. Use the existing protected procedure in H45-LIVE-RECONCILIATION.md. Verify cost coverage, fresh five-host STOP, exact cleanup, current certificate and four read-only seat reports with the same tip, no pending operations and no active round. The old window, access material and certificate are not reusable. Do not use the historical renewal outside its validity or as a new run decision.
5. The updated controller checks remaining time before sending the descriptor, renewal, handoff, connection, sponsorship and admission. The rejection floor uses the observed 19-second interval for each remaining seat per sweep and the ten-second service lead. It is a lower bound. Human and network latency can still exceed the available time. The independent reviewer finishes before the controller displays the verified comparison for Ubuntu. The service deadline and provider STOP stay unchanged. Failure closes the run and requires reconciliation.
6. Require the live H3 HTTPS readback before the browser request. Bind one distinct wallet at sponsor nonce 1 for 100 plus 14 fee. Verify H4 against its exact parent and independent wallet receipt before the 7 TEST transfer to alice plus 9 fee. Require native 3-of-4 certification, two enrolled witnesses, four durable acknowledgments, independent verification and total 10,000 at both heights. Preserve the original grant. On any uncertain response, reconcile by request and transaction identifiers before further action.
7. Verify STOP, rule removal, restored baseline, schedule retirement and private receipt retention again. Test an isolated encrypted-state restore before reporting recoverability. Public sponsorship and sustained C$0 availability require separate evidence and an opening decision. Never publish owner descriptors, ephemeral credentials, journals or private addresses.

No H4 or H5 receipt, public opening or automatic retry is asserted here.
