# JOIN continuity • disposable integration laboratory

This experiment combines PR 217 at fffd1d804343c480d5f8627e4ee756294704c78c and PR 219 at a9f711b3745ea4a9f100486a47f0b13fa6de33e7 on a310eda97186aa35b7d28cef66cc89e95c1817f7. Their 32 and 9 files do not overlap. Their policies do. The unmodified source union has Git tree c17a7419432ef4236024275820d078c4d2a17469. No service default, public route, installed host or consensus parameter changes.

Only use a fresh disposable worker with sufficient headroom. See [the separate cutover decision](CUTOVER.md). This code cannot deploy to the installed guest.

## Reproduction

Use the [packaged private kit and web client](../single_host/README.md), Python 3.12 with Playwright, aiohttp and cryptography, the pinned Debian kit dependencies, certutil and OpenSSL. B is the absolute private build directory with private, fronts and builds/candidate/web. Run from this directory with no installed services. The harness refuses known production paths, checks the two package inventories and binds only to loopback.

~~~sh
set -eu
umask 077
D=$(mktemp -d)
mkdir "$D/temp"
export TMPDIR="$D/temp"
python -I -B test_read_only.py
python -I -B test_restart.py
python -I -B -u trial33.py --fresh-long-lab "$B/private" "$B/fronts" "$B/builds/candidate/web" "$D/room" >"$D/trace" 2>&1
~~~

No automatic replay of a failed signing session. An unclean exit requires quarantine. The fresh lab creates private signer material. Never upload the work directory, wallets, logs with private data, TLS keys, journals or enrollment directory. Only public, CID-checked certified objects and redacted observations belong in evidence.

The initial service boots below 12. Two English and French wallet grants and two payments lead to height 5. The lab then calls the original orderly stop and sealed checks, verifies the pause and enrollment, and prepares two databases from public proofs. An explicit test-only factory substitutes the combined middleware at the sole locked relay while keeping the enrolled private policy unchanged. It never patches a certificate check, service binary, response, balance, browser fetch or signer result. The original wallet must recover its old receipt offline and its encrypted account online.

The successor uses the PR 219 managed gate with two replayed proof copies. The PR 217 meter enforces grant count, sponsor reserve, feed and disk headroom after ordinary policy checks. Requests are serialized and release stays available. The three later grants and 24 one-unit transfers should reach height 32. The five-grant cap must then be empty. The target is one fresh payment of 5 plus fee 9 at 33 from the restored wallet and balances 10, 10, 40, 70, 86. These are acceptance criteria. Use the evidence log for actual results.

For independent replay use a separate directory containing only the public objects. Install the pinned Wasmtime dependency and set FIRST and LAST from an independent record. The receipt and seal CIDs identify the full raw certificates. The report checks ownership-related account state through native execution and reports balances and nonces at every height. It uses a full cold replay.

~~~sh
python -B report.py "$COPY" "$FIRST" "$LAST" > "$D/report.json"
~~~

## Resource boundaries

Raw proof serving is bounded to 1 MiB per object. The observer test exposes only an approved CID set with a separate TLS identity, persistent SQLite budget, four concurrent reads and 32 accepted attempts per second. It has no connection to the signing service and no credential mounts in the serving interface. Test listener, operator stop and supervisor are laboratory tools. The restart demonstration covers only the disposable observer. No automatic restart of an unsealed signer is allowed.

The signer still publishes a growing legacy manifest and full feed and replays prior history. The archive adds one row and a linked four-object replica step per new height. Feed parsing, legacy prefix hashing and archive root reconstruction still grow with history. Legacy manifest retention and repeated cold-prefix audits have quadratic cumulative cost. The ledger, owner state and local databases grow. Disk, cache and feed ceilings still require forward migration. The present bridge refreshes synchronously and can delay the event loop. A deployment needs durable external floors, independent copies, bounded page publication, process isolation, measured latency and safe recovery after partial publication. The low-level gate cannot prove provider or network costs.
