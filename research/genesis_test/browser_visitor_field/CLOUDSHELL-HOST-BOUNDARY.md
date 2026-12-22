# Same-host CloudShell / isolated Ubuntu composition (TEST source)

AWS [supports Docker inside CloudShell](https://docs.aws.amazon.com/cloudshell/latest/userguide/working-with-aws-cloudshell.html#working-with-docker)
and AWS says the host's [CLI is already console-authenticated](https://docs.aws.amazon.com/cloudshell/latest/userguide/working-with-aws-cli.html).
AWS documents [OpenSSH's single-connection EICE ProxyCommand](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/connect-using-eice.html)
and [open-tunnel](https://docs.aws.amazon.com/cli/latest/reference/ec2-instance-connect/open-tunnel.html).
The local Unix bridge below is project code (not an AWS-managed tunnel broker);
its container deployment has not been tried against CloudShell in this test.

## What stays where

- Existing CloudShell AL2023 host: host AWS CLI and console credentials, real
  OpenSSH executable, exact-known-hosts and existing local SSH identity. The
  stdlib-only host broker can run on the existing host Python; it constructs
  only already approved exact CLI operations. No AWS or SSH credentials need
  to be given to the Ubuntu child. The already-approved EIC path temporarily
  publishes only the existing pinned public key to the exact existing seat.
- Pinned Ubuntu amd64 child: original #295 runtime and #324 sole controller;
  Docker network disabled, no home directory, host AWS environment, role
  endpoint, private identity or Docker socket mounted. Its tiny AWS and SSH
  clients transfer only a JSON operation selector and stdio pipe descriptors
  over one owner-only Unix SOCK_SEQPACKET endpoint. On the host, access is
  checked with SO_PEERCRED. No shell command string supplied by the child
  executes on the host: broker selects from exact argv or re-derives fixed
  host SSH using original config. The max EICE duration is clipped to actual
  remaining approved cutoff on the host, never extended.
- Only one host-side Start claim, fsynced and never removed. Read-only broker
  has **no** stop, start, cleanup or SSH authority. The externally authorized
  run broker accepts exact pinned prior Founder decision bytes and private
  immutable CloudShell scope. Additional destructive CLI, extra target,
  ingress revocation, credential export, key injection, arbitrary remote
  command and host-key/TLS bypass flags are not allowlisted. No credentials
  are returned. Independent scheduled STOP/egress cleanup is still required.

## Exact existing-CloudShell bootstrap

1. Verify exact already locally authenticated image and kit as in #323. Install
   none of these files onto an original volume. Stage broker and wrappers as
   read-only, independently pin their bytes, and create a fresh mode-0700
   **host-local** broker directory and existing root/host-local durable claim
   directory. Bind only the broker directory into the child at
   `/run/sole-aws-broker`. Host socket basename `control.sock`.
2. Owner-only host scope file (0600, independently raw-file pinned) fields:
   `run,plan_sha,profile,not_before,stop,instances,gateway,volumes,endpoint,
   eice_group,validator_group,egress_rule,schedules,zones,client_aws,host_aws,
   client_hosts,host_hosts,host_hosts_sha,client_identity_marker,host_identity,
   host_public_key,host_public_key_sha,host_aws_sha,peer_uid`. Four exact seat→instance IDs and ordered
   seat-a..d original volume IDs, one fixed egress rule, one existing EICE and
   named prearmed exact STOP+cleanup schedules and four exact already verified
   Ohio availability zones; no aliases. `profile:null`
   uses the original CloudShell default console chain without `--profile`.
   Match exact STS account/ARN and #323 dual provider receipts. Prime host
   pinned known-hosts with independently verified original fingerprints only
   (not network first-use). `client_hosts` is the matching **public** host
   key pin file; `client_identity_marker` is a mode-0600 inert marker, never
   a private key. Ubuntu provider config `identity_file` points to that marker
   for argv construction only, and `known_hosts` points to the public pins.
   Its `aws_binary` points to the pinned client wrapper, e.g. `/bridge-client/aws`;
   its measured package SHA must pin that wrapper. The actual existing SSH
   identity path and matching approved ephemeral EIC public key/raw hash appear
   only in the host scope. Verify host and client
   settings agree except for these deliberate host-private path separations.
3. Run the host broker in the existing CloudShell session:

       python3 CLOUDSHELL_HOST_BRIDGE.py broker --scope PRIVATE_SCOPE \
           --scope-sha INDEPENDENT_SCOPE_PIN --socket PRIVATE_SOCKET_DIR/control.sock \
           --claims PERSISTENT_PRIVATE_HOST_CLAIMS

   That is **read-only**. Only for the exact already-approved active run,
   add `--approval PRIVATE_APPROVAL --approval-sha INDEPENDENT_APPROVAL_PIN`
   on host and separately pin the approval in the #323/#324 Ubuntu private bundle.
   Do not switch mode based on the container's input. Same UID
   only; run Ubuntu with `--user "$(id -u):$(id -g)"`. No user-namespace or
   privilege workaround if the verified host/container UID cannot access
   the existing owner-private socket.
4. Run the previously pinned amd64 Ubuntu image under `docker run --rm
   --platform linux/amd64 --network none --read-only --cap-drop ALL
   --security-opt no-new-privileges`, using only exact read-only binds for
   kit, measured source, this bridge source, wrapper scripts and immutable
   private **noncredential** input files, plus the broker socket directory
   and explicitly needed exact host-local writable controller claim/evidence
   and authenticated courier directories. Bind the pinned AWS wrapper to
   `/bridge-client/aws` and SSH wrapper to the child's `/usr/bin/ssh` (both
   read-only). Supply only `CLOUDSHELL_RUN_PIN` as the matching nonsecret run
   digest, not AWS environment variables. An example supported Docker bind
   syntax is `--mount type=bind,src=ABS_HOST_PATH,dst=ABS_CONTAINER_PATH,readonly`.
   Use the measured source's regular sole controller
   `trusted_sole_operator.py preflight --private-bundle ... --independent-bundle-sha256 ...`
   before considering the already authorized `run`. Do not add a live timer
   or user interaction solely to support the bridge.
5. Verify the same Mac-controlled CloudShell session still has actual
   authenticated STS/Free plan readbacks and one exact strict EICE connection
   without exporting credentials. **Do not start the original four merely to
   test AWS identity**. Require the actual approved STOP/rule cleanup and
   fresh exact signer-free H2 native replay; if an image/config has changed,
   #324 still replays rather than waives. Mainnet/public access stays off.

## Exact unresolved field prerequisites

This is a source composition, not confirmation that the user's AWS environment
has the needed authenticated SSH authorization at launch. EICE
OpenTunnel and SSH authorization are separate. The host reproduces the previously verified ephemeral
[SendSSHPublicKey](https://docs.aws.amazon.com/cli/latest/reference/ec2-instance-connect/send-ssh-public-key.html)
route immediately before each fixed seat-bound guest/stage SSH connection only,
after the durable Start claim. It checks AWS `Success:true`, uses the exact
existing Ubuntu OS user, approved unchanged public key and original AZ, and
then invokes strict SSH immediately. This AWS authorization lasts 60 seconds
for initiating a connection; it does not turn into an `authorized_keys` edit
or extend existing EICE/STOP boundaries. The container cannot request the API
directly and no key is generated. Do not install a persistent key, switch roles
or broaden access if the previously scoped EIC authorization refuses.

The public tree contains the two fixed guest program launchers and source
(#319/#320), not a full measured privileged boot/root deployment installer.
Use the original already verified bootstrap/package delivery on the old
root disk or independently pin a new root-only staging action. Original data
disks remain unmounted or RO while staging. The previous historical scripts
`bootstrap-restore-seats-r4.sh`, `cloud-resume-channel.sh`,
`guest-resume.sh` were private and the old active H2 path rejects pending state;
do not turn their clean-floor active entrypoint into a substitute. If fixed
guest files, privilege, actual existing EIC identity authorization or CloudShell
socket/UID constraints cannot be verified, HOLD. No ad-hoc SSH/config changes.

## Synthetic evidence

    python3 -B -m unittest -v test_cloudshell_host_bridge

Six tests passed: existing default profile with exact approved read argv,
exact mutation scopes/current deadline, durable no-reopen Start, exact ephemeral EIC key/user/seat and signed-window gate, exact host
SSH reconstruction (no false commands/host pin bypass and real cutoff
clipping), and an actual AF_UNIX descriptor transfer of binary bytes to a
local `cat` pseudoprocess. This is not a real CloudShell/Docker/EICE run.

Host source SHA b07aeadbe2f79edb10998d65d73616f41222765eb1f8f802b74904d80409f282.
Tests SHA 48a01479baa1a5319a165ac1632d4a0b7feaa2d408f7c79c472aebfe50cbf216.
