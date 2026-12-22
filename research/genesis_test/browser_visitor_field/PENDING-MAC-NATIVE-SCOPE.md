# Exact native operator assembly (TEST, review only)

This fills the measured stock `validated_context` and native H2/H3 courier
function gap, not the live provider/cost trust boundary. The original #295
stock interpreter is **Linux x86-64**, not native Mac Studio/macOS Python.
Use the previously qualified Mac-controlled authenticated AWS path and its
pinned Ubuntu x86-64 execution context for stock. Do not move AWS credentials
to the physical Ubuntu witness workstation or substitute a macOS interpreter.
AWS actions remain under the sole existing Mac controller.

## Preconditions and exact trust inputs

- Use the whole #321 tree plus this draft, not the older incorrect temporary
  ingress configuration. Stage the fixed measured #319/#320 guest launchers
  on boot/root only. Exact temporary endpoint egress and independent
  four-instance STOP must be read back from the authentic AWS control plane.
- Independently pin actual Founder-approved raw `approval_bytes` from the
  verified decision, and private config hash. A raw hash is provenance against
  that established trust path, not a new signature or a self-approved digest.
  `pinned_authority` requires exact scope, decision pin, ACTION and epochs.
  Do not substitute test approval. Do not publish private inputs.
- Live `coverage_verified(coverage_pin,plan_sha,challenge)->bool`,
  `authenticated_observer(readback_row)->private_receipt`,
  `verify_provider(receipt,challenge,phase)->authenticated_row` depend on the
  actual Mac-controlled AWS session and its separately verified underlying
  receipts. These are **not provided by a deployable public implementation in
  this stack**, and none may echo arbitrary supplied JSON or be `True` mocks.
  The phase-bound challenge and expected fields are enforced by #317, and
  scoping/provider-specific raw AWS argv/readbacks by #321. Preserve the
  independent C$0 evidence and exact prior controller audit authority.
- `NativeContext` arguments: exact authenticated inactive #295 kit;
  private source-only directory containing hashed existing `field_driver.py`,
  `reconcile_guest.py`, `commission.py`; an independently pinned read-only
  #303 observation `plan.json`, stock `review.zip`, H1/H2 seals and the
  actually persisted bare H2 floor `retained.json`; durable private controller
  evidence directory; existing independently verified guest cutoff earlier
  than AWS STOP. The original runtime manifest pin is
  37f2353edfda06836a31ecbe85010a95e59892dd131a18ef1edb5b5642a15626, stock runtime
  b5209a94c06ecdffb3b46e02cda4b23f089c0a4d79c3eaaa8c77213ce9803984. Exact public
  #304 outer decoder and prior copy-only WAL file hashes remain as documented
  in #315. The code-only stock controller files were known private historical
  dependencies, not reconstructed here; verify their independent source pins
  and runtime inventory before the witness is made available.

## Minimal assembly

```python
verify_auth = pinned_authority(INDEPENDENT_APPROVAL_RAW_SHA, plan)
approved = verify_auth(approval_bytes)
aws = AwsEice(
    plan, private_cfg, MEASURED_AWS,
    private_config_sha=INDEPENDENT_PRIVATE_CFG_SHA,
    coverage_verified=actual_cost_receipt_verifier,
    authenticated_observer=actual_mac_provider_receipt_writer,
    scoped_mutation_proof=approval_bytes,
    verify_mutation_proof=lambda raw: verify_auth(raw)["plan_sha"],
)
# Non-mutating readback; can also preview files using #320 CLI.
preflight(plan, aws, actual_independent_provider_receipt_verifier)

native = NativeContext(
    kit=PINNED_KIT, stock_sources=CODE_ONLY_STOCK_DIR, stock_source_pins=SOURCE_PINS,
    prerequisites=PINNED_PUBLIC_EVIDENCE_DIR, controller_dir=PRIVATE_CONTROLLER_DIR,
    review_sha=REVIEW_PIN, observation_sha=OBSERVATION_PIN,
    guest_stop=INDEPENDENT_PROVIDER_GUEST_CUTOFF, clock=time.time,
)
stage = KnownEiceStage(aws)
frame_bytes = (RESPONSE_LIMIT + native.h2.round_envelope_budget + MAX_BYTES) * 6
open_ro, finish = make_pending_hooks(
    aws, frame_bytes, native.validated_context,
    lambda p,s,w,ss,cut: stage.deposit_scope(p,s,w,ss,cut,approved),
    lambda p,s,r,ss,cut: stage.deposit_barrier(p,s,r,ss,cut,exact_current_report_pin(p,s,r)),
    lambda p,s,seal,nxt,cut: native.conditional_h3(MAC_COURIER,p,s,seal,nxt,cut),
)
outcome = active(
    plan, approval_bytes, verify_authority=verify_auth, provider=aws,
    verify_provider=actual_independent_provider_receipt_verifier,
    open_fenced_ro=open_ro,
    renew_h2_once=lambda p,ss,cut: native.receive_h2(MAC_COURIER,p,cut),
    finish_exact=finish,
    claim_once=lambda run,d,ps: durable_claim(LOCAL_ROOT_CLAIMS,run,d,ps),
)
```

Import the named functions from `pending_eice_operator`, `pending_aws_eice`,
`pending_courier_io`, and `pending_mac_native`; `RESPONSE_LIMIT` is the
pinned `field_driver` and `MAX_BYTES` exact stock codec. #316 exercised the
stated framed ceiling, and the underlying #304 decoder is unchanged.
The authenticated Ubuntu witness-only stage delivers `witnessed-2.json`, then
receives the already-native-certified `seal-3.json` first and exact
`witness-3-request.json` last, then conditionally returns `witnessed-3.json`.
Only the new #320 owner witness-only launcher is suitable; the old broad
owner entry signs a grant and must **not** be used.

The adapter compares every one of the four current positive RO reports against
the prior independently reviewed per-seat canonical journal and identity pins
before transporting the cohort digest. Fresh H2 and conditional H3 are
natively replayed/authenticated, and actual H3 proof and four receipt pins
are required by the underlying #310/#317. Verify STOP/cleanup independently.
No early partial-success conclusion and no rerun after ambiguity.

Three sanitized source tests passed (exact external raw approval, explicit
four-seat independent journal match, native/authorized STOP minimum). The
new NativeContext constructor/callbacks were not run with private stock inputs
in this task. #316 is the separate successful stock + local SSH proof, not
the live EICE/provider trust integration. No AWS, private state or vault read.
