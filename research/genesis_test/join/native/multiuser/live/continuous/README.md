# One-host TEST room · private commissioning

This branch connects the English and French browser wallet and no-account watcher to the restartable TEST service through a separate HTTP process. The relay has no vote, wallet seed or validator profile. The original five-block public room stays [read-only](../community/README.md). The origin here is loopback only. No public community invitation.

**Qualification privée sur un seul hôte.** Le portefeuille et le suivi en direct utilisent un relais local distinct du service de signature. Les reçus restent vérifiables après une interruption. Les unités TEST sont sans valeur. La chaîne publique historique de cinq blocs reste en lecture seule.

## Boundaries

* The immutable session commits to the first certified root, chain ID, witness policy and origin. Its digest is independent of the relay's renewable access time. The gateway issues short leases only with a recent signer heartbeat, an unexpired checkpoint and all three active seats of this four-seat roster. A silent publisher goes stale within 45 seconds. There is no start signal, demo timer or 40-block check. The manifest and message sizes are still bounded. A synthetic 129-entry HTTP test exercises the transport only.
* The browser verifies the exact witness signatures, chain, policy, issuance, expiry, monotonicity, state commitment, height and tip of a detached renewal against independently executed history. A newer issuance leaves the signed block and all receipt CIDs unchanged. A renewal for a different tip cannot extend access. The relay's own clock cannot authorize a signature.
* The signer writes a keyless projection to out and accepts one canonical envelope at a time from in. Only a successful queue acknowledgement or an existing ID triggers pending tracking in the wallet. Preserve the original body ID for grants and the signed transaction ID for payments. Do not blindly retry on ambiguous delivery. The signer independently checks admission and full native replay. The wallet and watcher reconstruct the proof before showing a final state.
* The guided Job fields cover commission, submission, review, acceptance and settlement. The wallet hashes local criteria, work references and verdict text with the native dual commitment function. Participants must share work privately. A quote carries no state effect. Arbitrary contracts, governance controls, validator replacement, disputes and refunds are unavailable here. Keep the service private until ordinary work and its failure paths are qualified end to end. The preset Job uses synthetic role fixtures.
* See the [native pins](../restart/evidence/r4/native-pins.json), [signer manifest](evidence/idle.json), [participant manifest](evidence/client.json) and [earlier runbook](../restart/OPERATIONS.md). The idle kit omits a redundant SQLite snapshot after the read-only ping. The pre-call journal check remains and state-changing calls still save. The new Chromium configuration limits disk cache and uses the size-optimized JavaScript engine without Wasm tier-up. These changes do not establish the cause of a browser crash.

## Reproduce in an isolated directory

Run from the live directory with the pinned [base assets](../README.md), Python 3.12, Wasmtime 51.0.0, Playwright 1.62.0, aiohttp 3.14.5 and an absolute CHROMIUM executable. The observed desktop engine was 158.0.8127.0. Use a dedicated machine with adequate memory and private disk. Never point a fixture at an existing community directory. Each explicit commission creates a separate test identity. Only resume is used at boot.

~~~sh
set -eu
umask 077
export PYTHONPATH="$PWD:$PWD/..:$PWD/../../web:$(git rev-parse --show-toplevel)"
D=$(mktemp -d)
python standing/assemble.py "$D/base"
python restart/prepare_idle.py "$D/base" "$D/kit" > "$D/kit.json"
cmp continuous/evidence/idle.json "$D/kit.json"
python continuous/assemble_room.py "$D/base" "$D/site"
cmp continuous/evidence/client.json "$D/site/build.json"
(cd continuous && python -m unittest test_gateway test_exchange test_replica)
(cd restart && python -m unittest test_restart test_service test_intake)
python continuous/verify.py | cmp - continuous/evidence/extension.json
mkdir -p "$D/spool/in" "$D/spool/out"
python restart/service.py commission "$D/kit" "$D/state" "$CHROMIUM"
python restart/service.py finish-fixture "$D/kit" "$D/state" "$CHROMIUM"
python -u restart/service.py resume "$D/kit" "$D/state" "$CHROMIUM" --exchange "$D/spool" &
signer=$!
until test -s "$D/spool/out/feed"; do kill -0 "$signer"; sleep 2; done
python -u continuous/restart_check.py "$D/site/client" "$D/spool" "$CHROMIUM" "$D/kit" "$D/state" "$D/control"
wait "$signer"
python restart/service.py verify "$D/kit" "$D/state" "$CHROMIUM"
python restart/audit_service.py "$D/state/reader.json"
~~~

The test supervisor starts a loopback relay at port 8764 with a 20-second access lease, checks that the first expiry passes without a reload, takes the watcher offline for two actions, checks payment and backup, then closes the relay. It requests an orderly signing stop and checks the authenticated checkpoint against the last published root before reopening the service. The fresh wallet context imports the encrypted backup in French, verifies the old payment and attempts a second payment. No private export is written to the evidence directory. The test description is an acceptance procedure. Consult the observed results before assuming a pass.

## Isolated boot layout

The two sample units are alternatives to the earlier private fixture unit. Do not enable two signers for one identity. Use the read-only paths under /opt/join-test from the earlier runbook. Install the participant client separately from the signer kit. The signer owns /var/lib/join-test with mode 0700. The spool under /var/lib/join-room must be outside both the served directory and the private volume. Precreate its out directory owned by join-test with group join-room and mode 2750. Precreate in owned by join-test with group join-room and mode 2770. Grant join-test supplementary membership in join-room. Keep the parent writable only by the administrator. The relay may read out and write in. It must never mount the signer state. Ensure the first commission and projection are complete before enabling boot. The qualification harness uses a single OS account, so cross-account isolation requires a separate installation test.

~~~sh
systemd-analyze verify ./continuous/join-room-signer.service ./continuous/join-room.service
~~~

The signer uses a private network namespace. The relay binds only to loopback. A graceful stop drains every seat and closes browsers before recording a clean marker. A STOP file inside the signing directory is an administrative pause. Remove it only after checking the clean handoff. If a browser dies, leave the active marker untouched, verify the public projection separately and keep writes closed. A copied profile, rollback of an entire disk, power failure and loss of the host are outside this recovery boundary.

## Public commissioning

The default relay rejects external origins. A separate private HTTPS harness checks an approved origin and a pinned room on a loopback-only listener. An authorized always-on runtime with a provider-enforced C$0 ceiling and independent proof retention is still required. Before public admission, qualify the HTTPS origin and broker, service isolation, real boot, resource limits, finite grant policy, provider failover, physical cellular restore, recovery under load and long-idle renewal. Keep every prior receipt route and its own genesis digest unchanged. The existing Pages entry must remain read-only pending those checks.

## Measured results on the isolated chain

[Flow](evidence/flow.json) maps every native transaction ID to its block, settlement proof, certified history CID, signers, fees and outstanding escrow. [Service observations](evidence/observations.txt) collate the process and browser outputs in separate sections. They are test observations. The independent replay below checks the actual signed objects. The controller, relay and clients came from 3ee1f79deef48fd57518387c37cd7df814082427. The second attempt used the visibility wait in participant.py from this revision. Test wallets and validator aliases are synthetic. Never import the directory as signing authority.

* The funded fixture locked 40 TEST in block 2, stopped, reopened with the same escrow and settled once in block 6. Participants previewed terms without signing a second Job. There is no independent public work trial here.
* At heights 7 and 8 the first wallet claimed 100 TEST and paid Bob 7 plus 9 in fees. The first test read a restored receipt ID without waiting for its parent panel to become visible. It failed the ID assertion and stopped cleanly at 8. This is preserved in the count. There was no rollback.
* A new wallet on the same chain crossed a 20-second access expiry and repeated those two actions at 9 and 10. The watcher caught up from 8 to 10 after going offline. Losing the relay disabled Join. All three active signing browsers drained and the controller exited. The reopened service had the same prefix and room. In a new French Chromium context, encrypted restore showed 84 TEST and verified the original transaction ID from block 10. Paying 5 plus 9 then left 70 at block 11. The saved checkpoint verified after clean shutdown. A phone-sized viewport is desktop automation.
* The fresh procedure above has one participant and finishes at 9. The preserved two-participant evidence has 11 distinct actions. Full device loss, abrupt restart and reliable 24-hour availability remain unqualified. Earlier browser failures and the long-idle test on other chains are recorded [separately](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7762802302).

## Verify after shutdown without signing material

Use the same client from the build above and the Node and Helia dependencies in the [retention runbook](../../inherit/RUNBOOK.md). Close the private relay first so port 8764 is free. No commission, signing profile, grant or live service is needed for this test.

~~~sh
python continuous/check_room.py | cmp - continuous/evidence/flow.json
python continuous/cold_receipts.py "$D/site/client" "$CHROMIUM" "$D/helia" | cmp - continuous/evidence/cold.json
~~~

The [cold test](evidence/cold.json) uses public pins, starts with an empty provider store, pins all 45 raw objects, removes the temporary import directory and reopens the store in separate processes. The new relay has no primary blocks, signing profiles or live feed. Fresh browsers verified the settlement at 6 and payments at 10 and 11 with 20, 32 and 35 fallback reads. Losing both copies returned HTTP 503 for the missing block. These relative links identify loopback receipts only. The Helia store was on the same machine. An off-site source copy cannot establish independent IPFS uptime.

To use the optional local replica, supply a running Helia raw reader's loopback port as the last argument to python continuous/replica.py "$D/site/client" "$D/spool" "$HELIA_PORT" in place of gateway.py. Only raw CID reads can fall back. Replicas have no role in issuing sessions, submitting intents or voting. The reader checks each response size and CID and disallows redirects. The operator of a deployed storage service would still need to replicate subsequent proofs continuously and qualify retrieval with the primary host isolated.

## Stable origin and certificate rollover rehearsal

An origin is part of the room digest. Choose it before commissioning a public service. Keep that hostname and the same chain identity when replacing a transport or rotating a TLS leaf. A loopback history does not become a public room by changing its hostname.

The private HTTPS listener verifies the expected origin, room digest and all participant file hashes before serving. It binds only to 127.0.0.1. Use a dedicated, read-only client directory. Keep the TLS files outside it, separate from all signing state. The process does not register DNS, open a public port, adjust machine trust, purchase a certificate or authorize a public launch.

~~~sh
(cd continuous && TEST_ROOM_CLIENT="$D/site/client" python -m unittest test_ingress)
~~~

The test uses two distinct temporary certificates for room.test. It checks certificate trust and hostname using per-test trust stores. It reproduces the same room digest and session bytes after replacing the certificate and restarting the server on a different local port. It fetches the block 10 receipt object by CID both times and confirms that the missing feed and submission return 503. It checks rejection of a different origin, chain, client or Host header. This is a transport check. The browser proof checks above use the loopback HTTP origin. Public DNS, automatic certificate issuance and renewal, and public HTTPS traffic remain untested.

For an isolated integration use the assigned canonical HTTPS origin, independently authenticated pins file and protected expected room digest. The identify command prints a candidate for comparison with that digest. Never derive the expected digest automatically from a mutable relay at boot. Configure only the serve command for subsequent starts. The optional local Helia port can be set using --helia.

~~~sh
test "$(python continuous/ingress.py identify "$ORIGIN" "$VERIFIED_PINS")" = "$EXPECTED_ROOM" || exit 1
python continuous/ingress.py serve "$ORIGIN" "$EXPECTED_ROOM" "$D/site/client" "$D/spool" "$CERTIFICATE" "$TLS_KEY"
~~~

The authority for this rehearsal is limited to a private origin. The deployment must retain the original Host header and isolate the relay from signer files. Keep the public entry closed until a qualified service and the physical device results exist. Do not substitute a historical digest on a different origin.

## Participant-funded work on local HTTPS

The separate [work trial](run_work.sh) starts with Compute alone at block 1. It has no pre-funded demonstration Job. Four distinct wallets claim 100 TEST each using the English and French controls over TLS. The sponsor locks 40 TEST for reconciling grants. The worker, reviewer and arbiter have independent browser profiles. All roles use one machine and automated test decisions. The controller and witness still use private synthetic authority. This is a reproducible integration test, with no public admission.

Use the prerequisites above plus Bash, curl, OpenSSL and NSS certutil. Start from live with PYTHONPATH as above. Export CHROMIUM as an absolute Chromium executable. Supply a new private directory on local storage. The test creates its own private browser home and short-lived TLS certificate for localhost. Never serve the home, state, signing kit or spool as a website. Port 8765 is loopback only. Retain the state after a failure and never point the script at a prior identity.

~~~sh
umask 077
R=$(mktemp -d)
bash continuous/run_work.sh "$R/qualification"
(cd continuous && TEST_ROOM_CLIENT="$D/site/client" python -m unittest test_gateway test_exchange test_replica test_ingress test_work)
(cd restart && python -m unittest test_restart test_service test_intake)
~~~

The local ingress option --work-ui selects the [pinned participant build](evidence/work-client.json). The earlier client is retained for its original recovery test. The new client lets participants verify sponsored grants from wallet activity. A watcher derives Job status and escrow from the Job identified by the certified transaction. The public code cannot initiate governance. The private trial-commerce action is a one-time qualification step and is never used on boot. It checks the exact expected history CID, height, open Job and current stage. It drains the third active signer at rest, confirms two identical remaining tips, then tests rejection of a mismatched journal stamp before reopening the original member. The TLS probe requires 503 on submission and successful retrieval of the old receipt object while the relay is paused. This is planned maintenance, distinct from unexpected signer failure detection.

After all three tips agree, the private council exercises the native TEST Commerce progression and checks that the Job record is unchanged. The next service process recovers the original quorum and replays the advanced chain. The worker submits the grant reconciliation, a reviewer signs approval and the sponsor signs acceptance. To pass, the worker must then settle, verify the receipt and repeat the same signed envelope. The three early interrupted runs did not reach that step. The later disk-backed trial did. The known ID must be returned with no new block. The verifier reconstructs all CIDs, re-executes certified history and checks roles, evidence, escrow, fees and final balances. The text in the trial is a fixed example checked against the actual grant records. Human evaluation and an independently useful deliverable are outside this automated test.

A clean deployment starts only the existing resume service. Never commission during boot or use the trial as an automatic reset script. On loss of a heartbeat the signer-side projection retains the most recent independently replayed proof before the next witness renewal. A paused or stale relay can extend its displayed prefix only when every earlier entry matches. This projection grants no write authority. A crash before a durable projection, permanent custody loss or rollback of a whole disk is still outside the guarantee.

The initial sponsor has 9,799 TEST. A grant consumes 100 TEST plus a 14 TEST fee. This allows at most 85 grants before replenishment, assuming no other sponsor activity. Neither a new genesis nor a balance rewrite is an acceptable replenishment mechanism. A permanent public grant policy must address exhaustion and abuse within the qualified rules.

### Preserved failures

Three isolated trial chains stopped at two different heights. Never restart from a projection. Each failed the clean-checkpoint test after a Chromium target crash during the signer heartbeat. No root cause has been established. The first participant driver also had a connection refusal before wallet creation when the local relay ran in a different execution namespace. Binding the relay and driver inside the same loopback environment fixed that setup error.

| Native replay | Last change | Escrow | Relay |
|---|---|---:|---|
| [First run](evidence/work-interrupted.json) | #8 worker submission | 40 TEST | The last renewed feed remained at 7. The independently verified public projection reached 8. |
| [Second run](evidence/work-accepted.json) | #10 sponsor acceptance | 40 TEST | The closed feed retained 10 and the participant verified the acceptance. No settlement. |
| [Bounded kit](evidence/work-bounded.json) | #10 sponsor acceptance | 40 TEST | The closed feed retained 10. No settlement was submitted. |

The first used the earlier client and concurrent signer calls. The second used the work client and serialized signer calls on the same idle kit build. The certified projection handoff was added between the second run's first six blocks and its next service start. The versioned runner now selects the [separate bounded kit](evidence/bounded.json). It serializes journal-heavy calls per host and requests garbage collection after checks in private workers. This is an experiment in memory use, with no change to native rules or quorum and no migration of earlier profiles. It provides no hard memory limit or crash-recovery guarantee.

To reproduce all three results from Git without signing material, run the following in live. The cold test uses a new local trust directory, a freshly populated local Helia store and the new client. No private key, invitation, remote gateway or grant is needed for offline replay. A mismatch is a failed test.

~~~sh
for name in work-interrupted work-accepted work-bounded
do
  python continuous/check_work.py "continuous/evidence/$name.json.xz" | cmp - "continuous/evidence/$name.json"
done
python continuous/cold_work.py "$R/qualification/site/client" "$CHROMIUM" continuous/evidence/work-bounded.json.xz | cmp - continuous/evidence/work-cold.json
~~~

### Bounded kit observations

The [third trial log](evidence/work-run.txt) records the same failure after acceptance with the bounded kit. The signing and participant code was 851f8a0c688326d685d194d5d9742a22c06cfed0. At clean stops 6 and 7 the test also cleared the temporary Chromium compilation cache under exclusive lock. The runner now includes this step. It never clears IndexedDB, the signing journal or a crash marker. The host had 9,967 MiB total memory, a memory-backed test directory and no swap. A system-wide out-of-memory kill was observed around the failure. The victim and cause remain unknown. Run on isolated disk-backed storage with per-service memory measurements before drawing a conclusion. Keep the rejected state offline. Never reissue a settlement to compensate for an unconfirmed result.

After shutdown, native replay recovered 41 public objects and 10 roots. With no primary provider or signer, [three new browser contexts](evidence/work-cold.json) verified the French grant at 3, English funding at 6 and French acceptance at 10 from a new local Helia store. Each route is relative to the private origin. The last two receipts showed 40 TEST in escrow. This proves local cold verification only. It confers no authority to resume. Off-host IPFS replication, independent retention, public HTTPS and physical phones remain open.

## Loss of the local publisher

Install gateway.py and ../restart/exchange.py together. Use the same local Linux filesystem for the signer and relay spool, with the ownership above and working flock semantics. Never put this lock on an object store or copy it into a recovery profile. The new publisher owns an exclusive lock and replaces the previous generation stamp with a newly locked inode after the controller checks the original quorum and witness renewal. The relay requires a matching, locked stamp on every live feed and submission check. It strips the local generation from the HTTP feed. Legacy feeds without this stamp remain readable with admission closed.

A controller exit releases the OS lock without waiting for the last heartbeat to age out. A surviving controller with a failed browser still relies on its quorum probes, closure path and the freshness bound. Losing the lock cannot cancel an already submitted intent. Resolve the original ID before acting. A local process lock is an availability signal only. It cannot validate a certificate or turn an unclean checkpoint into a resumable one.

The forced-stop test kills a disposable lock holder while its synthetic heartbeat is fresh. It checks that the next submission fails, an old CID stays readable and a replacement holder cannot reuse a previous generation. This test does not kill a signing browser, restore a crashed signer or emulate a lost disk.

## Automatic signer-free proof mirror

[Puller and read-only source](proof_mirror.py) · [Helia pin and cold check](pin_history.mjs) · [service](join-proof-mirror.service) · [timer](join-proof-mirror.timer)

Use a separate, already funded host for proof retention. It needs HTTPS access to the approved origin and a single private output directory. Do not mount any controller, wallet, journal, relay spool or signing volume. Use the public checkout and the native dependencies above. Install the Node packages in continuous or an ancestor using the versions below. The mirror does not require a running browser. Its only network inputs are public session bytes, the feed and raw CIDs. A room digest must be authenticated independently before initial use. Never point it at a retired room or replace a saved head to force a resync.

### Reproduce without an external host

From live, with PYTHONPATH as above and a new D containing the assembled base, install the pinned Node dependencies in an isolated checkout. Use Node 24.24.0. The two client builds must be distinct. The origin in this test is local HTTPS with a temporary certificate scoped to the test. No OS trust changes or public requests are needed once dependencies are present.

~~~sh
set -eu
(cd continuous && npm install --ignore-scripts --no-audit --no-fund --no-save helia@7.2.1 blockstore-fs@4.0.1 datastore-fs@12.0.1 multiformats@14.0.8)
python continuous/assemble_room.py "$D/base" "$D/standard"
python continuous/assemble_work.py "$D/base" "$D/work"
cmp "$D/standard/build.json" continuous/evidence/client.json
cmp "$D/work/build.json" continuous/evidence/work-client.json
(cd continuous && TEST_ROOM_CLIENT="$D/standard/client" TEST_WORK_CLIENT="$D/work/client" TEST_HELIA=1 python -m unittest -v test_gateway test_exchange test_replica test_work test_ingress test_proof_mirror)
(cd restart && python -m unittest -v test_restart test_service test_intake)
systemd-analyze verify continuous/join-proof-mirror.service continuous/join-proof-mirror.timer
~~~

The HTTPS test uses the existing [signed 11-block history](evidence/flow.json) and two separate directories on one machine. It imports 25 objects through height 6. With a missing receipt, height 6 remains the last complete head. After recovery it fetches 16 new objects and reconstructs four additional intermediate manifests for a total of 45 objects and 6,756,790 raw bytes. An unchanged pull fetches no new CID objects. Full native historical replay still runs. A stale source, a mismatched room, a too-small budget and a CID-correct but incorrect receipt must fail. A fresh process checks the Helia pins with the original HTTPS process stopped. A second local relay with only public pins fetches all 45 objects from the raw mirror. It rejects the wrong room and returns 503 on its own uncommissioned feed and submission path. Corruption of the sole remaining receipt source also returns 503.

### Commission only on allocated C$0 infrastructure

1. Verify hard provider limits covering compute, storage, requests, traffic and overages before enabling the service. A byte budget here counts raw CID payloads only. It excludes file metadata, temporary space, Helia's second copy, indexes, memory, requests and egress. Set separate disk and service limits and reserve headroom. These scripts cannot enforce a cloud billing ceiling.
2. On the proof host, use the read-only code and venv layout in the units. Create an unprivileged join-proof account. Give it exclusive access to /var/lib/join-proof. Set ORIGIN to the canonical HTTPS origin without a trailing slash, ROOM to the independent 64-hex digest and RAW_BYTES to an integer in a root-owned /etc/join-proof.conf. Use one assignment per line. No credentials belong in that file.
3. Install the service and timer in /etc/systemd/system. Reload systemd and start the service once. Check its exit status and compare its root against the independent wallet receipt. Enable the timer only after that test passes. It runs after boot and five minutes after each completion. It never launches a signer. A failed pin leaves the last raw head distinct from the last successful Helia check. Alert on failed runs or a lagging root. A newly issued receipt can be ahead of the last copy.
4. Stop the timer and wait for any active copy to exit before opening that Helia store separately. With the primary source unavailable, run the following from continuous as join-proof, using the independently observed latest archived root. Compare the root, height and count. Re-enable the timer after the drill. A successful cold check authenticates object bytes. The native replay during pull establishes certificate and receipt validity at issuance.

~~~sh
node pin_history.mjs check /var/lib/join-proof/helia "$EXPECTED_ROOT"
python proof_mirror.py read /var/lib/join-proof/raw 8770
~~~

The second command serves only raw CID objects on loopback. On that proof host, a separate local reader can use port 8770 with the existing replica adapter. It offers no public route or signing authority. Qualify routing to the surviving provider and a fresh browser receipt at the approved public origin before claiming public failover. Missing or damaged data requires recovery from a verified source. Never restore a key or permission to vote from IPFS.

**État des essais.** La copie des preuves et la relecture à froid ont réussi sur une seule machine. Le relais refuse les nouvelles demandes lorsque le processus de publication s’arrête. La reprise après une panne brutale, la conservation hors site et l’accès public sur téléphone restent à vérifier.

## Signer memory and planned restarts

The [signer unit](join-room-signer.service) enables cgroup v2 measurement of the whole service, including its browser children. It samples between actions and logs counters at a new height or after 30 seconds. Read current, anonymous, file-backed and shared bytes separately. Shared memory is already counted in file-backed memory. Compare the service's oom and oom_kill counters with the kernel and systemd records. Sampled current bytes can miss an in-flight peak. An unavailable dedicated cgroup is reported as unavailable. Never use a host-wide kill count to identify a victim.

Start with measurement only on isolated disk storage. Check the process group, high-water mark and service logs before and after a private trial. Keep operational logs private.

~~~sh
systemctl show join-room-signer.service -p ControlGroup -p MemoryCurrent -p MemoryPeak -p Result -p NRestarts
journalctl -u join-room-signer.service --grep='Signer memory|Clean |Renewed |cgroup counters'
(cd restart && python -m unittest -v test_memory_watch)
~~~

An optional systemd environment setting JOIN_TEST_DRAIN_BYTES accepts a positive decimal byte count. Choose it from measured idle, execution, verification and shutdown peaks on the allocated machine. Leave capacity for the largest operation and a full journal drain. The threshold is disabled by default. It cannot enforce a hard RAM or cost cap. A missing mandatory counter prevents startup or requests a graceful pause without restart during service.

Under pressure between actions the controller closes the projection to writes, drains all three signers, checks their tips and native replay, closes the browsers and persists the authenticated clean checkpoint. Only after certified progress and a successful handoff check can exit 75 request a fresh resume process. The existing start rate limit still applies. A high baseline with no progress, an administrative stop, a failed handoff or a crash cannot schedule a clean turnover. No commissioning command is invoked. The next process authenticates and checks the original identity, journals and quorum again. Recheck outstanding transaction IDs before making decisions about pending work.

The pressure tests use synthetic cgroup counters and simulated controller calls. They do not demonstrate that an actual signing browser can finish on the target host. Repeat the participant trial there through one settlement and its identical retry. Record the resource peak, exit reason, original and resumed tip, receipt and escrow. Leave Jobs closed until that succeeds.

## Reviewed work across a full process stop

Use the pinned inputs and the original participant procedure above. In a disposable, isolated Linux environment with private local storage, enable the deterministic stop at block 9. It exercises the existing orderly service shutdown path after the reviewer verifies approval and before the sponsor accepts. The TEST runner waits for the original process to exit and verifies the authenticated checkpoint. It checks the public Job state, starts a fresh resume process, and only then opens the sponsor wallet. No operator signal or time window is needed. This is a harness-managed restart. It does not exercise a cgroup threshold, systemd boot, power loss or physical host recovery.

~~~sh
set -eu
umask 077
D=$(mktemp -d)
export JOIN_TRIAL_PSS=1 JOIN_TRIAL_RECYCLE=1
bash continuous/run_work.sh "$D/trial"
xz -2c "$D/trial/state/reader.json" >"$D/public.json.xz"
python continuous/check_payout.py "$D/public.json.xz" >"$D/payout.json"
grep '"payouts": 1' "$D/payout.json"
python continuous/cold_work.py "$D/trial/site/client" "$CHROMIUM" "$D/public.json.xz"
(cd continuous && python -m unittest test_trial_usage)
(cd restart && python -m unittest test_scripts)
~~~

A default run without JOIN_TRIAL_RECYCLE continues to test uninterrupted operation between blocks 7 and 11. Run only one trial per origin at a time. Never commission at boot or use a second independent trial as evidence of recovery of a former identity.

* The [replay check](check_payout.py) reconstructs each certified prefix from funding to the final available action. It checks all four balances and nonces, the unchanged Job across Commerce admission, the locked amount until settlement and the exact net credit after fees. For each signed Job action it passes the original transaction through duplicate lookup without any signer, both at its own height and at the last available tip. A ten-block accepted history must report zero payouts. The participant runner separately checks the identical HTTP settlement retry.
* Optional [memory samples](trial_usage.py) contain Unix seconds, observed process count and KiB of proportional set size for the controller and its descendants. They exclude the relay, participant, independent replay, other system usage and private files on disk. The sample interval is two seconds. Short peaks can be missed. No provider quota, spend cap or minimum production machine is implied. Treat missing data as unmeasured.
* The controller requires both restart/client.js and sequence.js with matching digests before starting any signing process. A previous incomplete test checkout lacked the replay script and failed after marking its checkpoint active. Keep that history stopped. For a future failure before activation, repair the software from the exact source, verify the original clean checkpoint and confirm exclusive custody before resuming. An active marker must never be edited into a clean one.

**Essai privé.** L’évaluation ne libère aucun fonds. Après un arrêt planifié, les trois signataires doivent retrouver le même historique avant l’acceptation. Le versement doit être unique, même si le portefeuille présente de nouveau la même demande signée. Un arrêt brutal exige une vérification distincte.

### Measured settlement after review

The [participant run](evidence/work-settled-run.txt) on commit 916b4847894a4b10daadbecdc71bc314c23ca691 used both flags on an isolated Linux desktop with Chromium 158.0.8127.0 and disk-backed private storage. The four fresh wallets and trial decisions were automated. This is a new private qualification history. It cannot replace the original public chain.

* [Native events](evidence/work-settled.json) and [per-stage accounting](evidence/work-payout.json) show 40 TEST in escrow from funding through acceptance. The planned two-signer pause at 6 returned HTTP 503 for writes and preserved the receipt. The original quorum returned. The governed Commerce change at 7 preserved the Job. After review the signer service shut down at 9. The new service reopened the same three voters and recovered the certified prefix. Acceptance at 10 left 40 locked. At 11, the worker went from 97 to 134 after the payout and a 3 TEST fee. Escrow fell to zero. The identical HTTP retry returned the original ID and the final clean checkpoint stayed at 11.
* [Measured process groups](evidence/work-usage.json) peaked at a sampled 1,854,142 KiB PSS for 29 processes, about 1.77 GiB before the separate relay and participant costs. A one-GiB host is below this observed sample. The trial used a quiet machine with 9,967 MiB total memory. It does not isolate the effect of the restart from the change in available resources.
* Additional failed attempts before this run included a signing target crash while processing a grant after block 2, a lost execution environment with four confirmed grants and an unresolved funding request, and a recovery attempt with a missing browser script after block 1. None was resumed from a projection. No lost submission is counted. The two-script preflight was added after the third failure.

Reproduce from the [signed public objects](evidence/work-settled.json.xz) alone. SHA-256 is 8cce60370670f528026549149519e1529e0875424545d973328c312839f1e618. A keyless replay verifies the chain and duplicate lookup. The process observations remain a separate test record.

~~~sh
set -eo pipefail
A=continuous/evidence
python continuous/check_work.py "$A/work-settled.json.xz" | cmp - "$A/work-settled.json"
python continuous/check_payout.py "$A/work-settled.json.xz" | cmp - "$A/work-payout.json"
python continuous/check_payout.py "$A/work-bounded.json.xz" | grep '"payouts": 0'
~~~

**Résultat privé.** Le travailleur a reçu un seul paiement au bloc 11. Les 40 TEST ont été libérés après l’acceptation. Le solde est passé de 97 à 134 TEST après déduction de 3 TEST de frais. La même demande signée a renvoyé le même identifiant. La salle publique demeure en lecture seule.

## Pay from the settled balance and restore

[Same-chain payment test](earned.py) · [process observations](evidence/earnings-run.txt) · [all 13 receipts](evidence/earnings.json) · [eight additional public objects](evidence/earnings-tail.json.xz)

Continue only the completed, stopped 11-block qualification above. Use its own private trial directory, unchanged kit, browser, origin, trust store and wallet profiles. Do not use the published proof set as a live directory. The presence of earnings-trial prevents a repeat invocation. If the process fails, keep it stopped, reconcile known IDs against the verified history and never remove that marker to force another payment. The two TEST payments go to the synthetic Bob account.

~~~sh
umask 077
python -u continuous/earned.py "$D/trial" "$CHROMIUM"
python restart/service.py verify "$D/trial/kit" "$D/trial/state" "$CHROMIUM"
xz -2c "$D/trial/state/reader.json" >"$D/extended.json.xz"
python continuous/check_earned.py "$D/extended.json.xz"
python continuous/cold_work.py --earnings "$D/trial/site/client" "$CHROMIUM" "$D/extended.json.xz"
~~~

The worker verified the settlement in French. A 7 TEST payment and 9 TEST fee left 118 at block 12. The browser downloaded an encrypted backup and the original wallet context closed. The service stopped cleanly and authenticated the same chain at 12. A fresh English browser context restored the same account and checked the old payment ID and three signatures before paying 5 plus 9 to leave 104 at block 13. The offline watcher returned from 11, found both payment links and verified the same room without a page reload. The service drained at 13. This was desktop automation on one machine. Only the signing service restarted at 12. The separate relay remained running. No invitation, recovery secret, profile or signing state is required to reproduce the public proof check.

For the recorded result, the extension SHA-256 is 8d2f5a10378392157eab8387315fcc6444af37f13027b4817964a3830d474d80. The verifier requires the original settled root and refuses replacement of any prior object. Rebuild the participant client as above. The following commands require no commissioning.

~~~sh
set -eo pipefail
A=continuous/evidence
python continuous/check_earned.py "$A/earnings-tail.json.xz" | cmp - "$A/earnings.json"
python continuous/cold_work.py --earnings "$D/work/client" "$CHROMIUM" "$A/earnings-tail.json.xz" | cmp - "$A/earnings-cold.json"
(cd continuous && python -m unittest test_earned)
~~~

**Même portefeuille, même chaîne.** Le paiement au bloc 12 a laissé 118 TEST. Après le redémarrage du service de signature, un nouveau contexte de navigation a restauré le portefeuille chiffré et vérifié le reçu initial. Le second paiement a laissé 104 TEST au bloc 13. Le témoin a retrouvé les deux blocs sans recharger la page. La reprise sur un téléphone physique et la perte de l’hôte restent à démontrer.

[Cold verification](evidence/earnings-cold.json) used a new local Helia store with 53 objects, removed the import source, and opened fresh browser contexts without a primary proof store or signing service. The review, acceptance, settlement and two payment receipts at 9–13 required 29, 32, 35, 38 and 41 replica reads. All five checked their transaction, block, proof and history references. No independent off-host copy or public route was tested.
