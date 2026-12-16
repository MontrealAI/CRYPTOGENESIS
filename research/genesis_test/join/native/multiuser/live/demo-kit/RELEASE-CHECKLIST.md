# Private TEST pre-release checklist

**HOLD until the exact packaged run and both receipts are recorded in [#188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188).** No public service or real SOV.

## Ubuntu guest incident · f7eceb0 · FAIL

The offline Ubuntu guest certified block 1. Join never enabled. During guest shutdown Chromium exited before the signer finished the clean checkpoint. The next boot correctly refused to resume. No participant payment or recovery was established. This is the reported VM result. The original browser and system logs are needed to attribute the first failure.

Preserve that disk, history, profiles and active marker offline. Never boot it for qualification, clear its marker, replace keys or restore an older image over it. A fresh qualification is a separate private TEST identity. Keep the original failure in the record even after a pass.

## Required evidence

- [ ] Identify the blocked Join check using original telemetry or a reproducible matching failure. Distinguish discovery, pinned session, feed, history, renewal and freshness. Preserve the browser checks.
- [ ] Verify checksums of the five assets, exact source, guest OS and installed service settings. The current installer targets Debian 13 amd64. An Ubuntu runner does not certify an Ubuntu guest.
- [ ] In a fresh guest with no NIC, prove Join, Get 100 TEST and pay Bob 7 plus 9 in fees. Save the block 3 ID and CID, 84 TEST balance and encrypted backup privately.
- [ ] Demonstrate closed intake and resolution of an accepted pending request. Refuse reboot on a stuck request, active marker, stale journal or checkpoint mismatch.
- [ ] Use the packaged control reboot. Capture the three journal boundaries and verified checkpoint at the payment root before the reboot request.
- [ ] Show a different kernel boot ID on the same disk, reopened signer journals, identical room, chain, account and receipt prefix. Restore in an empty browser, verify payment one, then finalize 5 plus 9 in fees at block 4. Record the new ID and CID, 70 TEST balance and final stopped checkpoint.
- [ ] Record both receipts, ordered boot evidence and asset hashes in #188 before publishing. Do not substitute a process restart, preflight archive or another build. Never post a wallet backup, key, password or VM image.
