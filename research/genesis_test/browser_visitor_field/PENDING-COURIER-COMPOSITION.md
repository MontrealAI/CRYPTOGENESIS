# Pending-only coordinator and authenticated witness courier

Source only, **no authority to activate**. #318 and #319 now compose in one
disposable test over four dedicated local OS pipe pairs. Fake AWS and SSH
launchers are used; actual atomic mode-0600 staging files, real #314 framing,
four authenticated fixture-report pins and original guest orchestration
callbacks are exercised. The #316 native+actual local SSH result is separate.
None of these prove a real writable original volume or live EICE run.

## Non-mutating coordinator CLI

    "$KIT/python/bin/python3.12" -ISB pending_courier_io.py preview "$DIGEST_ONLY_PLAN"
    "$KIT/python/bin/python3.12" -ISB pending_courier_io.py inspect-h2 "$DIGEST_ONLY_PLAN" --courier-root "$PRIVATE_MAC_HANDOFF"
    "$KIT/python/bin/python3.12" -ISB pending_courier_io.py inspect-h3 "$DIGEST_ONLY_PLAN" --courier-root "$PRIVATE_MAC_HANDOFF" --request "$EXACT_H3_REQUEST" --expected-tip "$EXPECTED_H3_TIP"

Preview opens no courier, network, CLI or stock process. Inspect opens one
bounded, private exact file and validates scope/envelope shape, not native
signatures; output labels this explicitly. No sudo, cloud commands, signer
launch or public contents come from these CLI commands. Authorized live action
remains explicit #317 operator `active(...)` on the sole Mac controller.

## Concrete private transfer methods

Receipt files on both sides use the already authenticated private Mac↔Ubuntu
handoff, mode 0700 directories / 0600 atomic regular files, no symlinks,
keys or private topology in the files. Mount/guest staging is separate from
the witness custody hop.

- **Ubuntu → Mac H2**: after all four RO readiness frames and the actual
  existing one-use owner unlock, deliver `witnessed-2.json` with
  `{schema,run_id,height,tip,txid,request_id,checkpoint,witness_fragments}`.
  Schema is `community-00001-owner-proof/1`, height 2, exact new run and H2 tip,
  `txid=request_id=null`, exactly two original witness fragments. The
  coordinator calls `receive_h2(root,plan,native_encode,verify_h2,window)`
  and verifies stock proof/continuity, returning exact serialized bare
  checkpoint. Never renew or extend on the controller's behalf.
- **Mac → Ubuntu conditional H3**: only after independently stock-verifying
  the exact native H3 cert, copy `seal-3.json` first (canonical native bytes
  plus LF), then the separate `witness-3-request.json` marker with
  `run_id,height=3,before_tip,seal_sha256,txid,request_id` and raw seal SHA.
  The request ID is the canonical SHA of those same fields without
  `request_id`. The Ubuntu readback waits for the request/marker, never
  requests/sponsors/admits any grant. `request_h3(root,plan,seal,prior,
  native_encode,txid,verify_certified,verify_witnesses,window)` emits only
  that already-finality-certified seal and exact conditional request.
- **Ubuntu → Mac H3**: deliver `witnessed-3.json` once, same schema, exact
  H3 tip and exact request and pending transaction IDs. The Mac verifies
  original native lineage and the two approvals and passes the fragments to
  #310/#314. No H4 path in this package.

**Do not use the old all-purpose owner main for this run.** It always calls
`grant()` before H3 and expects same-session sponsor-produced bytes.
`owner_pending_witness.py` instead runs from the existing authorized local
no-swap TTY with independently pinned `scope.json`, `pending-plan.json`,
`pending-authority.json` and exact existing owner source
0bb97f207f2f9ad0ce6cdbeeecc744fbc52d3b3e9f8d17d3fc381e99d183e9ab.
It reuses the existing vault unlock/UI and original witness primitive, binds
only the two existing witnesses, and retains one durable exact H3 claim.
It cannot call the sponsor signer, Admit, create a transaction or witness H4.
Arguments are printed by `--help`; no vault recovery file, key or passphrase
may be shared or placed on the Mac. No owner unlock was performed in tests.

## Mac→four guests staging, same operational data channels

Install the fixed `/opt/sovereign/pending-recovery-stage` shell launcher and
pinned Python siblings on **boot/root** only, using the same existing
authorized privileged route as #319. The EICE control-plane runner calls
`KnownEiceStage.deposit_scope(...,decision)`, using a second strictly
host-key-pinned EICE connection for the fixed bounded stage input **only**.
It cannot execute a shell or direct a write outside the predetermined root
stage. The four original #319 recovery data channels are **not reopened**.
It atomically writes authority → scope → bare H2 → ready marker. Once all
four current reports are independently pinned, call
`KnownEiceStage.deposit_barrier(...,independent_pin)`, which stages only
the barrier file for that exact already-marked scope. #314 PREPARE, re-read,
durable claim and ATTACH happen on the original four data channels. Silence
or mismatch cannot start any stock signer; partial/ambiguous errors still
run the authenticated #317 STOP/cleanup obligation, never resend.

**Remaining operational binding:** deploy this exact source and independently
pinned private config/authority to the measured Mac-controlled EICE path and
its existing authenticated Ubuntu file courier; verify it routes the exact
four fixed guest launch/stage commands and STOP, without touching original
data. The code cannot certify that deployed trust path from a fixture.
No additional source or new operator role is intended for the initial private
recovery; if the measured route or existing privilege does not match, HOLD
rather than adding access or improvising.

    python3 -B -m unittest -v test_pending_courier_integration

Five tests passed: same-pipe four-seat active simulation through STOP;
partial barrier with zero writable transitions and confirmed simulated STOP;
atomic no-overwrite; no-network preview; conditional owner replay of only
the exact prior ID with zero sponsor/grant/advance calls. No AWS, actual SSH,
production disk, operating secrets or original vault in this fixture.
