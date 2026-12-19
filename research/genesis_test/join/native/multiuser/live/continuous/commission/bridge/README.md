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

## Separate native signing fixture

Use the same B and a new D as above. This second path keeps the installed participant wallet, localhost HTTPS fronts, shared gateway, publisher lock and one-item mailbox. It replaces the browser signer controller with a separate native Python process running three TEST seats and a disposable sponsor. The controller loads the pinned TEST roles from the verified kit and binds the original native ledger, vote rules and journal implementation. No imported keys or operator data are accepted. Its own signer process is never relaunched. No claim of process-level independence between the three signing roles follows.

~~~sh
umask 077
D=$(mktemp -d)
mkdir "$D/temp"
export TMPDIR="$D/temp"
python -I -B -u live.py --fresh-long-lab "$B/private" "$B/fronts" "$B/builds/candidate/web" "$D/room" >"$D/trace" 2>&1
~~~

After both early payments and completion of the first wallet backup, the harness stops just the gateway listeners and checks the mailbox. With admission paused it replays through the certified boundary and starts the new gateway policy against the existing directory, pins and spool. The validator fixture remains running. No stopped-signer transition is implied. Test-only substitution is confined to construction of the successor admission middleware. The raw transaction path and browser settlement checks remain in use.

In this separate run the original Chromium wallets take the room to 5. A native visitor client uses the replayed replica to build and sign fresh requests. It submits only through the same HTTPS front, turn reservation and mailbox. Three grants and 25 payments of 1 plus fee 9 target height 33. The sixth grant must return HTTP 403 at 26 before the final seven payments. The client deliberately discards the response at 33, looks up its original signed ID in the replayed replica and requires one inclusion. This simulates an application losing the acknowledgement after response headers arrive. It does not cut the network. There is no blind retry.

A new Chromium profile then attempts restoration of the early encrypted wallet, old receipt verification and a payment of 5 plus fee 9 to reach 34. Record the native and browser outcomes separately. A late browser failure must never cause a restart or replacement of the fixture. The lab saves a separate boundary.json before attempting restoration. Use it only with a closed matching 33-block replica. If a later certificate exists, recover forward and retain the latest floor.

Following a clean exit, independently record FIRST and LAST from the certified history. Copy the public proof directory, the closed second database and the external floor to a separate working directory, without access to the primary archive. With Wasmtime 51.0.0 and the repository verification dependencies installed, run

~~~sh
python -B cold.py "$COPY" "$SECOND" "$FLOOR" "$FIRST" "$LAST" > verified.json
~~~

The cold check compares native state, the original root and each indexed transaction's exact seal, checkpoint and receipt CID. It streams one linked chunk at a time to a fresh database, deletes its temporary donor copy and reopens the replacement at the required floor. Any mismatch aborts. Pins in a self-contained laboratory export are evidence of internal consistency only. They cannot authorize a real transition.

The controlled h13 boundary test runs with `python -B test_boundary.py`. It removes a receipt, requires admission to stop until the object is restored, exhausts the grant allowance while admitting a transfer, rejects a stale feed, applies pending backpressure and removes each archive in turn. It checks the surviving historical root and rebuilds each database at the recorded floor before resuming. These checks use recorded proofs and a recording endpoint. They do not count as fresh payments.
