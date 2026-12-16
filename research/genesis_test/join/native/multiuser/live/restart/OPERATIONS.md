# Single-host service qualification · valueless TEST only

**Local qualification.** The recovery service runs in a private network namespace with a local one-slot mailbox. It has no public signing endpoint. It does not replace the public reader, commission a community genesis or qualify a physical device.

**Qualification locale.** Le service de reprise utilise un réseau privé et une boîte de réception locale. La salle originale demeure en lecture seule. Aucun transfert de solde, de portefeuille ou de clé. La perte du disque et les arrêts brusques restent hors qualification.

## Build once

Use the [full signing drill prerequisites](README.md) and its private D, base kit, PYTHONPATH and CHROMIUM variables. Start in this directory. Keep the source and kit read-only. Never copy the private state directory between machines or publish its contents. The commands create a disposable fixture only. Commission refuses an existing directory. No startup path calls commission.

~~~sh
umask 077
python prepare_service.py "$D/base" "$D/kit-service" > "$D/kit-service.json"
cmp evidence/r4/service-kit.json "$D/kit-service.json"
python pins.py "$D/kit-service"
python -m unittest -v test_restart test_service test_intake
for mode in commission verify probe verify finish-fixture verify
do
  python -u service.py "$mode" "$D/kit-service" "$D/state" "$CHROMIUM" || exit 1
done
python -u roundtrip.py "$D/kit-service" "$D/state" "$CHROMIUM"
python service.py verify "$D/kit-service" "$D/state" "$CHROMIUM"
python audit_service.py "$D/state/reader.json"
~~~

1. A single host runs three voting seats on a four-seat roster and a separate synthetic witness browser. Compute is activated and a real 40 TEST Job is funded. All three seats drain. Browser contexts, local proof server and Python process exit. The next process opens the same loopback port and profiles, checks the chain, journals and controller checkpoint, and refuses a wrong digest before accepting each handoff.
2. Probe renews witness signatures twice with an accelerated interval on the same certified block. Native validation checks the witness policy, tip, state, height, time and expiry. Neither the original certificate nor the history CID changes. The idle service normally requests renewal every 1,200 seconds for a 3,600-second policy. These detached files are local. The public wallet still needs support for verifying and consuming a renewal and independently renewing relay access.
3. In a fresh process, finish-fixture recovers the original assignment by rechecking the prefix preceding escrow. Submission, review, acceptance and settlement must produce exactly four more blocks. The fixture is purpose-specific and refuses any starting height other than two. There is no automatic Job completion at boot.
4. The roundtrip harness starts the normal resume command twice and sends SIGTERM for each shutdown. A browser creates a new wallet. Only signed requests cross the private mailbox. A new browser imports the encrypted wallet and verifies the old payment before the harness intentionally retries the identical signed item. Native replay must show one match for the old ID and a separate new payment. Browser, service and mailbox reside on one computer.
5. To exercise idle operation, use the same service.py command with resume. The single trusted local producer writes canonical JSON to a temporary file and atomically renames it to inbox only when that slot is empty. The signed message contains id, key and item. For a sponsorship request, track the body ID separately from its sponsored transaction ID. Read response only after inbox disappears for final disposition. No blind resends. The consumer uses native admission and verifies the new history before reporting verified. A cold reader can revalidate the keyless reader.json projection. Do not grant a relay access to this directory.

## Boot and shutdown boundary

[join-test.service](join-test.service) is an uninstalled systemd unit for a dedicated, approved Linux TEST environment. Its fixed paths assume a read-only checkout, pinned Python environment and Chromium executable under /opt/join-test and a precommissioned chain under /var/lib/join-test. Commission under the same account, browser path, kit, home and network isolation as the unit. Install it only on that isolated TEST machine after a C$0 limit is verified. Verify the unit, enable it at boot, and stop it with systemctl stop so SIGTERM reaches the controller first. No restart loop is configured. Startup consumes a clean marker before opening signer profiles. Opening, stopping or browser failures leave signing unavailable. Keep a local read-only copy independent of the active marker.

~~~sh
systemd-analyze verify ./join-test.service
# On an approved isolated test VM only, after the one-time fixture commissioning
systemctl enable --now join-test.service
systemctl status join-test.service
systemctl stop join-test.service
~~~

The startup lock, journal commitments, nonextractable browser keys and authenticated local checkpoint prevent concurrent use of the same storage under normal operation. A local MAC cannot detect rollback of the entire disk and key together. An active marker, absent seat, divergent ledger, changed kit, lost profile, expired evidence or uncertain custody requires a write pause. Preserve the disk and independent proofs. Never promote a copied profile, generate replacement signers, change the room pointer or turn an archive into a signer. A supervisor may exit after a failed health check. Recovery from an incomplete stop is unqualified.

## Public deployment remains closed

* Pin the intended TEST genesis separately from both historical rooms. Validate full issuance, faucet policy, ordinary Job rules, upgrade policy and resource behavior under native and browser execution. The synthetic 10,000-unit fixture with 100-unit grants is finite. A real long-running faucet needs an admitted replenishment or circulation policy within the fixed supply.
* Attach an always-on runtime with private persistent storage and boot lifecycle. Require provider-side zero-overage enforcement for compute, storage, requests and egress, including independent proof storage. Local isolation by itself cannot enforce a provider bill. Keep the public origin, mailbox broker, proof distribution and private signer storage separate. The local mailbox requires an isolated transport adapter before any public intake. This example unit has no external network access.
* Build and exercise a standing wallet with a stable genesis digest, rotating access and verified fresh checkpoints. Keep the old room digest and receipt hashes addressable and reject cross-chain imports. Replace the finite session transport and qualify history growth. Benchmark crash refusal, stale copies, below-quorum pause, an independently retained cold IPFS read and relay replacement on the deployed binary.
* On fresh desktop and physical cellular browsers, complete a grant, payment, missed-block catch-up, funded Job, single settlement, restart, encrypted restore, old proof verification and new same-chain payment. Test an idle interval longer than both lease lifetimes. Keep unqualified execution disabled. Validate the homepage and proof links after Pages publishes from main. Only then advertise a live service.

## Replay this run without a signing profile

From this directory use the paths above. [Process observations](evidence/process/observed.txt) record separate invocations. [Native results](evidence/process/native.json) list block IDs, transaction IDs, settlement digests, signers and history CIDs. [The keyless projection](evidence/process/reader.json.xz) contains 37 public objects including all nine roots. The last [witness renewal](evidence/process/renewal.json) has its own signatures. Neither the process log nor a height proves an operator or device identity.

~~~sh
python audit_service.py evidence/process/reader.json.xz | cmp - evidence/process/native.json
python -m unittest -v test_intake
~~~

The first dry run with the base recovery kit also reached height six. The checked-in projection and observations refer only to the independent service kit run. The attached recovery drill and the public room have different genesis identifiers.
