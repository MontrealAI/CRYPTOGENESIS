# Community TEST preparation · Préparation du pilote TEST

**Private engineering candidate. No service is open.** Separate from the merged-wallet staging recipe in the parent directory. No workstation ports, invitations, public links, rewards, SOV conversion or production changes. Nothing here authorizes deployment or adds a launch condition.

**Candidat technique privé. Aucun service ouvert.** Conserver la trousse Ubuntu à part. Aucun port public, aucune invitation, récompense ou conversion en SOV. Ce travail ne modifie ni le lancement ni les autorisations. [Protocole bilingue pour cinq exploitants](PILOT.md).

## What to verify first

The h7 archive was originally produced by the earlier #196 lab wallet and gateway. This branch rechecks that history. It does not claim new live payments. The additional [round records](h7-rounds.zip) are the public portions of the original validator-0 seals. They omit only the duplicate native block and single candidate body. The verifier restores those fields from the exact [h7 archive](../seat-h7.zip), authenticates all seven seals and compares them with native archive replay. The original receipt is before.json inside that archive.

| Archived TEST evidence | SHA-256 |
| --- | --- |
| Original seat-h7.zip | `ff996f8a32c4fb0895e0dbe1550b5af57a729a9bc577428a13031ceb6c679b61` |
| Public h7-rounds.zip | `503e7730418593ced259d3cbfb4f0ca8d084490c9ffcfdf9fc6074318b3a9ec1` |
| Original first checkpoint, canonical without LF | `551a1d5bde530b8ca7bc2d5fa576a2626db827b7da58a45eae97143013cbdad7` |
| Original h4 receipt, exact bytes | `613c080ba4dd4c1e8c7e6d11b10ae42b8ace8844a302c5a1066406c202d37cdf` |

```bash
# From research/genesis_test/community in a clean checkout
sha256sum -c SHA256SUMS
# PY points to an isolated Python with the verified f1451c5 wheel and Wasmtime installed.
"$PY" -IB audit.py --historical
```

Expected result at the original verification time on this **one-admin** fixture. Validator-3 precommitted and certified h4 (7 TEST, fee 9) and h5 (governed replacement). Validator-4 did both at h6 (3 TEST, fee 9). The h7 fee account has 64 TEST. Every account and the total reconcile. Historical replay cannot assert current freshness, failed quorum, physical separation, outage or independent custody. Never use these old pins to start a pilot.

## Exact build and recheck

Use Linux x86-64, CPython 3.12, OpenSSL 3.5+ and libsodium. Follow the [parent preparation](../README.md) for the pinned unsigned input at f1451c5747db481977bc0b1bf2aac89130108ad7, artifact 16789633410, SHA-256 `bd169d00519f657dc831eba16ab9d5940a71ce0870384da8d0dd956c41141550`. Wheel SHA-256 `ddc362a25a0e2c180ce6591ddffa03506b5bedab456c450f81e862fdd58aaaff`. Wasmtime 51.0.0 wheel SHA-256 `cb4a48bae3de3c0ca99a67e05debbe4bfe48bea7f25ac71ee42fb3fd681ef93c`. Use a separate output path. This candidate does not reuse the lab service, its secrets or its JS. The dedicated ingress uses h11 0.16.0. The runtime checks its Python source digest as defined in edge.py. Record the full Git commit with the SHA256SUMS digest, binding digest, exact static assets, TLS leaf fingerprint, admission record and operator acceptance before any external trial.

```bash
# BUILD is the output of ../prepare.sh. WEB must not yet exist.
bash build.sh "$BUILD" "$WEB"
PY="$BUILD/env/bin/python"
"$PY" -IB audit.py --historical

# Use a disposable development interpreter with Playwright, Chromium and h11 0.16.0.
# Load the verified prepared packages first. No incoming credentials or pilot state.
export PYTHONPATH=$("$PY" -IB -c 'import sysconfig; print(sysconfig.get_path("purelib"))')
python3 -B test_cohort.py
python3 -B test_audit.py
python3 -B test_membership.py "$WEB/app.js" --chromium "$CHROMIUM"
python3 -B test_edge.py "$WEB/app.js" --chromium "$CHROMIUM"
python3 -B test_intake.py "$WEB/app.js"
python3 -B test_browser.py "$WEB/app.js" --chromium "$CHROMIUM"
python3 -B test_return.py "$WEB/app.js" --chromium "$CHROMIUM"
# Extended real-time regression, with a disposable signed history
python3 -B test_long_history.py "$WEB/app.js" --chromium "$CHROMIUM"
unset PYTHONPATH
```

The archived test freezes time only in its test processes. It uses local TLS and pin-specific test certificates, EN Chromium and FR touch emulation. A returning browser checks its retained h4 against the h7 ancestry and reopens the original payment. The worker verifies all intermediate receipts even on a single h4 → h7 refresh. Missing originals, altered pages, wrong anchor, rollback, expiry and corrupt storage fail closed. The membership test re-signs outer certificates around eight incorrect changes. Separate synthetic tests exercise faucet and payment admission, an interrupted response, exact retry, rate limits, same-tip renewal after expiry, wallet recovery and pending-only behavior. The adapter tests are not pilot evidence.

The restricted development environment required `TEST_SOCKETPAIR=1` for the local TLS tests. That test switch uses same-UID anonymous Unix socket pairs. It does not affect either service. Re-run without this variable on Linux, then separately verify distinct service users, private socket permissions, the actual intake service, independent peer transport and socket activation. The dedicated Linux PR job exercises six service identities, real native rounds, private sockets, TLS with a disposable test CA, authenticated checkpoint publication and cold recovery. This is a single runner. Production hostname and external deployment qualification remain open.

## Private Linux operator build

[Installation, binding, pause, shutdown, restore and external acceptance](RUNBOOK.md) · [Five independent operators](PILOT.md).

The PR adds an isolated-service CI job with separate TEST UIDs. Its new three-block history and the archived seven-block history are distinct. The native TEST peers produce full certified round seals. The test witness keys attest the same commitments. The signer-free publisher verifies the seals and signed witness statements before the worker uses them. The TLS client checks a locally issued certificate and IP SAN against a disposable CA. This does not qualify a public hostname or independent operation.

Use the exact wheel files named in pack.py from the verified #196 Linux bundle, or from its original inputs. Use Python with h11 0.16.0 installed. The builder pins its sources and licence, includes no lab server and ships no secrets. Run from this directory.

```bash
sha256sum --check SHA256SUMS
bash build.sh "$BUILD" "$NEW_WEB"
python3 -IB pack.py "$WHEELS" "$BUILD/browser" "$NEW_WEB/app.js" "$NEW_ZIP"
python3 -B test_lasting.py "$NEW_WEB/app.js"
```

The last command uses the development environment specified above. It exercises 101 signed blocks and 17 grants, refuses the next reservation against an explicitly selected daily budget, and tests renewal under a simulated clock. Use TEST_SOCKETPAIR=1 only for local development where named sockets are unavailable. It is never used by either service or the Linux isolation job.

The returning-wallet check covers a signed change at block 13, cold verification
at 36, and extension to 40. It changes one signature at a time in each family
and checks that the signed floor survives rejection and one-page repair. It
also exercises serial fallback, rollback and expiry. The longer test measures
reopening the browser separately from checking again within the same tab.

The integrity-pinned browser bundle includes the worker source. On return, up
to eight workers check cached certificates and block digests with the locked
Wallet implementation. Each has at most one four-block page in flight. The
main thread checks results in height order against the current roster, parent,
receipt and witnessed state. It drains pending checks and verifies any page
containing a validator replacement serially. Missing worker support, a blocked
start or a worker timeout selects full serial verification. Invalid signatures
fail the operation. Worker replies and memory entries are never saved to disk.

The longer regression uses two local HTTPS workers, one clock and one host. Both
empty Chromium profiles encounter a real 429, retry the same page and stop at
128. Restart each browser on the opposite API with the same origin. Require all
272 successful pages exactly once per profile through block 1,088, the block 1
receipt and the same signed tip. Reopen each profile and require zero history
requests. Report API response counts and body bytes separately from browser
navigation time. The preload, failed connections, TLS and static site are
outside those byte counts. No independent operation or native round claim.

To keep this fixture for signer-free replay, add `--export history.zip` to the
extended regression. Keep the printed SHA-256 separately. From the authenticated
source and installed pinned dependencies, run
`python3 -B replay_pages.py history.zip "$EXPECTED_SHA256"` offline.
The versioned archive contains public certified blocks, profile, first and last
checkpoints and a receipt identifier. Replay checks native transitions at the
historical witness time. It requires neither the original website nor keys.
The browser's 16 MiB portable export limit is unchanged.

The public contract is limited to GET /profile, /anchor, /availability, /head, /proof/{id}, /bodies/{end}/{count}?certified=1 for count 1–4, plus POST /accounts, /quote, /fund and /send and their preflights. The edge checks Host, browser Origin, body type and size. Current limits per process are 12 handlers, 128 KiB in, 2 MiB out, 480 requests/minute total, 160 per IP and eight combined quote/fund POSTs per IP. Restart clears these traffic counters. The worker separately enforces durable daily grants, one reservation per address, ledger balance and nonce rules. No proxy trust. Keep operator controls private.

For the CI evidence, verify the SHA256SUMS digest out of band before extracting trusted values. In the evidence directory run `sha256sum -c SHA256SUMS`, read the profile, first and head digests from pins.txt, and run `"$PY" -IB "$ADAPTER/publish.py" "$PWD" "$PROFILE_PIN" "$FIRST_SHA" "$HEAD_SHA" --historical`. Compare the certified block, transaction and receipt to the reported pins. Only the final head uses historical time for this offline command. Public deployment requires fresh evidence.

The browser contract test uses a separate disposable four-block fixture. Two addresses request funding against the same sponsor state. The second wallet must recover its obsolete quote from a newer certified checkpoint. The test exercises review and cancellation before signing, drops the successful payment POST reply, reopens the worker, switches to French, retries byte for byte, verifies the receipt without a wallet, recovers on a fresh browser profile and checks refusal while offline. It neither enrolls independent operators nor establishes physical phone results.

### Portable transfer v1

See the bilingual [offline guide](RUNBOOK.md). Binding emits two static assets beside the wallet.
No additional API or wallet storage is required. The wallet builds a data-only copy from
the exact certified blocks already checked. A file is canonical UTF-8 JSON Lines with LF
after every record. Record 1 pins format, verifier version, chain, reference to the first
checkpoint, transaction, inclusion height, last height, SHA-256 of the canonical receipt
without LF and SHA-256 of all remaining bytes including LF. Then come the receipt
(packet and certificate), witnessed head and certified blocks from 1 through that head.
A digest alone supplies no authority. Authenticate the verifier and trust file separately.
The local worker checks historical statements at issuance, dual certificate quorums,
parent links, replacement authorizations and unique inclusion. A pair must have identical
receipt hashes and extend the earlier certified prefix. No fetch, analytics or signing.
A receipt need not be the latest one. Check the transaction against an independent record.

This format carries the entire prefix, with a 16 MiB and 16,384 block copy limit and
a two-minute offline check timeout. These are browser export constraints only. Beyond
them keep the full signer-free archive. Do not infer phone performance or general
protocol support. Keep the deployment-specific files and trusted digests together
in an independently maintained archive. A new binding changes the service identity.
Never point it at live or restored state belonging to an older binding.

Reproduce the archived example without a running wallet. Save the [original seven-block
r2 ZIP](https://github.com/MontrealAI/CRYPTOGENESIS/blob/09c30faf5328b51a20beb132896ab4dae37c2f78/docs/continuity/SOVEREIGN-WALLET-NODE-r2-h7-TEST.zip?raw=true)
as r2.zip. Use `checker-template.html` from the verified [historical Wallet r5 kit or exact r5 source build](https://github.com/MontrealAI/CRYPTOGENESIS/tree/2c425115c171fe3790780b39731552194511852f/research/genesis_test/community), not the current build. The historical template must match SHA-256 `909fc9ef4379b9a80e1f394ee94fc768448ef9cdcfe0f6026ce887352ffd1797`.

```bash
python3 -IB reproduce_payment.py r2.zip "$R5_WEB/checker-template.html" ../example
```

Compare both trust files against [the independent record](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7726940421)
before opening verify-payment.html. Select trust.json, h7, then h4. Expect the same
7 TEST payment, 9 TEST fee and seat-d → seat-e at 5. Historical re-export only.
Pour l’exemple archivé, contrôlez les empreintes, puis sélectionnez trust.json,
la copie h7 et la copie h4. Attendez-vous à un seul paiement de 7 TEST, à des frais
de 9 TEST et à la relève au bloc 5. Cet exemple local ne prouve aucune activité en direct.

### Reproduce the private two-gateway exercise

The wallet and the returned payment stay at the original site origin. B has no faucet
keys, grant pool or grant API. After one grant on each of two wallets the operator
pauses new grants. The browser persists the original signed payment and verifies old
and new receipts against the same TEST origin. Pending at two seats means no certified
inclusion was observed. A browser alone cannot diagnose why a network stopped.

Use the disposable environment above, the installed [NODE r3](https://github.com/MontrealAI/CRYPTOGENESIS/commit/74526394c9a289dd4e9a7d3597152d15469205d6)
and an absolute path to its kit. Check the NODE ZIP SHA-256
`6523b5a97e3d58c9fcc234f96b9bd6e5430bc5744c4374479b9d2c529fc75d7a`.
Use the private staging kit only. All keys in this exercise are newly generated
fixtures. Never use an operator home, a live route or real credentials here.

```bash
export APP="$WEB/app.js" OBSERVER CHROMIUM
export PYTHONPATH=$("$PY" -IB -c 'import sysconfig; print(sysconfig.get_path("purelib"))')
python3 -B test_hybrid.py ../new-test-history
unset PYTHONPATH
python3 -B pack_hybrid.py ../new-test-history ../history.zip
```

A fresh run has fresh pins. The active peer set and both listeners are on one
machine. The two feed directories use the same witness fixture. The local harness
calls native admission directly. Separate Linux CI exercises private worker sockets.
Use the recorded ZIP digest and first checkpoint digest from a separate trusted
source. Authenticate the NODE kit and this replay tool independently of the ZIP.

```bash
"$OBSERVER/env/bin/python" -IB replay_hybrid.py "$OBSERVER" ../history.zip "$ZIP_SHA" "$FIRST_SHA"
```

Expect seven blocks with a 7 TEST transfer at 4, replacement at 5, 3 TEST transfer
at 6, fees of 9 on each transfer and all 10,000 TEST accounted for. The replay
compares both wallet copies byte for byte with the certified prefix and checks
precommit and block signatures. Event timing and operator independence cannot
be inferred from the archive. A sender cannot supply the verifier's trust root.

Pour la reprise autonome, vérifiez séparément la trousse NODE r3, le programme,
l’empreinte ZIP et le premier point de contrôle. Exécutez la dernière commande hors
ligne. Attendez sept blocs, deux paiements de 7 et 3 TEST, des frais de 9 TEST chacun,
la relève au bloc 5 et un total de 10 000 TEST. Exercice local, sans preuve
d’indépendance des exploitants ni de disponibilité actuelle.

## Native Job receipts · Reçus de mission

This private reader supports ordinary fee-paying Jobs on the four-seat valueless
Compute v1 profile only. Its read path checks certified history, action signatures,
accounts, deadlines, escrow and resolution. A receipt reports the action at
inclusion. Only settled Jobs paid the worker. Reviewer identity on the ledger
does not establish independent custody or human acceptance. Full native replay
also checks state roots and round votes. No new write endpoint or public service.
Earlier payment-only histories retain their original genesis and receipts.

Le lecteur privé vérifie les missions ordinaires du profil Compute v1 sans
valeur. Le reçu décrit l’action à son bloc. Seul l’état « settled » confirme le
versement. Une signature ne prouve pas l’indépendance de l’évaluateur. La
relecture intégrale vérifie aussi les racines d’état et les votes des validateurs.
Aucun service public, aucun droit de signature.

For this reproducible private exercise use the installed pinned Wallet Python
dependencies, Playwright and Chromium. Put the matching NODE source directory
on PYTHONPATH. LAB is the [reviewed input revision](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/tree/dffa7f463a3f5fbf89324643fb439a7c787d21b5/experiments/continuity_receipts)
with its rebuilt verify.html. CASES contains A and B. REFS contains the two
separately authenticated TEST1 lines in [A then B order](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7739645253).
Use empty output paths. The first command creates a new isolated fixture with
volatile keys and simulated judgments. Skip it to verify existing evidence.

```sh
python -B test_job_cycle.py history "$LAB" "$CASES" "$CHROMIUM" "$REFS"
python -B test_job_replay.py history "$LAB" "$CASES" "$EXTERNAL_HISTORY_PIN"
python -B test_job_wallet.py history "$WALLET/app.js" "$CHROMIUM" copies
```

The external pin is SHA-256 of the canonical object with profile, first and
head. Authenticate it separately. The last command uses disposable loopback
TLS and the archive clock. Two distinct historical payment cases are work
inputs. All commissions, reviews, acceptances, resolutions, handover and the
last payment use a single separate Compute history. No conversion or imported
balances. No real operator independence, field trial, savings or revenue claim.
