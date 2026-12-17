# NODE ∞ · native receipt mirror · 0.2.0~test3

**Unsigned engineering review only.** [English and French first screen](START-HERE-MIRROR.md) · [field acceptance](../FIELD.md) · [package](packaging/README.md) · [inventory trust exercise](trust/README.md)

This is a Linux amd64 candidate for hosted Ubuntu testing. No platform has public approval for this build. The prior standalone reader and the parallel website preservation experiment have different scope. This package has its own application ID, install tree and state. Keep existing NODE, IPFS and wallet installations untouched.

## What is verified

Verify history runs the pinned u1 keyless native reader and Helia Light in a private temporary store. Only the reader and dependencies come from the digest-checked u1 ZIP. The graph comes from the public integrated TEST history in #215. Neither the u1 example, the separate 516-block archive nor the founder guest supplies the receipts. The worker checks independent hashes of the expected pins and target, loads CID-checked public objects, requires native replay and audits the linked chain through block 11. It checks the block 7 payment against its expected reference and receipt and reconstructs the canonical 7,246,153-byte history. The six verified sample transfers can be viewed separately. There is no live head check or general receipt import. Trust in these compiled-in sample pins still depends on authentic software distribution.

The interface runs in the default browser. Its status and receipt display come from the native process. The browser alone does not recompute quorum signatures. Access to the controls requires an ephemeral local capability, correct origin and host. The initial fragment is removed immediately and never written by NODE to disk. Local software that can inspect process arguments or the browser can potentially obtain the launch capability. All components run as the same ordinary OS user. Production isolation and browser-only independent verification remain open.

## What is shared

Saving a copy alone starts no proof listener. A separate checkbox for other programs on this computer and explicit confirmation start a separate IPv4 loopback proof port after successful verification. No external listener, automatic router configuration, IPFS public discovery, login service, validator or wallet. Other local programs can retrieve the public graph through HTTP. This is not remote availability. Every restart requires a fresh native replay and an explicit Resume or new consent. Pause and Stop close the proof endpoint. Stop records off, keeps the local copy and requires new consent. Quit stops NODE. Without a heartbeat, the app exits after two minutes. Closing one tab or refreshing it can require waiting for this timeout.

Helia holds 46 physical objects (7,249,097 payload bytes) plus 10 aliases under a 16 MiB logical proof limit. File sizes include metadata and exclude temporary replay, filesystem allocation and settings. The free space preflight is 128 MiB. Input comes from local files only. The daily 16, 64 or 256 MiB limit counts complete outbound proof payloads reserved before reading, including failed sends, excluding protocol overhead. No inbound network proof downloads. UTC day changes reset the counter. Moving the clock back across a day blocks further sends. Limit changes and restart do not refund use. Once another full proof will not fit, new sends stop. Existing acknowledgements have up to 60 seconds. Choose Stop and opt in again to change the limit.

The test protocol accepts GET /proof/ followed by the exact lowercase block 7 transaction ID. The client returns the lowercase SHA-256 hex digest of the ASCII X-Proof-Challenge concatenated with the body to POST /received. A single matching acknowledgement counts once. It cannot prove identity, independent verification or even honest receipt by a malicious endpoint. No rewards. The receiver test separately requires native verification. Users on the same computer may consume the local allowance.

## Reproduction on isolated build and test hosts

Use the repository workflow node-desktop-test.yml for the two build directories and a disposable install on the same hosted runner. It pins the source commit, u1 byte identity, Python package versions and action revisions. The Debian image is digest-pinned. OS package resolution and upstream wheel bytes still need immutable locks for distribution. No deployment permissions. The two commands below assume the isolated runtime and test inputs described in the workflow. Never use a volunteer profile as a test directory.

```sh
python -I -B trust/test_verify.py -v
python -I -B qualify.py "$DISPOSABLE_PACKAGE_ROOT/opt/sovereign-node-test-mirror/run" "$CHROMIUM"
```

The second command uses the test entry point in a temporary profile. The separate launcher check dispatches the desktop entry through GIO and xdg-open with a temporary browser handler. Chromium is restricted to the app origin by the test harness. Verification starts with Enter. The test checks a second payment, French reflow at 320 CSS pixels, explicit consent, pause, restart, cold replay with zero source reads, refusal of duplicate acknowledgements, the 16 MiB limit, Stop across restart, fresh consent, corruption and Quit. Only software is copied for the source-off sender and receiver. No staging directory is copied. A direct local HTTP request and two successive fixed local HTTP forwarders each carry the proof. Each fresh receiver regenerates the 46 inputs solely from its own response, checks identities, then runs the packaged native verifier. The original installation stays untouched. No manual peer address is entered by a user. The lab itself knows the local port. This is not automatic discovery, libp2p, WebRTC or independent hardware.

The RESULT line includes seconds, absolute proof bytes, cumulative child CPU time and largest child peak RSS across the test, not aggregate RAM. Separate hardware, fresh historical evidence absent from the release, accessible graphical installation, receiver discovery, externally approved outages, authenticated updates, repair and backup flows, package signing, provenance and physical EN/FR trials are outstanding. No inference about public payments or consensus survives from a historical proof. Report failures using version, OS, step and redacted status only. Never include launch URLs, browser data, private paths, keys or configuration.

## Additional checks for test3

The [bilingual page preview](preflight/index.html) has no enabled download or automatic recommendation. All platform choices show the hold. Keep it offline until there is a signed and supported build. The settings database now requires the application marker NSM1. A recognized test2 schema 1 copy advances transactionally to schema 2, clears sharing and keeps proof files, limits, usage, counters and language. Test2 refuses that migrated copy. Back up the original before testing. Quit before any package change. A running test3 controller checks its files and retires if replaced or removed. This safeguard cannot make concurrent package changes atomic or protect an already running older binary. A nonempty unrelated or earlier unmarked directory is refused without migration. No released preview is authorized for in-place conversion. Preserve the original and use a separate profile for evaluation.

Run from this directory with isolated temporary space. The first check needs the packaging Python environment. The others use the same browser environment as qualify.py.

```sh
python -I -B controls.py
python -I -B faults.py "$PWD" "$DISPOSABLE_PACKAGE_ROOT/opt/sovereign-node-test-mirror/run"
python -I -B browser_check.py "$PWD" "$DISPOSABLE_PACKAGE_ROOT/opt/sovereign-node-test-mirror/run" "$CHROMIUM"
```

These additional checks cover stopping during ingest and a response, recovery from interruption and one damaged block on a copy, expiry without an acknowledgement, inconsistent stored height, simulated low disk space, storage errors and refusal to reuse a foreign directory. A separate Chromium run loads the empty #216 reader in offline contexts. A local harness supplies each HTTP result as a file. The page checks the content and payment accounting. It cannot verify native quorum signatures on its own.

## Upgrade and transport checks

The dedicated workflow rebuilds the exact previous package and requires its known SHA-256. It runs the new installer through clean install, purge, previous install, upgrade and purge on the runner. It publishes no kit. The lifecycle probe exercises only generated copies. It requires the original, an unrelated sentinel and all 46 blocks to survive. Test2 must refuse the migrated copies. The package checker exercises temporary trust on the actual inventory as well as independent synthetic cases. No trust root or signature from a test is acceptable for distribution.

For a local byte comparison, packaging/rebuild.py takes the private hosted test2 output directory, the pinned u1 ZIP and a new output directory. It reuses the exact runtime bytes, regenerates the assembly and must agree with a fresh source build before signing. Matching two repacks alone does not establish upstream reproducibility. See [the isolated libp2p exercise](transport/README.md) for discovery and relay coverage.
