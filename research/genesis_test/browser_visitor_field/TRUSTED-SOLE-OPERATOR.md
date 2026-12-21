# Measured sole operator: read-only preflight, explicit recovery, independent STOP

This source does not activate anything. Two distinct types of evidence are
separate: (1) seven pseudodata read-only/provider/cleanup tests; (2) actual
bundled Linux x86-64 Python `-ISB` startup smoke of five fixed entrypoints and
the #322 native context, with no network, mount, signer or original reads.

## Run only on the existing Mac-controlled authorized Linux route

Stage a dedicated source directory with precisely the Python files enumerated
by `trusted_sole_operator.MODULES`, all externally expected source digests,
directory without write mode bits and files without write mode bits. This
immutable staging folder is distinct from any original data disk or OS setup.
The root caller independently pins the exact private bundle bytes and existing
AWS CLI executable file. It uses only the previously authorized existing
named AWS profile/context; no credential export, extra permissions, new user,
resource creation or plan upgrade. The code does not expect an outside approver.

The private mode-0600 bundle has exact fields:
- `schema: "community-00001-sole-operator/1"`;
- `package: {directory,sources,aws_binary,aws_sha}`, where `sources` is the
  full expected source leaf → raw SHA-256 inventory;
- `inputs`: five named mode-0600 files `plan,aws_private,authority,cost,boot`,
  each `{path,raw_sha}`. Use exact #317/#321 plan and execution config and
  the externally verified already-authorized Founder bytes—not a fixture.
  The approval selects the one actual pending recovery and does not approve
  new submissions, signers elsewhere, public opening or spend.
- `native`: exact pinned #322 `{kit,stock_sources,stock_source_pins,
  prerequisites,controller_dir,review_sha,observation_sha,guest_stop}`.
  This kit must be the authenticated original #295 Linux x86-64 stock
  distribution, not host/macOS Python.
- `courier`: existing private Mac↔Ubuntu stage path, `claims`: persistent
  private root-side claim directory; both outside original volumes.

Cost file fields: `schema: "existing-four-Free-Plan-recovery/1", plan_sha,
account, max_CAD_cents: 0, minimum_USD_credit_cents, approved_through,
existing_validators_only: true, gateway_off: true, no_plan_upgrade: true`.
The amount is the independently checked existing envelope's USD credit
requirement, not a new usage/time cap. The canonical digest equals
`aws_private.coverage_pin`. Each of the two separate authenticated readbacks
calls the [AWS Free Tier plan-state API](https://docs.aws.amazon.com/cli/latest/reference/freetier/get-account-plan-state.html)
via the [documented us-east-1 endpoint](https://docs.aws.amazon.com/general/latest/gr/billing.html);
require the exact account, FREE/ACTIVE, sufficient remaining USD credit for
the pinned envelope and expiry strictly later than approved STOP. EC2,
EICE and the Scheduler remain pinned to Ohio. This validates the current
Free Plan contract and scoped spend envelope, not final billing reconciliation.

Boot file fields: `schema: "original-validator-boot-profile/1", plan_sha,
baseline, selected`. Both maps have exactly four seats with `{image,root}`
pinned to actual AWS AMI and root volume, distinct from original data volumes.
An unexpected live image or root always refuses. Even a privately pinned,
authorized fallback requires a fresh signer-free native H1/H2 replay before
Start and the fresh original-guest RO replay/observation on that boot before
the Ubuntu H2 renewal and any writable mount. A digest match is not a waiver.

### Minimal invocation

    "$KIT/python/bin/python3.12" -ISB "$SOURCE/trusted_sole_operator.py" preflight --private-bundle "$BUNDLE" --independent-bundle-sha256 "$INDEPENDENT_BUNDLE_SHA"
    "$KIT/python/bin/python3.12" -ISB "$SOURCE/trusted_sole_operator.py" run --private-bundle "$BUNDLE" --independent-bundle-sha256 "$INDEPENDENT_BUNDLE_SHA"

`preflight` reads provider state twice using the authenticated pinned AWS
CLI, compares normalized exact original hosts/volumes/image and schedules,
verifies the no-spend pin twice, then independently stock-replays the
retained public H2. No instances start and no records are claimed.
`run` repeats the same checks under the existing approval, then drives
#317/#322, #321 exact four scope, independent STOP + only the one temporary
egress removal, and the #320 witness-only private delivery. The two CLI
readbacks are separate actual executions, not two copies of one result, a
guest attestation, a console echo, or a second human. Challenge-bound receipts
are held in-process and consumed once. Timing and exact normalized scope must
agree; any missing read, boot/destination/rule mismatch, changed journal,
unverified authority, absent owner proof, or uncertain STOP is HOLD. Existing
owner Ubuntu participation is still required to deliver fresh H2 and
conditional exact H3 through the authorized courier. Never resubmit.

## Direct `-ISB` boot order fixed

The stdlib-only helper authenticates exact stock manifest
37f2353edfda06836a31ecbe85010a95e59892dd131a18ef1edb5b5642a15626 and all 1,448
file digests and the bundled interpreter. Only then does it add the one known
`candidate/baseline` path, checking exact ordinary `cryptogenesis` package
and stock `qualification` namespace. No PYTHONPATH or host-interpreter
fallback, no changed stock code. Direct guest, stage, courier, owner and
observer commands now check this before operational imports. The sole operator
does so before importing #318/#322. The #322 module also binds the baseline
before native dependencies during a direct bundled isolated import.

    ./test_stock_isolated_startup.sh "$KIT" "$SOURCE"

The five exact inactive direct commands and direct Mac native-context import
passed with actual authenticated bundled Python; host Python uniformly refused
before any native import. An invalid PYTHONPATH had no effect. Tests did not
exercise deployed login, actual AWS, writable original volumes or custody.

    python3 -B -m unittest -v test_trusted_sole_operator

Seven source tests passed using pseudodata/fake CLI responses, including two
separate probe sequences, changed second scope refusal, single-use receipts,
paid/inactive/insufficient-credit/expiry refusal, pinned image mismatch refusal,
mandatory fallback signer-free preflight and dual START/STOP closeout with the
exact simulated temporary egress cleanup.
