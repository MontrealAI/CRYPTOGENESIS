# Private TEST qualification • HOLD

Integration lead is the Codex session maintaining #184. Record build evidence in #188.
No deployment, signature, custody assignment or opening follows from this branch.

## Actual download

Use a clean isolated Ubuntu 24.04 x86-64 non-root account. Obtain the actual
release archive and signature. Independently verify publisher authorization,
key fingerprint, scope and revocation status before creating the trusted allowed
signers file. Never use key material supplied solely by the archive. Record
the OS image and immutable release URL separately. Run from the reviewed source

    timeout 120 python3 -IB check_download.py "$ARCHIVE" --signature "$SIG" --allowed-signers "$TRUSTED" --publisher "$IDENTITY"

The old B1 digest is pinned. A changed package requires new review and a new pin.
The --review-only option skips platform and signature verification and executes
the pinned candidate. Only use inside an isolated laboratory. No result in this
mode qualifies the release. This tests local HTTP, not browser HTTPS.

## Conditional Founder console sequence

Keep EC2 off until private GO. In Billing and Cost Management verify active Free
account plan, expiry, remaining credits and eligibility for all selected resources.
Stop on a paid plan, upgrade prompt, uncertain coverage or insufficient balance.
In the console select Ohio (us-east-2), EC2, Instances, Launch instances.
Select the prepared configuration only once. Confirm name SOVEREIGN-OMEGA-NODE-00001,
Canonical Ubuntu Server 24.04 LTS x86-64, t3.small and the Founder SSH key pair.
Under Network settings limit inbound SSH TCP 22 to the current Founder address
only. No other inbound rules. Confirm the required Internet route. Under storage
check a single 20 GiB encrypted gp3 volume. In Advanced details confirm CPU
credits Standard, shutdown behavior Stop and no automatic restart or user data.
Review all settings, one instance only. Only the Founder clicks Launch instance.
Verify the instance ID and host fingerprint independently. Follow ../COMMISSION.md
after authentication. No peers or public ingress during the ten-minute window.
Record EC2 Standard credit balance before and after in Monitoring, guest CPU,
memory peak, disk and interface deltas. Catch-up requires a separate approved
metered session. Never switch to Unlimited. Stop from Instance state, Stop instance,
verify stopped and review retained volume credits. Stop does not delete storage.

## Proposed sponsor policy • no Genesis allocation change

Use one dedicated non-AWS sponsor and exactly 100 TEST per fresh native
sponsor_account with fee 14. Initial limit 80 total precharges, 10 per rolling
24 hours, 60 seconds apart. Maximum debit 9120 of 9799 leaves 679. No automatic
refill. No claim of one grant per person. Each funded account can send at most
91 in its first transfer at fee 9 without other credits.

Run python3 -IB allowance.py to exercise the isolated accounting model.
This is a local precharge primitive, not a faucet or a signing service. It
assumes trusted UTC, canonical identity and policy digests, one durable database
and independent rollback protection. Never create a new database to recover.
Only after approved initialization may a separate signer validate amount, fee,
network, keys and nonce, persist the signed intent before delivery, and reconcile
the original transaction ID against native finality after interruptions.
Pending consumes budget. No re-sign on timeout. No signing keys on the gateway.

## Evidence still required

Witness each first visit and return using a cellular physical iPhone and independent
desktop. Record public build hashes and redacted receipt references, never keys.
Below quorum require Pending. Withdraw the first gateway, then all AWS services,
and certify new distinct transfers via the replacement, checking fees and sponsor
nonces exactly once. Restore on another device and verify history and fresh balance
from a surviving independent proof store. Repeat the next day. Contracts, NFTs and
tokens remain separately disabled pending native authorization, refusal tests,
live certification and independent replay. No initialization or public opening.
