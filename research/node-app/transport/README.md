# Source-off rehearsal · TEST only

This engineering test runs on one Linux machine with the Python standard library.
It uses only the [public #215 history](../../genesis_test/join/native/multiuser/live/continuous/commission/integrated/evidence/history.json.xz).
The desktop app does not start this script. No private network, signer, wallet,
system service, peer credential or external listener is involved.

From the repository root, with Python 3.12 and at least 100 MiB of scratch space,
choose a new output directory on a disposable test host.

~~~sh
run=$(mktemp -d)/trial
python3 -I -B research/node-app/transport/source_off.py "$run"
sha256sum "$run"/*/history.json
~~~

## What to inspect

The lab supplies a pinned catalog of 13 chunk hashes and the local route. It
interrupts a publisher download after three chunks, retries at the same cap,
then raises the cap and resumes from the verified prefix. It closes the publisher
listener and removes the publisher's staged archive. The repository fixture remains
intact. A new listener reads the mirror's copy after a pause. Fresh receiver
processes use direct TCP and then two successive forwarding listeners. All
listeners bind only to IPv4 loopback. The mirror stops and refuses to reopen.
The process that gets a connection refusal can then recover the archive from
the first receiver's copy, followed by two new relayed downloads.

Each completed route in `report.json` maps to a directory containing
`history.json.xz`, the decompressed `history.json` and `received.json`. Compare
the receiver's request token, chunk indices and digests with the serving
directory's `sent.json` and, where applicable, `<route>-server/sent.json`.
Only a fully matched route counts as a completed transfer. This measures
transfers, never people helped. These logs are local observations without
independent signatures.

The receiver checks the compressed SHA-256 pin before decompressing. It rebuilds
the initial manifest, all eleven linked chunk CIDs and the block 7 receipt CID,
and compares the historical transaction ID with the pinned reference. The
receiver does **not** execute native consensus or settlement. The original
[native replay](../../genesis_test/join/native/multiuser/live/continuous/commission/integrated/verify_history.py)
is separate. This test proves delivery of exact bytes on one host. No browser
discovery, libp2p, Helia, relay protocol interoperability, real network isolation,
hardware restart, independent operator or new finality is established.

## Bounds and recovery

The exercise charges each expected compressed payload before attempting I/O,
including retries. Each role has one writer per counter. Counters persist across
listener restarts for the entire trial and reset only with a new trial directory.
A relay charges each direction. Framing, transport overhead, metadata, temporary
files and decompressed exports are outside those allowances. The disk check
models a compressed archive budget, not a full filesystem. No provider bill or
production quota is enforced. The lab simulates consent by changing files in its
fresh directory only. It tests reopening with sharing off and paused. In-flight
cancellation, power loss, automatic retention and public advertisement withdrawal
remain untested.

An incomplete file stays in `progress`. On a retry the receiver rechecks chunks
and truncates at the first mismatch. Corrupt chunks and an invalid archive must
not reach a completed receiver file or a serving listener. A failure exits with a
nonzero status. Preserve the run directory for inspection and reproduce in a new
directory. Never point this lab at a running installation or import private data.

## Recorded loopback run

[Observations](observations.json) records one Python 3.12.16 run. Each trace
digest covers the compact JSON array of 13 triples
`[challenge, zero_based_index, chunk_sha256]` in order. Rebuild it using the
recorded challenge and shared ordered chunk list, serialized with no whitespace.
These random correlation values authorize nothing and will differ on each run.
Each receiver timer includes transfer, persistence, decompression and link
verification. It excludes process startup. Overall wall time and combined
user and system CPU include the driver and its children. Peak RSS refers to
the largest process, and apparent bytes include all temporary test outputs.
