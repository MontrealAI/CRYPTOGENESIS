# Pending-only EICE operator orchestration (TEST source)

The #299 clean-floor EICE bootstrap and original host/STOP diagnostics are
useful components, but not a pending-only operator. They had different native
state criteria and gateway/Safari scope. Do not use their active entry point
for this operation. #313 qualified the kernel scratch transition and
originals RO in field; #314/#316 qualified the pending stdio and exact stock
locally. None alone ties the operation to an authorized provider STOP envelope.

This source deliberately contains no AWS API/CLI implementation or credentials.
The default CLI inspects a digest-only plan without modifying any resource:

    python3 -ISB pending_eice_operator.py preflight authorized-plan-draft.json

The function form `preflight(plan, provider, verify_provider)` performs only a
challenge-bound fresh provider readback and never opens a channel, creates a
claim, obtains a witness or starts anything. Tests exercise both paths in a
mock adapter. `active(...)` is only callable from the separately reviewed
and externally authorized operator adapter; it is not on the CLI.

## Exact adapter bindings required before live

1. The sole controller's existing Mac Studio session reads exact four
   previous validator identities, original encrypted volumes, strict per-host
   EICE fingerprints and independent STOP/rule cleanup (plus gateway Off and
   C$0). Map authenticated provider details to the digest-only plan. Reuse
   separately qualified existing control-plane checks; do not adapt a
   convenience prediction into provider evidence. The approved exact latest
   completion must include actual scheduler jitter and readback.
2. Bind `verify_authority` to the independently retained Founder decision
   for **one private H2→H3 pending-only window**, authorizing the exact
   original four volumes to become writable after preflight and only the
   existing queued operation to be signed/finalized. The prior RO diagnostic
   is explicitly insufficient. Verify actual decision/plan integrity through
   the existing private authority path, not an operator Boolean or a new
   approval invented by this module. Bind durable_claim to trusted 0700
   storage and keep it on errors.
3. Bind `provider.read_only`, `start_existing_exact`, and
   `stop_existing_exact_and_cleanup` to the Mac controller's exact allowlisted
   original infrastructure, and `verify_provider` to its independent
   authenticated readbacks. Record the active STOP controls as externally
   verified before any start. Never grant an arbitrary AWS action or accept
   substitute target identities.
4. Bind open_fenced_ro to the pinned provider/EICE supervisor. It proves one
   original host→device→seat, maintains the same lease across #308/#313 RO,
   #312 transition and #314 response, and retains a context that can be
   closed without releasing a live writer. Keep all four exact context
   readbacks current. Do not launch the stock signer before the independently
   verified four-report barrier.
5. Once all four fenced RO sessions are ready, use the existing authenticated
   Ubuntu one-use handoff to obtain fresh same-floor H2 bytes. Do not presume
   owner availability or proof expiry. The exact #310 Cohort authenticates
   both H2 proofs; choose the approved boundary before both AWS hard STOP
   and witness expiration. Only then bind finish_exact to #314 execution,
   exact #304 outer decoder and stock witnessed completion (returns exact H3
   confirmed in four durable receipts). Conditional H3 witness is for the
   same native seal. No browser activation, sponsor invocation or re-admit.
6. The adapter runs STOP/cleanup even if start status or acknowledgment is
   unknown. Keep schedules armed until the authenticated exact stopped +
   ingress-removed readback, preserve any H3 evidence and the durable claims,
   never rerun the pending action after ambiguity. No public readiness claim.

## Evidence

Six disposable source-level tests passed: mutation-free plan/readback,
invalid external authority and partial/stale provider evidence refusal,
four RO contexts before witness and exact finish, ambiguous start/access/
finish failure still drives STOP, existing claim prevents start and unknown
cleanup does not report success. No live adapter or operating state accessed.

    python3 -B -m unittest -v test_pending_eice_operator

Source SHA-256 a56d0685eae329a7d72180f8317dff32e72fcdcc9540aeb8bcec4cc03cb0081c.
Tests SHA-256 e10465f5ad439102df4fbfd161ffa13ae5697404514d36f184dc6946897eebad.
