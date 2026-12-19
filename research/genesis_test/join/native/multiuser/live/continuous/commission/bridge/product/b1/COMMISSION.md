# B1 · Founder private qualification only / Essai privé du fondateur

HOLD until publisher authentication. No public deployment. No validator,
chain or Debian input. On a trusted Linux review host run bash build.sh
with the exact reviewed P1 tarball path in an empty private working directory.
For local circuit qualification only, copy circuit.mjs beside the extracted
node in a throwaway copy. From that directory run

    HOME=$(mktemp -d) timeout 35 ./node circuit.mjs

Expect two echoes, then PERMISSION_DENIED and PASS. This uses loopback.
No direct link exists between the clients. No Internet claim.

## Conditional AWS steps · Keep EC2 off until private GO

1. Check active Free account plan, remaining credit and expiry in Billing.
   Stop if paid, insufficient, ineligible or uncertain. Never upgrade.
   On a trusted workstation independently authenticate publisher and key.
   Set ARCHIVE, SIG, TRUSTED and PUBLISHER as described in README.md.
   Require successful signature verification and the following digest.

       shasum -a 256 "$ARCHIVE"

   fc190e8124f7fda0a65d49a207de4bc328461696f7d1d18495cf13b08278b897

2. Founder launches only the prepared Ohio Ubuntu 24.04 x86-64 t3.small
   Standard, 20 GiB encrypted gp3. SSH only from Founder IP. No NODE or
   web ingress. Confirm the host fingerprint independently in EC2 console
   output before accepting it. Use a pinned SSH alias sov-b1 for ubuntu.
   Set a separate Founder reminder to stop EC2 within 30 minutes.
   From the workstation transfer the authenticated bytes.

       scp -o StrictHostKeyChecking=yes "$ARCHIVE" sov-b1:B1.tar.gz
       ssh -o StrictHostKeyChecking=yes sov-b1

3. On the fresh guest, run as ubuntu. Start with no authorized peers.
   This transient service requests 10 minutes, one CPU and 512 MiB.
   Require an active user systemd manager and working cgroup v2 limits.
   Stop on any error. No automatic startup or paid monitoring.

       (
       set -eu
       umask 077
       cd "$HOME"
       echo 'fc190e8124f7fda0a65d49a207de4bc328461696f7d1d18495cf13b08278b897  B1.tar.gz' | sha256sum -c -
       test ! -e B1
       test ! -e .sov-b1
       tar xzf B1.tar.gz
       cd B1
       sha256sum --quiet -c FILES.sha256
       ./nodectl init > "$HOME/b1-peer"
       test -s "$HOME/b1-peer"
       systemd-run --user --unit=sov-b1 -p MemoryMax=512M -p CPUQuota=100% -p TasksMax=64 -p RuntimeMaxSec=600 -p TimeoutStopSec=5 -p Restart=no "$PWD/nodectl" start "$(cat "$HOME/b1-peer")" 39101 39103 "$(($(date +%s)+600))"
       systemctl --user show sov-b1 -p ActiveState -p EffectiveMemoryMax -p CPUQuotaPerSecUSec -p RuntimeMaxUSec
       )

4. Keep the first login open. Check both listeners are loopback only with
   ss -lnt. Use the README SSH forward from a second workstation terminal.
   Expect network TEST, chain null, peers 0, relay true. Record private CPU,
   peak memory, disk and interface byte counts before and after the trial.
   No peer trial until an independent traffic budget is enforced.
5. Emergency stop from the guest using systemctl --user stop sov-b1
   followed by bash ~/B1/nodectl stop. Check listeners vanished. Close
   the tunnel. Stop EC2 in the console and verify stopped. Storage can
   consume credits while stopped. Preserve the encrypted identity and
   check Billing. Never terminate or erase the identity as rollback.
   Service expiry alone does not stop EC2.

## Proposed isolated TEST ceremony · requires separate approval

Use JOIN native PQ-only sustained rounds, validator replacement enabled.
Use four newly enrolled seat-a through seat-d authorities on four separate
non-AWS devices with independent operator custody, persistent signing journals
and no duplicated active keys. Three votes required. Three separate history
witnesses with threshold two and two-family policies. Four distinct governance
policies, no fixtures. All operators and public keys pending. No live key
material belongs here. Name SOVEREIGN Community TEST 00001, TEST zero decimals,
10,000 valueless units proposed, sponsor 9,799, two new test participants 100
each, recipient 1, fees 0. Registration fee 14, transfer fee 9. Sponsor is
off AWS and can fund only bounded TEST onboarding. Confirm the actual policy,
roster, allocations, chain ID, genesis digest and witness pin before signing.
Use new storage, network topics and browser origins. No private chain migration.
Do not instantiate before approval.

Public opening requires a bilingual HTTPS wallet, independent receipt and
balance verification, recovery, independent gateways and proof recovery,
fresh settlement with gateway A offline and a second payment after AWS
withdrawal. Contracts, NFTs and tokens remain disabled until individually
qualified. No public opening without separate Founder approval.
