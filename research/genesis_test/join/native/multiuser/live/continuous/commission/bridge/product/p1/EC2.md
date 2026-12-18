# SOVEREIGN Ω NODE ∞ · P1 private EC2 commissioning

**HOLD for public access.** The Founder controls AWS. P1 is an unsigned historical
TEST observer candidate, with no live writes, public gateway, automatic boot
service or validator role. Use a fresh, signer-free Ubuntu 24.04 x86-64 guest.
No AWS credentials, validator keys, wallet material or production chain directories
are required. Keep transport keys and addresses private.

## 1. Before launch

* Open [Billing](https://console.aws.amazon.com/billing/home) and confirm Free
  account plan, remaining credits and expiry. The Founder reported US$100 and
  June 18, 2027. The earlier of credit exhaustion and actual plan expiry applies.
  Stop if coverage or Free Plan status is uncertain. Never upgrade for this test.
  Account-specific eligibility has not been verified. Check compute, public IPv4,
  encrypted storage, data transfer, monitoring, snapshots and retained resources.
  [AWS plan terms](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans.html).
* In Ohio (us-east-2) confirm SOVEREIGN-OMEGA-NODE-00001, Ubuntu Server
  24.04 LTS x86-64, t3.small, two vCPUs, 2 GiB, Standard CPU credits,
  encrypted 20 GiB gp3 and the Founder key. Use SSH TCP 22 only from the
  Founder's current egress IP /32. Never allow public SSH or application ports.
  Do not expose 39101, 39102, 443 or the home router. Keep a fixed end time.
* Obtain the private archive via the Founder handoff. Compare its complete hash
  with this pinned record and an independent trusted copy. There is no publisher
  signature. A matching checksum alone cannot establish publisher identity.
  Do not proceed if a signed release is required or trust is unresolved.

## 2. Copy from the Mac after launching

Download to Downloads. Replace only the two values in single quotes. Check the
EC2 instance system log host fingerprint against the first SSH prompt before
accepting. Stop on a mismatch. Keep the private key on the Mac.
[AWS connection prerequisites](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/connection-prereqs-general.html).

~~~sh
cd "$HOME/Downloads"
F=SOVEREIGN-NODE-P1-PRIVATE-TEST-UNSIGNED.tar.gz
H=be1c2ad1b8d2846f7d8c5f35d27e5cec31c403007220d48edeb9e507fae28961
HOST='EC2_PUBLIC_DNS'
KEY='ABSOLUTE_PATH_TO_FOUNDER_PEM'
chmod 400 "$KEY"
printf '%s  %s\n' "$H" "$F" | shasum -a 256 -c - &&
ssh -o IdentitiesOnly=yes -i "$KEY" "ubuntu@$HOST" 'uname -m; python3.12 -V; df -h "$HOME"; free -h; nproc' &&
scp -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -i "$KEY" "$F" "ubuntu@$HOST:~/"
~~~

Require OK, x86_64, Python 3.12, two CPUs and adequate free space. Allow at
least 2 GiB free for staging, copies and the test archive. Check the actual
instance settings in EC2. The operating system reports usable memory.

~~~sh
ssh -o StrictHostKeyChecking=yes -o IdentitiesOnly=yes -i "$KEY" "ubuntu@$HOST"
~~~

## 3. On Ubuntu, verify and install offline

No sudo, package manager, remote install script or firewall change. Run this
block once in a clean account. An existing staging directory stops the command.

~~~sh
(
set -eu
umask 077
cd "$HOME"
F=SOVEREIGN-NODE-P1-PRIVATE-TEST-UNSIGNED.tar.gz
H=be1c2ad1b8d2846f7d8c5f35d27e5cec31c403007220d48edeb9e507fae28961
printf '%s  %s\n' "$H" "$F" | sha256sum -c -
mkdir -m 700 p1-review
tar --no-same-owner -xzf "$F" -C p1-review
cd p1-review/NODE-P1
printf '%s  FILES.sha256\n' a824a7ee1c8a58128e2cc685fb836ec8870390085bf3c6aea06c62de30e26a57 | sha256sum -c -
sha256sum --quiet -c FILES.sha256
bash install
"$HOME/.local/opt/sovereign-test-p1/nodectl" status
)
~~~

Expect the two OK checks, transport, relay, meter and h13 replay passes,
then **PASS • OFFLINE • TEST ONLY**, **Installed offline** and **Offline**.
Freshness and physical outage flags are false. If any command fails stop here.
Recheck with the installed nodectl check. Leave sharing closed. No systemd
service is installed. This concludes the offline EC2 check.

## 4. Only for an authorized private connection

The installed chain is never a test fixture. Use a separate Debian export
account without signer access, with Python 3.12 and the same verified package.
Copy the archive securely to its home and repeat step 3. Leave the validator
processes, timers, databases and ports untouched. A fresh Debian 13 machine
with only Python 3.13 does not meet this package's runtime requirement.

Obtain from the chain custodian a **closed public-only Archive copy** and
independently authenticated binding.json with exactly profile, pins and
target (existing certified chain, height, tip and link). No SQLite WAL,
live database, private snapshot, substitute Genesis or fixture pins.
The adapter accepts this repository's one-transaction-per-block format only.
If that export or an independent target is unavailable, stop. Do not guess.

On Debian, put the approved inputs at ~/public-copy.sqlite and ~/binding.json.

~~~sh
N="$HOME/.local/opt/sovereign-test-p1/nodectl"
"$N" export "$HOME/public-copy.sqlite" "$HOME/binding.json" "$HOME/p1-export"
"$N" enroll
cp "$HOME/p1-export/binding.json" "$HOME/.sovereign-private-test/"
cp -R "$HOME/p1-export/rows" "$HOME/.sovereign-private-test/"
~~~

On EC2, copy only the independently authenticated binding.json into the
ubuntu home via the Founder channel. Never copy the Debian archive or keys.

~~~sh
N="$HOME/.local/opt/sovereign-test-p1/nodectl"
"$N" enroll
cp "$HOME/binding.json" "$HOME/.sovereign-private-test/"
sha256sum "$HOME/.sovereign-private-test/binding.json"
~~~

Keep both public peer IDs and the binding digest in a separate trusted record.
Enrollment is one-time. Never erase state to renew a window.

### Restricted SSH route

Use a dedicated, already authorized forwarding account named sovfeed on EC2
with a dedicated public key from the Debian export account. Do not reuse the
Founder's key. The operator must provision and validate the SSH policy before
the trial. These are the required effective sshd settings for that account.
No changes to the Founder account. Keep a recovery session open when
administering SSH. Check with sshd -t and sshd -T -C before applying changes.

~~~text
Match User sovfeed
    AuthenticationMethods publickey
    AllowTcpForwarding local
    PermitOpen 127.0.0.1:39101
    AllowStreamLocalForwarding no
    AllowAgentForwarding no
    X11Forwarding no
    PermitTTY no
    PermitTunnel no
    MaxSessions 0
Match all
~~~

Allow TCP 22 only from the approved /32 addresses. If the Debian egress IP
differs from the Founder's, authorize its exact /32 privately for the trial
only. Do not open any inbound home port. Validate the EC2 host key independently
and pin it in Debian's ~/.ssh/known_hosts. Keep the dedicated private key at
~/.ssh/sovfeed on Debian only. If any prerequisite is missing, keep HOLD.

### Timed catch-up

Choose one approved UTC end (ISO 8601 with Z, less than 30 minutes away).
Use the same end on both machines. Replace the quoted values on each host.
Choose the number of MiB precharges for the approved height and retry allowance,
minimum four per block on each side, maximum 8192. This is an application
quota. Enforce a separate total traffic cutoff and verify clock synchronization.
Do not start if the host and cost limits are unconfirmed.

~~~sh
N="$HOME/.local/opt/sovereign-test-p1/nodectl"
ROLE='observer'
REMOTE='OTHER_HOST_PUBLIC_PEER_ID'
PIN='INDEPENDENT_BINDING_SHA256'
END='APPROVED_UTC_END'
UNITS='APPROVED_MIB_PRECHARGES'
"$N" plan "$ROLE" "$REMOTE" "$PIN" "$END" "$UNITS"
~~~

Use observer on EC2 and source on Debian. Check each printed plan against its
approval and keep the two resulting hashes independently. On EC2 first run
the following, using its own plan hash.

~~~sh
"$N" run 'EC2_PLAN_SHA256' empty
~~~

Expect LOOPBACK ONLY. On Debian, in a separate terminal, start the forward.

~~~sh
HOST='EC2_PUBLIC_DNS'
ssh -F /dev/null -NT -o StrictHostKeyChecking=yes -o IdentitiesOnly=yes \
  -o ExitOnForwardFailure=yes -o ServerAliveInterval=15 -o ServerAliveCountMax=2 \
  -i "$HOME/.ssh/sovfeed" -L 127.0.0.1:39102:127.0.0.1:39101 "sovfeed@$HOST"
~~~

In the original Debian shell run the following.

~~~sh
"$N" run 'DEBIAN_PLAN_SHA256' empty
~~~

Expect OUTBOUND ONLY, Peer connected and increasing verified heights on EC2.
If the SSH process exits, restart that same forward within the original window.
The NODE retries the pinned peer. It does not recreate SSH credentials or
restart SSH itself. Confirm TARGET VERIFIED on EC2 and compare the complete
floor against the independent target. This is a historical catch-up window.
It does not follow future payments beyond the approved tip.

## 5. Stop, rollback and cost closeout

End SSH forwarding with Ctrl-C. From a second shell on both hosts run

~~~sh
N="$HOME/.local/opt/sovereign-test-p1/nodectl"
"$N" stop
"$N" status
ss -ltn '( sport = :39101 or sport = :39102 )'
~~~

Require Revoked and Offline and no matching socket. If shutdown fails withdraw
the SSH route and stop the guest. Remove the temporary access rule and revoke
the forwarding key. Preserve the floor, databases, plan and transport identity
privately. Never publish those files. For an interrupted process before
revocation, replace empty with the independently retained last floor hash.
Do not resume after STOP or expiry. A floor mismatch requires offline review.
Quarantine the program after stopping by renaming ~/.local/opt/sovereign-test-p1
to a unique unused path. Never restore older chain state. Stop EC2, check
remaining volumes, snapshots, IPs, logs and Billing. Stopping alone does not
remove retained resources. The Founder decides any irreversible deletion.

## Français

Essai privé uniquement. Vérifier le forfait gratuit, la date limite et les
empreintes avant toute installation. Autoriser uniquement SSH depuis les
adresses approuvées. Le premier contrôle se termine hors ligne à l’étape 3.
Debian établit la connexion sortante. Aucune clé de validateur sur AWS.
La vérification d’une archive ne prouve pas un nouveau paiement. À l’arrêt,
fermer le tunnel, exécuter nodectl stop sur les deux hôtes, confirmer la
fermeture et vérifier les ressources AWS restantes.
