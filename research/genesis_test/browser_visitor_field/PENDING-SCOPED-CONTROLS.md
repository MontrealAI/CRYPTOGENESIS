# One-command exact STOP/egress controls apply

Use only from the already-authorized Mac Studio AWS control session with its existing signed-in CloudShell identity; do not copy credentials or use Ubuntu as the cloud controller. The standalone wrapper measures the real host AWS CLI and uses the exact console default credential chain. It has no Start path and does not replace the existing one-start runner. It is publicly source-only. All operational spec, receipts, assembly outputs and authority remain private.

Prepare one owned 0600 spec, with exact command-side identities and independent pins, in existing private area. The synthetic test fixture is the complete input schema:
- assembler_input: existing assembler's one input shape, **without aws_raw and without network.egress_rule**, because readback supplies those. Seat mappings/native evidence are still independently verified by the operator.
- aws_bin/aws_sha: absolute canonical existing real AWS executable and measured bytes.
- expected: exact account, operator_sha = SHA256 of canonical object {"operator": IAM/STS ARN}, and baseline_egress/baseline_ingress = SHA256 of the two known raw SecurityGroupRules lists sorted by SecurityGroupRuleId, including all previously observed rows. They are separately pinned, not blindly regenerated from a changed baseline.
- controls: already existing active Scheduler group, exact existing roles for STOP and cleanup (may be the same if previously approved), and existing planned exact UTC minute epoch schedule_at. Require the named one-time minute after the native guest stop and its full minute ending inside the prior authorized cutoff. No role/group changes, DNS, extra host or ingress.
- work: existing owned 0700 private scratch run directory, not /run. Contains one durable one-use control claim, returned rule ID pin and input bytes. Do not reuse on failure or delete them to force a retry.

Read-only proof ("preview" runs the fixed AWS read commands, not a dry mock on the operator machine):

    python3 -ISB pending_controls_apply.py preview --input /PRIVATE/spec.json --input-sha SPEC_RAW_SHA

Only existing external authorization may supply controls authority. It must be owned 0600, independently verified and raw pinned, with keys schema ("community-00001-controls-only/1"), spec_raw_sha, decision (64-hex verified decision hash, not a URL), not_before, expires matching exact approved cutoff, arm_exact_controls:true, may_start:false. It must already authorize these exact writes; the tool cannot create authority or activate AWS. If confirmed:

    python3 -ISB pending_controls_apply.py arm --input /PRIVATE/spec.json --input-sha SPEC_RAW_SHA \
      --authority /PRIVATE/controls-authority.json --authority-sha CONTROLS_AUTHORITY_RAW_SHA

This arms STOP of the exact four already-existing validators **first**, places one run-attributed EICE endpoint SG **egress** TCP/22 to the existing validator SG by reference, and arms removal of that exact returned rule. It reads current scope back and runs the existing assembler's pure plan validation. Outputs canonical actual plan SHA then raw assembler-input.json SHA. It neither starts a host nor touches preexisting validator ingress. If a command is ambiguous, independent readback discovers only this run's exact marked scope and may remove only proven attached objects while all five remain stopped. A HOLD is not a clean closeout. Confirm no outstanding controls in the same session; never reuse the claim.

Feed WORK/assembler-input.json and its printed SHA into the published offline assembler. Bring the exact resulting plan digest to its separately verified active decision; pure controls authority cannot stand in for a decision over a not-yet-known rule ID. Then use the existing source-pinned one-start boot allocator + dual-provider native preflight/active runner. Do not expose provider responses or private plan contents in GitHub or chat. Rechecking raw current auth immediately before activating remains mandatory.

Same exact signed-scope cleanup command, also usable after the approved window once all five are independently verified stopped; can remove leftover schedules already harmless after authorized STOP:

    python3 -ISB pending_controls_apply.py cleanup --input /PRIVATE/spec.json --input-sha SPEC_RAW_SHA \
      --authority /PRIVATE/controls-authority.json --authority-sha CONTROLS_AUTHORITY_RAW_SHA

Cleanup refuses if any instance is running. During or after ambiguous Start, use the existing independently armed STOP or the existing exact active-run STOP/readback path. Do not repurpose this cleanup-only wrapper as a recovery Start/Stop engine. Only the exact temporary egress and two schedules are eligible for cleanup.

Official AWS command references: [CreateSchedule](https://docs.aws.amazon.com/cli/latest/reference/scheduler/create-schedule.html), [GetSchedule](https://docs.aws.amazon.com/cli/latest/reference/scheduler/get-schedule.html), [AuthorizeSecurityGroupEgress](https://docs.aws.amazon.com/cli/latest/reference/ec2/authorize-security-group-egress.html), [RevokeSecurityGroupEgress](https://docs.aws.amazon.com/cli/latest/reference/ec2/revoke-security-group-egress.html).

Synthetic workflow: PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v test_pending_controls_apply. Injection stays inside the test harness; the production entrypoint always uses the independently measured real local CLI. No live AWS call was performed in engineering qualification.
