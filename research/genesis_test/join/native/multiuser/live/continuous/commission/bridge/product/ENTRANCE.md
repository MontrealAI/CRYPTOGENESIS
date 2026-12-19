# First entrance · Private TEST only / TEST privé uniquement

**HOLD.** This source candidate cannot commission a live NODE. It contains no
validator, wallet secret, production pins or public route. Keep the instance
unlaunched until the private build, custody and credit checks below are ready.
Never install the Mesh 256 developer kit as the operational release.

## Founder checklist

1. Confirm in Billing and Cost Management that the account remains on the Free
   Plan. Check remaining credits and actual expiration. Record these privately.
   Confirm coverage for Ohio compute, encrypted gp3, IPv4, transfer, logs,
   snapshots and any retained resources. Avoid automatic upgrade triggers.
   Do not upgrade or proceed if coverage is unclear. Assign a stop time and
   a person responsible for cleanup. See [AWS plan terms](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/free-tier-plans.html).
2. When privately commissioned, check the EC2 console for Ubuntu 24.04 x86-64,
   t3.small, 2 vCPUs, 2 GiB, Standard CPU credits, 20 GiB encrypted gp3.
   Restrict SSH to the Founder source only. No application ingress.
   Verify the SSH host key out of band. Keep SSH keys on the Founder machine.
3. For inventory only, obtain preflight.py from the reviewed commit and compare
   its SHA-256 with the independently supplied value. Set HOST to the instance
   hostname and KEY to the local SSH key path. Run from the Founder machine.

~~~sh
shasum -a 256 preflight.py
ssh -i "$KEY" "ubuntu@$HOST" 'python3 -IB -' < preflight.py
~~~

   Expect JSON with ubuntu, 24.04, x86_64, cpus 2 and unprivileged true, then
   HOLD. A mismatch exits 1. Linux reports usable memory and filesystem size.
   Check provisioned sizes and encryption separately in EC2. No instance
   metadata, network requests from the script, installation or activation.
4. Stop here. Require an independently authenticated artifact digest and
   provenance, inventory of native Python dependencies including Wasmtime
   51.0.0, verified application and chain pins, approved peer roster and
   independent recovery floor before installation. No authenticated operational
   archive or live installer is provided in this PR.

## Operator integration and rollback

Use a dedicated unprivileged Linux user and canonical private 0700 state
directory outside the distribution. Run check-entrance.mjs and check-window.mjs
with the packaged Node runtime. See HEADS.md for the separate native checkout
and OUTAGE.md for the witness. Never copy private archives or transport state
into the repository. The following is an API contract for the trusted host.

* Call enroll(dir) once. Independently pin its public peer ID. Missing or changed
  transport.pb requires investigation. Never reenroll automatically.
* Initialize relayWindow on relay.db and transferWindow on transfers.db once
  with initialize true, then close. Supply identical absolute start/end times
  (milliseconds, at most 30 minutes). Bind the relay digest to roles.json and
  the independent transfer digest to the approved host policy including peer,
  first CID, archive, roles and limits. The trusted host verifies this binding.
  Use separate multiples of 4 MiB per circuit and 1 MiB per native response.
* Call startEntrance(dir, pinnedPeerID, relayLimits, transferLimits, approval)
  only under external authorization. Supply the approved digest, transferDigest,
  seeds, outboundOnly flag, AbortSignal, allowed callback and guarded native
  callbacks per HEADS.md. Recheck authority at archive commit. Preserve both
  databases across process restart. Never reset counters or extend time.
  Gate external ingress and total wire bytes independently.
* For emergency stop withdraw ingress first, call and await handle.stop(),
  stop the gateway separately, terminate the supervisor and verify no listeners
  or restart. Abort alone does not durably revoke approval. On any error keep
  the route withdrawn. Preserve state, logs and verified floors for review.
  Revert only the program to a compatible verified build. Never rewind chain
  state, restore old budgets or replace Genesis. Stop EC2 and review any
  remaining volume, address, snapshot and log usage before authorized cleanup.

## Field acceptance

Use an authorized private routed network with Debian initiating outbound.
The current roster requires private IPv4 addresses and at least two peers.
No home port forwarding. Confirm separate observer and replacement, surviving
validator quorum and operator consent. Test reconnection, direct transfer,
relay fallback, newly certified hints and independent validation. Withdraw the
original gateway, then separately witness source loss under the custody plan.
Create a new wallet after the cut, record grant and two transfers, verify both
receipts on desktop and physical cellular Safari, reopen and verify balances
after switching gateway. Recover IPFS after removing the source. Repeat with
AWS absent. Record elapsed time, process-tree and system memory, CPU credits,
disk growth, interface bytes and withdrawal time. Require a bounded soak under
the approved load. Keep contract deployment, NFT and token actions disabled
until separately verified on this chain, including restart and failure cases.
Record redacted results in #188 and the decision in #184. Public access needs
separate Founder approval.

## Français

Conserver l’instance à l’arrêt. Vérifier le forfait gratuit, le solde, la date
limite et les frais possibles avant toute activation. Après autorisation privée,
limiter SSH au fondateur, confirmer la clé de l’hôte et vérifier le condensat
du script. Les commandes ci-dessus produisent un inventaire puis HOLD. Aucun
service ne démarre. Ne jamais transférer les clés des validateurs.
Conserver l’identité réseau et les deux compteurs après redémarrage.
En urgence, retirer les accès, arrêter le relais et la passerelle, confirmer la
fermeture, conserver les preuves et vérifier les ressources AWS restantes.
Ne jamais réinitialiser la chaîne. Exiger une nouvelle transaction certifiée
après retrait de la source et une vérification indépendante dans le navigateur.
