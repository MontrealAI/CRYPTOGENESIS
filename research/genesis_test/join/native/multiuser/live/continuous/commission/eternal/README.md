# Community TEST continuity rehearsal

This code works with valueless, one-transaction-per-block JOIN proofs. Use a disposable fixture only. Never point the browser laboratory at a standing service. Do not enroll, reset or modify the Ubuntu guest.

## Reproduce

Use the full CRYPTOGENESIS checkout at a310eda97186aa35b7d28cef66cc89e95c1817f7 with its Python dependencies, including the native crypto provider, Wasmtime, Playwright and aiohttp. Run the following from this directory after applying the patch. Set EVIDENCE to the absolute path of the unpacked evidence folder.

```sh
python -m unittest -v test_archive
(cd ../single_host && python -m unittest -v test_preview)
python qualify.py "$EVIDENCE/history.json" "$EVIDENCE/browser.log"
```

Compare the checkpoint, state commitment, old payment and legacy root with result.json. Timings and file size may vary. The evidence bundle is a self-contained fixture for the verifier inputs. It supplies its own initial pins and cannot establish any external chain identity. For a fresh run, use the local browser kit built as in the live directory README, set CHROMIUM to the executable and KIT to the absolute kit directory. Keep the lab private.

```sh
umask 077
D=$(mktemp -d)
python extend.py "$KIT" "$D/run" > "$D/browser.log" &&
python qualify.py "$D/run/40.json" "$D/browser.log"
```

New keys produce new roots. This intentionally isolated four-seat fixture is distinct from the three-signer Debian preview. It exercises Compute activation, a Job, a certified seat replacement, Commerce activation, Job settlement, growth and further transfers. No signer state is exported. The qualification checks every browser prefix, rebuilds on a second SQLite database through linked NODE chunks, removes the first database, recovers from the second against a retained floor and compares a historical payment. A deliberately damaged temporary replica must then fail recovery. No physical host was retired.

## Storage and authority

Archive stores a profile and one proof row per block. Native execution verifies the roster in force, checkpoint, seal and settlement at issuance. The transaction and chunk indexes are checked on cold open. The per-row byte bound, SQLite page quota, transient free-space check and page length limit are resource policies. They impose no final block height. An operator must provision space before further writes when full. One local writer owns each database. The caller must protect the independent pins and exact last verified floor outside the archive. A gap between database commit and external floor persistence stops reopening until reconciliation. A certified historical checkpoint grants no live signing or submission authority.

Steady-state replica import needs one linked chunk and three CID objects per step. Bound the transport before allocating bytes. The local proof export and ingestion functions are synchronous. The recovery path still replays from Genesis. Legacy root reconstruction scans the archive and allocates one list of identifiers per part. Checking every prefix during qualification is quadratic. Do not run this audit in the live request handler.

## Admission and operation

The existing installed service continues to enforce its original ceiling. Only the explicitly composed RehearsalBinding uses the new managed capacity policy. It validates the existing room through the original binding and requires two matching, independently replayed local files. In a lab, refresh the gate after each fully replicated block outside the request loop. A different tip blocks new admission. The policy retains pause, pending, publisher, heartbeat and renewal checks. A grant requires 100 TEST plus 14 fee above the chosen reserve and a free native account slot. Other payments retain their own checks. Replenish the sponsor only by ordinary authorized transfers of existing funds. Fees are never assumed reusable. No minting, forced reclamation, automatic fee diversion or guarantee of indefinite grants.

## Before promotion

Preserve the private chain and overnight observation. Follow the operating decision in #184, comment 7813018225. Verify authority, pins, original journals, ownership, pending work and every earlier receipt. Keep signer state exclusive. Rehearse the exact three-signer stack with a continuously refreshed gate, bounded feed and publisher, durable recovery and routine renewals. Exercise disk pressure at the publisher and on both archives. Demonstrate interruption across a real host retirement and continued payment with an independently operated replacement. Verify the original receipt from a second network. Keep public writes closed until the specific route and deployment qualify.

Open engineering includes durable external floor reconciliation, bounded legacy feed replacement, admission across restarts, operational faucet funding, independent archives and separate authorization and proof for future engine, cryptographic, OS and transport changes. The fixture demonstrates native governed changes within its profile only.

## Cross-check with the separate JOIN rehearsal

From the eternal directory run `python replay_join.py /path/to/height13.json.xz` with the [pinned public proof fixture from PR 217](https://github.com/MontrealAI/CRYPTOGENESIS/blob/10f28e3b4a0cbc7355f6d1f114d7ad6a95419518/research/genesis_test/join/native/multiuser/live/continuous/commission/sustain/evidence/height13.json.xz). The script checks the compressed digest and all 53 CIDs before reconstructing the 13 legacy prefixes. It uses a fresh temporary database pair. Block 3 in this fixture is an account grant. Its receipt is distinct from the payment at block 3 of the 40-block exercise.

The managed lab gate records both verified database files at refresh. It checks their identity, size, modification metadata, configured capacity and filesystem free space at admission. Losing a copy invalidates the gate. Restore the original verified prefix, reopen against the independently held floor and refresh before resuming. This local availability check cannot guarantee that both disks remain writable after admission. Transactional SQLite limits still apply. Preserve a separate operational reserve for simultaneous writers sharing a filesystem.
