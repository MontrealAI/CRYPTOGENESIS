# Private TEST pre-release checklist

**HOLD until the exact packaged run and both receipts are recorded in [#188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188).** No public service or real SOV.

## Ubuntu guest incident · f7eceb0 · FAIL

The offline Ubuntu guest certified block 1. Join never enabled. During guest shutdown Chromium exited before the signer finished the clean checkpoint. The next boot correctly refused to resume. No participant payment or recovery was established. This is the reported VM result. The original browser and system logs are needed to attribute the first failure.

Preserve that disk, history, profiles and active marker offline. Never boot it for qualification, clear its marker, replace keys or restore an older image over it. A fresh qualification is a separate private TEST identity. Keep the original failure in the record even after a pass.

## Required evidence

- [x] Identify the blocked Join check using original telemetry or a reproducible matching failure. Distinguish discovery, pinned session, feed, history, renewal and freshness. Preserve the browser checks.
- [ ] Verify checksums of the five assets, exact source, guest OS and installed service settings. The current installer targets Debian 13 amd64. An Ubuntu runner does not certify an Ubuntu guest.
- [ ] In a fresh guest with no NIC, prove Join, Get 100 TEST and pay Bob 7 plus 9 in fees. Save the block 3 ID and CID, 84 TEST balance and encrypted backup privately.
- [ ] Demonstrate closed intake and resolution of an accepted pending request. Refuse reboot on a stuck request, active marker, stale journal or checkpoint mismatch.
- [ ] Use the packaged control reboot. Capture the three journal boundaries and verified checkpoint at the payment root before the reboot request.
- [ ] Show a different kernel boot ID on the same disk, reopened signer journals, identical room, chain, account and receipt prefix. Restore in an empty browser, verify payment one, then finalize 5 plus 9 in fees at block 4. Record the new ID and CID, 70 TEST balance and final stopped checkpoint.
- [ ] Record both receipts, ordered boot evidence and asset hashes in #188 before publishing. Do not substitute a process restart, preflight archive or another build. Never post a wallet backup, key, password or VM image.

## Ubuntu report addendum · 16 December 2026 UTC

The signer reported ready at height 1 at 15:19:09 and renewed at 15:19:10. The relay started. The harness waited 1.5 seconds for the Join link before reloading. Around 15:26 it timed out. At 15:26:16 drain failed with TargetClosedError. The next boot had closed=true, online=0, height=1 and refused the unclean checkpoint. The original operator confirmed the disk is powered off, preserved and unmounted. No console trace, HAR or per-request access log exists for this run. Reload interruption is a hypothesis, not a finding about the original guest.

In qualification navigate once, keep the page alive and record JOIN-TRACE before wallet creation on each boot. The trace reports elapsed milliseconds, visible status transitions, verification stage, HTTP outcomes by route class, and sanitized error categories only. Compare with timing_test.py only in a separate loopback experiment. Never use the reload experiment in the guest acceptance path.

**Reproduced in separate local browser contexts on one fresh block 1.** [Timing trace](join-timing.json) for a463ea3, Chromium 158.0.8127.0. Each of five short waits ended while checking history after two proof responses. One uninterrupted navigation progressed through renewal to Connected in 4.761 seconds with six proof responses. All observed HTTP responses were 200. No console errors were captured. Repeated reloads interrupted proof verification in the reproduction. The original Ubuntu logs support this explanation but cannot exclude a second fault. Never enable Join based only on the relay's heartbeat.
