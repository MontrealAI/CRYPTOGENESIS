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
unset PYTHONPATH
```

The archived test freezes time only in its test processes. It uses local TLS and pin-specific test certificates, EN Chromium and FR touch emulation. A returning browser checks its retained h4 against the h7 ancestry and reopens the original payment. The worker verifies all intermediate receipts even on a single h4 → h7 refresh. Missing originals, altered pages, wrong anchor, rollback, expiry and corrupt storage fail closed. The membership test re-signs outer certificates around eight incorrect changes. Separate synthetic tests exercise faucet and payment admission, an interrupted response, exact retry, rate limits, same-tip renewal after expiry, wallet recovery and pending-only behavior. The adapter tests are not pilot evidence.

The restricted development environment required `TEST_SOCKETPAIR=1` for the local TLS tests. That test switch uses same-UID anonymous Unix socket pairs. It does not affect either service. Re-run without this variable on Linux, then separately verify distinct service users, private socket permissions, the actual intake service, independent peer transport and socket activation. The dedicated Linux PR job exercises four service identities, real native rounds, private sockets, TLS with a disposable test CA, authenticated checkpoint publication and cold recovery. This is a single runner. Production hostname and external deployment qualification remain open.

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

The public contract is limited to GET /profile, /anchor, /availability, /head, /proof/{id}, /bodies/{end}/{count}?certified=1 for count 1–4, plus POST /accounts, /quote, /fund and /send and their preflights. The edge checks Host, browser Origin, body type and size. Current limits per process are 12 handlers, 128 KiB in, 2 MiB out, 480 requests/minute total, 160 per IP and eight combined quote/fund POSTs per IP. Restart clears these traffic counters. The worker separately enforces durable daily grants, one reservation per address, ledger balance and nonce rules. No proxy trust. Keep operator controls private.

For the CI evidence, verify the SHA256SUMS digest out of band before extracting trusted values. In the evidence directory run `sha256sum -c SHA256SUMS`, read the profile, first and head digests from pins.txt, and run `"$PY" -IB "$ADAPTER/publish.py" "$PWD" "$PROFILE_PIN" "$FIRST_SHA" "$HEAD_SHA" --historical`. Compare the certified block, transaction and receipt to the reported pins. Only the final head uses historical time for this offline command. Public deployment requires fresh evidence.

The browser contract test uses a separate disposable four-block fixture. Two addresses request funding against the same sponsor state. The second wallet must recover its obsolete quote from a newer certified checkpoint. The test exercises review and cancellation before signing, drops the successful payment POST reply, reopens the worker, switches to French, retries byte for byte, verifies the receipt without a wallet, recovers on a fresh browser profile and checks refusal while offline. It neither enrolls independent operators nor establishes physical phone results.
