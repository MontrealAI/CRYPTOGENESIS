# SOVEREIGN Ω ∞ · payment1 / pages1 · Private TEST

**HOLD.** [Only operating handoff](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7780378300) · [evidence record](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188). The [candidate manifest](candidate.json) identifies the application, ingress, Debian inputs and separate NODE bundle. Independent review, installed digest, authorized chain and host assignments are open. No public invitation or new chain. No financial, governance, Compute, Jobs or recognition admission.

**En attente.** La version privée réunit les références exactes du portefeuille, de la file d’admission et du nœud sans signature. Aucun hôte ni portefeuille de production. Trois sièges sur une seule machine constituent un point de défaillance unique. Vérifier les appareils réels et le lendemain avant toute ouverture. [Guide NODE](NODE.md) · [archives par pages](segments/README.md) · [continuité](continuity/README.md).

## Reproduce the selected inputs

Keep authenticated, immutable originals. Use the [c5c8ea9 browser build](https://github.com/MontrealAI/CRYPTOGENESIS/tree/c5c8ea94ad1867b2ee6aa38001a46d532fe09f87/research/genesis_test/join/native/multiuser/live/continuous/routes/community) without a network descriptor as BASE. Preserve [#205](https://github.com/MontrealAI/CRYPTOGENESIS/pull/205) at d0e84abec452a58fcd9c9fb2bbc52447931df90b. This is a new adaptation of its pre-sign turn, refresh and same-envelope recovery logic. Its earlier local three-wallet result does not transfer. Use [station1 at 984043f](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7780368885) as ZIP, the extracted base as STATION, a fresh output path APP and the directory of all five [Debian assets](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/join1-demo-test-v0.1.0-pre.1) as DEBIAN. Authenticate the review commit and candidate.json digest independently. Python 3.12.16 with station1 dependencies and Node 24.24.0 for the checks. Preserve the separate Debian signer runtime.

~~~sh
set -eu
umask 077
export PYTHONDONTWRITEBYTECODE=1
python build.py "$BASE" "$APP" > app.json
cmp app.json evidence/client.json
python pack_node.py "$ZIP" SOVEREIGN-NODE-TEST-pages1.zip
python verify.py "$LOCK_SHA256" "$APP" SOVEREIGN-NODE-TEST-pages1.zip --debian "$DEBIAN"
python test_admission.py "$STATION"
node test_routes.mjs "$STATION" "$APP"
python paused.py "$STATION" "$APP" "$CHROMIUM"
~~~

The lock is a candidate fingerprint. It cannot approve its own publisher or a site serving altered executable bytes. The evidence here compares all five Debian digests with published release metadata and records the [prior installed Debian readback](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7777769789) separately. Without --debian, verify.py checks the browser and NODE bundle then exits 2. No fresh Debian service installation is claimed.

## Private operating boundary

1. Follow the [reservation](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7779169929). Record signed operator acceptances privately, including separate fault domains, hard cost limits, clock, disk, restart and incident coverage. The Debian kit requires compatible history and seat-a, seat-b and seat-c. Never auto-commission, copy signing state, reset the trust root or use a saved proof to resume signing. Stale or uncertain custody keeps writes paused.
2. A is the initial gateway, bootstrap and proof source to remove. B hosts the three authorized signing roles and **one** separately permissioned admission process. Losing B halts certification. C is an independently administered signer-free provider. Confirm independent entry and route renewal outside A. Unchanged station1 observe is pull-only. Use the separately supervised mirror for C with confirmed retention and a separate relay. Its HTTP edge serves committed proof CIDs only. The pages1 reader is optional archival research and does not replace the live mirror.
3. Gateways are replaceable HTTPS reverse proxies. Each proxies /turn/ROOM, /submit/ROOM, /feed/ROOM and published /ipfs/CID to the **same fenced authority on B** over approved authenticated private transit. Preserve Origin, set Host to the canonical participant host, pass X-TEST-Turn and OPTIONS, disable caching and POST retries. Never log reservation tokens. No direct access to the original relay or any alternative write route. A standalone station1 field gateway cannot handle turns. The site descriptor and the old Debian backend descriptor can have distinct session hashes. The adapter checks the enrolled backend against the same pins and exposes only the independently pinned site session. No enrollment rewrite.
4. After authorization, install the candidate ingress code outside the original kit. The private join-room service uses the original restricted account and loopback TLS, the kit's Python 3.13 environment, library path and the same spool, with the original relay stopped and fenced. The entry point is python -B admission.py KIT SPOOL PARTICIPANT_ROOM_SHA256. Include KIT/lib on PYTHONPATH for the packaged aiohttp. No process here needs the signing disk. Only one allocator can lock the local inbox directory. The original service would not take this lock. Verify exclusive use and disable bypasses before admitting anyone. The relay allows grants and transfers only. A turn lasts at most 75 seconds. It never confers finality. If a queue operation is ambiguous reconcile by original ID before any further action. No installed unit change is part of this commit.
5. Use the independently authenticated participant origin and network digest in the stable link. Keep the exact trust.json available even if directory service is interrupted. The static application requires a separate trusted delivery path. An origin able to replace its verifier remains a risk to first-time users. Use two or more pinned bootstraps with at least one outside A. The signed public directory lists C first under proofs and the surviving B gateway there as well for detached witness checkpoints. Keep private peer routing out of public records. Renew identical signed bodies at strictly increasing versions before expiry (maximum lifetime six hours). Preserve the latest verified height, route version and recovery boundary off disk.

## Bind and prove

Prepare a private CONFIG directory with exact trust.json, signed routes.json, site session.json bytes from B, and survivors.json with site, bootstrap, gateway and mirror HTTPS origins. The last three name the routes intended to survive removal of A. Origin strings cannot establish physical independence. Before admission and only during an approved idle window, run the following.

~~~sh
node route_check.mjs "$STATION" "$CONFIG" "$TRUST_SHA256"
node edges.mjs --private-idle-window "$STATION" "$CONFIG" "$TRUST_SHA256"
~~~

The first check is offline. The second reserves via each listed gateway, requires busy on all others and releases without signing. A split allocator refuses qualification. Any partial failure requires waiting for expiry before repeating in an idle window. Correlate responses with B's own logs. Record reviewer, installed component digests, trust and service configuration digests, roster, chain identity and authenticated prefix independently. Keep routes, private coordinates, backups and journals out of GitHub.

- Use three fresh wallets with overlapping Get TEST taps across at least two gateways. Require one tap each and no manual retries or duplicate grants. Retain timestamps, public request IDs and certificates. Check the three distinct IDs with the command below on a stopped public proof copy. Match the wallets separately. A ledger alone cannot attest taps or concurrency.
- On the Mac record the original receipt and encrypted backup. Test payments with concurrent users, interrupted sync, renewal, quiet periods, ordered restart and exact replay of pending IDs. Require one debit, credit, fee and nonce increment per payment. Verify feed recovery and finality independently.
- Witness full power loss of A before either fresh client starts. Use a physical cellular iPhone and a new desktop on a different network. Open the same URL without cache, imported proofs, coaching or manual routes. Restore locally, fetch the old receipt by CID from C, verify the latest certified state separately, then certify another payment. Verify direct and relayed paths separately with counters at both ends. Browser HTTPS, WebRTC, NODE libp2p and Circuit Relay are distinct.
- Below quorum preserve pending IDs and historical verification. Resume only with lawful custody. Verify original receipts, new certified payment and continuous prefix the following Montréal day without manual restart. Preserve redacted evidence in #188 and issue the decision only in #184.
- Full NODE additionally needs an empty cold installation using only independently authenticated software and trust, A off, one history **over 512 blocks and over 134217728 proof bytes** excluding duplicates, an early receipt, elapsed time, CPU, peak memory, disk and actual transfer counters. The h256 sample crosses only the byte boundary. No concatenation or extrapolation. The original 512-height limits in the participant, station1 and deployment tools remain. Qualify growth before relying on permanent operation.

~~~sh
python grants.py "$STATION" "$COPY" "$TRUST" "$TRUST_SHA256" "$CERTIFIED_ROOT" "$R1" "$R2" "$R3"
~~~

## Evidence scope

[Admission requests](evidence/admission.json) used inert bodies and a temporary inbox. [Routing and exclusion](evidence/routes.jsonl) used intercepted responses. [Chromium](evidence/paused.json) verified an archived proof with both directories absent in EN and FR. [Three grants](evidence/archived-grants.json) are h13 accounting fixtures. No new grants, wallets, live listeners, remote peers or physical devices are represented in these results. [Historical continuity](continuity/README.md) and [storage measurements](segments/README.md) use different original histories. Do not combine them into a field pass.
