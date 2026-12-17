# SOVEREIGN Ω NODE ∞ · The network is the backend

**Private TEST only · Essai privé sans valeur.** One physical host still stops finality if lost. No public payment URL is authorized. La perte de cet hôte suspend les paiements. Aucun accès public n’est autorisé.

[Private operating scope](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7793802711) · [Software inventory and deployment status](inputs.json) · [Evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188)

## Choose a role · Choisir son rôle

| Goal | Start here | Scope |
|---|---|---|
| Read locally on Ubuntu / Vérifier localement | [Offline u1 release](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/join1-node-offline-test-u1) | Unsigned preview, local Helia, no sharing. Keep mesh1 intact. The bundled h11 example is separate. |
| Prepare the private preview / Préparer la démonstration | [Host check and exact build](https://github.com/MontrealAI/CRYPTOGENESIS/blob/7fa1fa46ad6620d762154574c186296eae50f847/research/genesis_test/join/native/multiuser/live/continuous/commission/single_host/README.md) · [Guest steps](https://github.com/MontrealAI/CRYPTOGENESIS/blob/7fa1fa46ad6620d762154574c186296eae50f847/research/genesis_test/join/native/multiuser/live/continuous/commission/single_host/GUEST.md) | Vincent operates a separate Debian 13 guest and holds the only active journals. Test the real shutdown and boot there. Never import a lab directory. |
| Preserve history / Préserver l’historique | [Mirror operator guide](../../../../mesh/passage/mirror/START-HERE.md) · [Authentication and field requirements](../../../archive_trial/README.md) | Signer-free, sharing off. Wait for review, independent verification key and exact signed downloads for operational installation. |
| Serve browser requests / Desservir les navigateurs | [Direct HTTPS and replaceable relay](https://github.com/MontrealAI/CRYPTOGENESIS/blob/caec54da3f5296c39bd30a36bda2806f2e3d141a/research/genesis_test/join/native/multiuser/live/continuous/commission/node_access/README.md) | Disposable loopback study. Do not forward these ports. A separate qualified deployment is required. |

The guest starts with a planning allocation of 4 vCPUs, 8 GiB RAM and an encrypted persistent disk of at least 12 GiB with 8 GiB free. Build space, backups and growth are extra. The preview example stops at height 12, including activation. It admits grants of 100 TEST plus 14 fee and transfers plus 9 fee. Pausing preserves history. Never reset a ledger to refill a faucet.

**En français.** Conserver mesh1 et toutes les salles existantes. Vincent garde seul les journaux de signature de la machine virtuelle. Vérifier l’espace libre, l’horloge, l’arrêt propre et le démarrage automatique sur l’hôte réel. Le plafond de douze blocs de l’exemple ne convient pas à une ouverture permanente. Les preuves anciennes ne donnent aucun solde disponible.

## Browser access and the C$0 boundary

1. Prefer an existing, operator-controlled HTTPS origin on TCP 443 reaching an isolated NODE gateway. Serve the static wallet separately, under the project path. Authenticate the verifier, initial pins and route key independently. Require a trusted renewable certificate, the exact allowed site origin, browser preflight, no caching of dynamic state and no automatic POST retry. Keep private signing, admin, spool, proof ingestion and local ports off the route.
2. If inbound routing is unavailable, use a separately accepted reachable NODE relay with authenticated private transit. Exercise failure of each endpoint and bootstrap. Bind one reservation to its gateway and directory version. A lost reply requires reconciliation of the same ID. The shared admission queue remains a single failure domain. No independent failover claim.
3. This test uses native TCP libp2p, signed discovery, GossipSub and Circuit Relay v2 between NODE roles. Browser traffic uses HTTPS. WebRTC peer proofs require a separately tested signaling and connectivity path. WebTransport and secure WebSocket support have no field result here.
4. Public intake stays **off** until the route owner confirms no incremental fees for bandwidth in both directions, requests, DNS, certificate renewal, storage, power arrangements and backups. If a provider meters usage, require hard no-overage enforcement before charges, no paid fallback and tested cutoff. Limit disk, work files, backups and traffic separately. The lab's process limits and proof quotas cannot cap an ISP bill. No eligible public route has been demonstrated.
5. On the exact guest, prove unattended boot and next-day continuity, real cellular Safari and independent desktop access, three simultaneous grants, fresh certified balances, recovery, a pending payment through loss of quorum, manual pause and restoration. Keep only redacted references in [#184](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184). The two-operator archive outage trial can proceed separately when its own approvals arrive.

**Accès.** Privilégier la passerelle HTTPS du NODE sur le port 443. Si l’hôte ne peut recevoir de connexions, qualifier un relais indépendant. Exiger une autorisation distincte de la voie retenue, un certificat renouvelable et un plafond sans dépassement incluant trafic et sauvegardes. En l’absence de ces garanties, maintenir les écritures publiques fermées.

## Reproduce the propagation test

Use the [challenge prerequisites](../README.md) and a checked mirror2 lab installation. Use disposable Debian 13 amd64 with Node 24.24.0, Python 3.12.16, OpenSSL 3.5.10, Wasmtime 51.0.0, aiohttp 3.14.5, cryptography 50, Playwright 1.62.0, certutil and the pinned kit Chromium. Keep the full lab private. From the parent challenge directory, APP points to that installed reader. BUILD points to the output of the private build above. Use this PR checkout for the challenge code.

~~~sh
set -eu
umask 077
: "${APP:?}" "${BUILD:?}"
sha256sum -c network/SHA256SUMS
WORK=$(mktemp -d)
python -I -B audit.py "$APP" network/history.json.xz \
  --sha256 94e9c69144eef49121e1bc3e6603b7e41cf6deb57d81c9824b4d50c52cf5454a > "$WORK/replay.json"
cmp "$WORK/replay.json" network/ledger.json
RUN="$WORK/fresh"
python -I -B -u propagate.py --fresh-lab "$RUN" "$BUILD/fronts" \
  "$BUILD/builds/candidate/web" "$APP" "$BUILD/private/chromium"
python -I -B audit.py "$APP" "$RUN/public-history.json.xz" --from-run "$RUN"
python -I -B check_helia.py "$APP" "$RUN"
~~~

The first replay uses the supplied synthetic public proof graph without signing. The fresh test creates new identities. Its controller observes the local verified marker and asks the installed loopback publisher to announce each new target. The subscriber must actually receive the hint before fetching. It executes each new height, then a separate process imports that observer’s committed bytes into Helia. Initial pins come from the fresh local laboratory. The test rejects a mismatched signed hint and fails if it misses a height. The observer never participates in consensus. A slow consumer on a real network must catch up from a later verified head.

A lab run keeps distinct publisher, follower and mirror stores to measure the paths separately. It uses 64 MiB payload allowances per store, excluding metadata. The offline reader streams one object at a time directly from a stopped Helia copy and creates no second proof store. Opening the copy can update local storage metadata. Use only a trusted, quiescent test copy. No serving, peer connection or fallback source is provided.

**Relecture.** Le premier contrôle vérifie l’historique synthétique sans signature. Le deuxième crée une expérience indépendante. Le troisième vérifie le reçu du bloc 2 à partir d’une copie locale du miroir, puis refuse les mauvaises références. Ne jamais publier les répertoires de travail, les clés, les sauvegardes ou les journaux.

## Check a closed archive without a signer

An authorized custodian can use the same reader with a separate stopped copy of the original h516 Helia store. Obtain independent pins and the expected target from the authorized records. Use the [exact receipt and digests](../../../archive_trial/mirror2.json) only after authenticating them. No h516 proof input is distributed here. Do not reconstruct its signing state.

~~~sh
python -I -B helia_receipt.py "$APP" "$COPY/ipfs" "$COPY/pins.json" "$COPY/target-516.json" \
  43cb86ccae2644a9236e4d06f00a4ce89a955111b61c8edf72853c3cb3e0354c \
  dcd46f1189f26c785b153aa0d5ca70e70883863e1653da80ea6b10e292e92d89 \
  bafkreif3xuekimohffvbcnsmcotclwrgdvv6o7nau2hzix4oleqpngziri \
  2e4e536e16de5c2f5e9844fa6ad8606e6b55cd9cef687edd0084d808304e7680 --quota 536870912
~~~

## What passed on one machine

Each row used a distinct TEST history. All signing simulations ended. These results authorize no operator, route, vote or software distribution.

| Trial | Observations |
|---|---|
| [Private preview, six blocks](inputs.json) | Two concurrent grants and two payments. Both fronts and the relay closed. At height 5 all three journals sealed with zero pending. An old receipt verified with signing offline and new intake returned 503. The same three journals resumed, an encrypted restore returned 84, and a payment reached 70. Other wallet 86. Two 25-object audits matched. Manual pause hid the balance. |
| [Static site, five blocks](static.json) | Three grants. Relay down for the first. With the initial site, direct endpoint and proof listener stopped, the loaded wallet sent 7, paid 9 and verified 84 through the relay in 23.744 s. With signers and both write paths stopped, two fresh French browser sessions verified heights 2 and 5 using the second static site and cold Helia. |
| [Live events, eleven blocks](propagation.json) · [Trace](trace.txt) · [Native audit](ledger.json) | Three overlapping grant requests across two gateways. Six payments. Nine known-ID repeats. Each scheduled proposer absent once at heights 5–8. Two voters at 8 left the payment pending with HTTP 503. Its original ID settled once at 9. The earlier roster authorized D → E at 10. B, C and E certified the restored wallet’s payment at 11. Historical wallets 69, 67 and 64. Total 10,000 TEST conserved. |
| [Cold receipt from that live trial](cold.json) | Full native replay using Helia alone in 3.445 s. Refused a different transaction, tip and chain. Repeated the original verification. |
| [Separate closed h516](archive-receipt.json) | Clean copy of the retained local Helia store, Debian reader. Replayed 516 heights in 103.596 s and matched the original height-2 receipt and transaction. Index contained 2,066 visible objects and 285,468,728 payload bytes. Directory allocation 308,436,992 bytes. No source ZIP or peer in replay. |

During the live trial 12 messages arrived, including one deliberately incorrect tip rejected by native verification. Eighteen direct reads reached height 4. After provider and relay replacement, 28 circuit reads reached height 11. The deliberately unavailable routes yielded 9 failed reads and 12 dial errors. There were 46 successful object transfers, 7,249,097 payload bytes and 7,942,144 allocated bytes in Helia. Ten legacy aliases verified. Time from each new marker observation through retention ranged from 319 to 2,412 ms, including startup and the negative control. The observer process used 6.174 CPU seconds and peaked at 57,144 KiB. The transport process peaked at 107,616 KiB. These exclude the rest of the system and wire overhead.

After one HTTPS front stopped, the historical receipt took 5.264 s, wallet readiness took 19.380 s from navigation and 8.913 s from import. These are individual local observations. The ledger proves settlement, while the trace reports timings and outages. Neither establishes physical independence. The 11-block and 5-block tests use disposable four-seat software. The three-seat Debian guest still needs an integrated browser deployment test. The lab uses ephemeral transport identities and shared trust setup. Persistent operator identity, independent bootstraps, provider billing controls and real network recovery require field evidence.

**Résultat local.** Les onze blocs ont été vérifiés pendant leur production, avec 18 lectures directes puis 28 par relais. Le paiement en attente a été certifié une seule fois. Le reçu de l’archive distincte de 516 blocs reste vérifiable hors ligne. L’essai physique, l’accès cellulaire, la reprise le lendemain et la distribution authentifiée restent à confirmer.
