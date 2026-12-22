# Exact-four Mac Studio AWS EICE provider binding (TEST source)

No cloud call was made while developing/testing this package. Seven source tests
over fake AWS/SSH pass. Do not run without the separate #317 authority,
independently reviewed private config and a measured guest executable.

This adapter supplies concrete exact CLI argv for STS caller identity, EC2
instance/volume/EICE endpoint readbacks, EventBridge Scheduler readback, Start
and Stop of the same four existing validators, and revocation of the **one** pinned temporary TCP/22 egress rule from the EICE
endpoint security group to the validator group by reference. Validator ingress
from that endpoint is existing baseline and is observed read-only. Never call
revoke-security-group-ingress or include the validator group in cleanup. It creates no infrastructure,
users, keys, access rules or schedules and never starts or stops the gateway.
The gateway is included only in readback. SSH uses only existing credentials
and four explicit Ed25519 host key pins, one existing EICE route, native TLS
verification, explicit credential path, no ssh config/control socket/agent
inheritance, no PTY, no forwarding, one fixed remote command.

Use primary AWS reference for [open-tunnel](https://docs.aws.amazon.com/cli/latest/reference/ec2-instance-connect/open-tunnel.html),
[endpoint readback](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-instance-connect-endpoints.html),
[Scheduler readback](https://docs.aws.amazon.com/cli/latest/reference/scheduler/get-schedule.html),
and [rule readback](https://docs.aws.amazon.com/cli/latest/reference/ec2/describe-security-group-rules.html),
and [revoke egress by rule ID](https://docs.aws.amazon.com/cli/latest/reference/ec2/revoke-security-group-egress.html).
Schedules must already be armed and their independently reviewed roles
restricted; the adapter pins and verifies full action/role schedule input and
exact target sets. It does not create a role or assume that IAM trust can be
inferred from the role ARN. No new operational time cap is introduced beyond
the EICE service maximum and exact approved AWS/native witness boundaries.

## Operator wiring and unimplemented deployment component

The Mac trusted controller binds `AwsEice(plan, private_config, absolute_aws,
private_config_sha=..., coverage_verified=..., authenticated_observer=...,
scoped_mutation_proof=..., verify_mutation_proof=...)`. Independently pin the
exact private config JSON as canonical SHA-256, verified external authority
and the provider readback signing/verification trust path. The verified C$0
receipt needs fresh challenge-bound operator evidence; the adapter does not
assume price or spend policy from the AWS response alone. Use the existing
role, only allow already reviewed temporary EICE rules, and preserve existing
schedules until verified closeout. Preflight is read only.

The public tree does not contain #299's historical private
`bootstrap-restore-seats-r4.sh`, `cloud-resume-channel.sh`, or
`guest-resume.sh`. The documented historical active path is clean H2 only
and explicitly rejects pending/active journal state. It is not the executable
required here. The measured installation at
`/opt/sovereign/pending-recovery-guest` must implement the following fixed
contract, with no arbitrary line/argv interpreter:

1. Mount that existing original volume RO under the bound exclusive provider +
   guest lease, check #308 and emit **one** length-framed current readiness:
   `{"event":"fenced-original-ro","seat":SEAT,"run":RUN_SHA,"identity":EXACT_SEAT_PIN_MAP}`.
   Retain the same original device fence without loading the stock signer.
2. Await the private, independently authenticated, measured staged exact scope
   and current witness. On the **same stdout/stdin** hand the RO bridge to
   #314 `serve_authenticated_stdio(bridge,scope,scope_pin,claim_root,operator_pin_dir,control_frame_bytes,check_window)`.
   Its later PREPARE/ATTACH performs the four-report and one-use gating.
3. Scope delivery signature is
   `stage_scope_on_open_guests(plan, scope, owner_proof_bytes, sessions, window)`;
   exact four-report delivery signature is
   `independently_pin_four(plan, scope, reports, sessions, window) -> report_sha`.
   They are the existing authenticated private courier/operator staging path,
   never an arbitrary guest command. `validated_context(plan, owner_proof_bytes)`
   produces the measured native #310 input structure (listed in source);
   `read_witness_parts(plan, scope, seal, next_ledger, window)` returns exactly
   the two authorized current H3 approvals on the actual exact seal. No
   callback may synthesize or bypass these proofs.

`make_pending_hooks` passes the same persistent SSH handles into #317
open_fenced_ro/finish_exact, authenticates the #310 prerequisite scope before
delivery, runs #314 and synthesizes the #317 result only from the verified
native seal/checkpoint and four exact persisted receipts. The fixed installed
guest executable and exact Mac private courier/provider bindings are still
unqualified; #316 is real stock over localhost, not EICE.

    python3 -B -m unittest -v test_pending_aws_eice

Source SHA 779232f520f55c6a77795dd0a76d005decdc4319c4a3fc367e0a460e12f2b8ec;
test SHA a26116f4cf994f9520d6799e23c1c3708dc5793cb23e56d5b2139ec27b14f41a.

The #320 same-pipe composition was also re-run against this corrected fake
provider fixture (5/5). Wrong egress direction, destination, rule ID/action,
missing baseline ingress, or a changed live rule prevent cleanup mutation on
that rule. STOP remains pinned and independent. Re-observe baseline ingress and
exact egress absence at closeout. No AWS or actual networks were called to
test this change.
