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

The restricted development environment required `TEST_SOCKETPAIR=1` for the three TLS tests. That test switch uses same-UID anonymous Unix socket pairs. It does not affect either service. Re-run without this variable on Linux, then separately verify distinct service users, private socket permissions, the actual intake service, independent peer transport and socket activation. These checks, production TLS, the real witness feed, sustained operation and the external journey remain open.

## Private binding and process boundaries

After approval only. Obtain the exact common chain and preflight the [five independent policies](PILOT.md). Use new TEST keys and fresh storage. The authorized verifier exports a read-only feed containing profile.json, the full native history.jsonl, the original signed witness bundle for **every** height (1.json, 2.json, …) and head.json. Publish complete files atomically and replace head.json last. The head must be fresh for the same tip. A lagging or incomplete update cannot advance verification. Obtain the profile pin and SHA-256 of the canonical first bundle independently. ISSUER_SHA is the SHA-256 of the canonical issuer public policy. Both SHA-256 inputs exclude the trailing newline.

The form below uses variables only. Neither the origin nor any runtime is approved here. Use distinct canonical HTTPS origins without path or trailing slash. The site serves one stable versioned directory per chain. Both language pages share the same browser checkpoint at that path. Never silently move a user to a new origin. Absent browser state is visible and recovery from the initial pin requires an explicit choice. Retained heads constrain progress even after expiry. A fresh witnessed head remains mandatory.

```bash
umask 077
"$PY" -IB worker.py bind --feed "$FEED" --profile-pin "$PROFILE_PIN" \
  --anchor-sha256 "$FIRST_SHA" --issuer-sha256 "$ISSUER_SHA" \
  --gateway "$API_ORIGIN" --site "$SITE_ORIGIN" --js "$WEB/app.js" --out "$NEW_BINDING"
# Compare the printed digest against the accepted record before initialization.
args=(--feed "$FEED" --binding "$NEW_BINDING/binding.json" --binding-sha256 "$BINDING_SHA" \
      --keys "$FAUCET_KEYS" --state "$PRIVATE_VOLUME")
"$PY" -IB worker.py init "${args[@]}"   # exactly once on a new volume
"$PY" -IB worker.py serve "${args[@]}" --socket "$WORKER_SOCKET" --edge-uid "$EDGE_UID" \
  --intake "$INTAKE_SOCKET" --intake-uid "$INTAKE_UID"
```

* Run the worker as a dedicated non-root UID. Its only signing inputs are the dedicated TEST sponsor and grant issuer, in mode-0600 files named sponsor and issuer. User signatures remain in the browser. The worker needs no validator, transport, governor or witness key. The enrollment budget is 16 grants of 100 plus 14 fees, a maximum of 1,824 TEST. Each address has one reservation. The grant journal and transaction pool survive restarts. Never create a second writer.
* The operator-local native intake runs as a different UID via the pinned qualification.intake_bridge with --role-directory, --socket and --relay-uid set privately. Use separate protected setgid socket directories so group access is limited to each adjacent pair. Use service-manager runtime directories, check ownership and clean stale paths only after fencing the old service. Do not give the HTTP user access to any ledger or private volume.
* Use a third non-root UID for edge.py. Supply the public binding as a read-only copy with a separately confirmed digest. Provide one approved listening socket as systemd FD 3. Do not forward workstation ports. Keep the lab stopped and unrelated. The edge has no node directory, database, signer or loopback lab connection.

```bash
# Service manager invocation only. EDGE_PY has the pinned h11 installation.
"$EDGE_PY" -IB edge.py --binding "$EDGE_BINDING" --binding-sha256 "$BINDING_SHA" \
  --cert "$TLS_CHAIN" --key "$TLS_PRIVATE_KEY" --worker "$WORKER_SOCKET" --worker-uid "$WORKER_UID"
```

## Only one proposed public interface

One dedicated HTTPS API origin on 443, HTTP/1.1 over TLS 1.2 or later. Only GET /profile, /anchor, /head, /proof/{transaction-id}, /bodies/{end}/{count}?certified=1 with count 1–4. Only POST /accounts, /quote, /fund and /send with JSON and exact browser origin, plus their preflights. No cookies, peer routes, key management, recovery endpoint, administration or invitation route. Only the static subdirectory is eligible for eventual Pages review. Never serve the binding directory or wallet state. CORS constrains browsers and does not authenticate a payer.

12 concurrent handlers, 128 KiB input, 2 MiB reply, six-second read deadline. Per rolling minute per edge process, 480 admitted requests in total, 160 per IP and eight combined quote/fund POSTs per IP. Process restart clears these traffic counters. Durable payout limits remain. Direct remote address only. No trust in forwarding headers. Exhaustion means stop or wait. Monitor pending age, completed verified checks, confirmed payments, receipt readback, journal health, cost and supply. Do not count page views as completions. A shared IP may be limited. No claim of public traffic capacity or availability.

## Operations and refusal policy

1. **Health.** Compare DNS and TLS for the authorized route, the independently pinned static assets, /profile and /anchor, certified height, /head and an earlier receipt against a separate verifier. Check all four peer tips privately. Verify that a pending payment never looks final. A successful HTTP response alone is insufficient.
2. **Renewal and retention.** The separate witness process must issue fresh same-policy evidence well before its one-hour lifetime ends, including at an idle tip. Renew with at least 60 seconds left. Keep each original height bundle and full certificate immutable. Preserve receipts, round seals, full history, protected audit records, both journals and deployment pins together for the session. Back up before approaching 64 blocks, 512 audit records or 32 MiB of audit evidence. Stop intake early enough to resolve pending transfers. Export and verify archives before shutdown. No automatic reset, pruning, policy switch, indefinite service or migration. An expired head stops verification until authenticated renewal.
3. **Certificate rotation.** Verify the staged key pair, SAN, full issuer chain, validity, renewal cost and fingerprint privately. Drain the edge, leave the worker and ledger intact and restart only the edge with the new certificate on the same listener. Recheck external hostname validation, fingerprint, origin, before/after proof bytes and both languages. Roll back only to a still trusted unexpired certificate. Otherwise keep access closed.
4. **Shutdown and backup.** Stop new submissions and the listener. Reconcile pending identities, record the latest independent witness floor, drain and stop the worker and intake. Confirm exclusive custody before copying the complete cold encrypted volumes including any SQLite side files. Store faucet material separately from public evidence. Each validator operator retains exclusive control of signer state. Confirm archive, backup and binding digests independently.
5. **Restore.** Fence every previous writer and compare the latest protected checkpoints and journals with independent operator records. Restore only the latest consistent copy into an empty isolated environment. Never reinitialize or roll back a signer. Recheck UID boundaries, binding, hashes and fresh feed before serve. Reconcile the original transactions, fees and public receipt bytes after restart. Stop on any missing state, unexplained fee, uncertain custody, cost change or disagreement. Preserve discrepancies privately.
6. **Opening remains closed.** Require infrastructure and Deployment Authority approval, an accountable operator, C$0 compute, storage, transfer, backup and TLS, approved private enrollment and the independent pilot. On the exact authorized route require fresh external desktop and physical cellular phone checks across EN/FR, funding, payment, receipt, restart and independent replay. Only then seek normal Pages publication. No change to consensus, admission, founding decisions, protected release or Financial Genesis.
