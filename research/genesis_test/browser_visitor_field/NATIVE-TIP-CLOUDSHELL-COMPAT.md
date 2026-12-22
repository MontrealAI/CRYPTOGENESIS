# Exact original native tip and existing CloudShell console credential chain

The original block identifier is exactly `[0-9a-f]{96}:[0-9a-f]{96}`. It
is not a SHA-256 file/config/transaction pin. The planner and coordinator
inspect-H3 CLI now use that exact native shape without hashing it again.
Original runtime, pending native transaction SHA, witness byte pins and
original bindings retain their existing checks.

When the independently pinned private AWS configuration sets `profile:null`,
the actual AWS CLI invokes its existing CloudShell console-provider chain with
**no --profile** and does not inherit a named profile override. Account/ARN
from STS are still independently matched to the expected private pins on both
provider reads. EC2/EICE/Scheduler still use Ohio and Free Tier readback uses
Virginia. No extracted keys, extra IAM permission, or new profile are needed.
A named profile remains supported only when previously approved and explicitly
pinned; it cannot be set on the operator CLI.

The EICE SSH client still requires that its exact existing private key be
authorized on the exact host. This patch does not call or configure
SendSSHPublicKey. If the actual prior route depends on ephemeral EIC rather
than a currently authorized key, verify that original scoped EIC bootstrap,
exact association, OS user and allowed lifetime. Do not substitute a permanent
authorized key or assume SSH works merely because EICE accepted OpenTunnel.

`test_native_composite_tip_in_stock.py` runs the exact pinned four-stock
#310/#315 disposable scenario and also verifies a composite H2 actual native
output is accepted unchanged while a SHA substitution, missing/extra colon
and uppercase result are rejected. It printed no tip bytes or operating IDs.
Elapsed run exited 0 including 4/4 durable test H3, unchanged strict #304
decoder, zero cold re-admissions and 10,000 TEST conserved. No actual AWS,
private authority, operational state or custody accessed.

    "$KIT/python/bin/python3.12" -ISB test_native_composite_tip_in_stock.py \
      "$KIT" "$STOCK_CONTROLLER" "$WAL_SOURCE" "$STRICT_304"

The underlying fixture, dependency exact pins and scratch constraints are
unchanged from `PENDING-REMOTE-STOCK.md`. The source-only sole-operator fake
AWS tests also passed against the compatibility change.
