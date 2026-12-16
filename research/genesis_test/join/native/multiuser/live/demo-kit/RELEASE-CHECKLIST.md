# Private TEST pre-release checklist

**Downloaded TEST draft 485079602 passed the two-boot trial.** [Receipts, hashes, both boots and separate pending-payment evidence in #188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7777454267). Applies only to Debian 13 amd64 and the five files under manifest SHA-256 `440958b63e6bb876e781b509960879afeda3e4968e8db0579c24b91fdedb292c`. The original Ubuntu result remains a failure. No public service or real SOV.

## Ubuntu guest incident · f7eceb0 · FAIL

The offline Ubuntu guest certified block 1. Join never enabled. During guest shutdown Chromium exited before the signer finished the clean checkpoint. The next boot correctly refused to resume. No participant payment or recovery was established. This is the reported VM result. The signer and system excerpts establish the shutdown error. The missing browser and request traces limit attribution of the Join timeout.

Preserve that disk, history, profiles and active marker offline. Never boot it for qualification, clear its marker, replace keys or restore an older image over it. A fresh qualification is a separate private TEST identity. Keep the original failure in the record even after a pass.

## Evidence for the downloaded package at 6148808

[Installed run](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/49839369348/job/153568489233) · [Join timing experiment](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7776904973)

- Boot `ff063b61-1ec6-4ded-a569-b24a88cfee53` → boot `538defad-6105-4ed0-af9d-813f5a2fba94`. Both used the same disk and room.
- Block 3 · 84 TEST · `cbe43fa5258a321cca449781429be07d056f0a68dd0190ca28474541a180b043` · `bafkreickz3z2veurpzunnjtybn276k354q2ahb6motk7lcgqop4lfvxav4`. Verified on both boots.
- Block 4 · 70 TEST · `a409b895ea78e34147cbda77158f794e73ae5074bbdd1256a31979cc8ac7555d` · `bafkreih3jxpzonmtlo6phtwpokqesd74gteon67exokizm66aumurmw7zq`. A new payment on the verified prefix.

## Acceptance checklist

- [x] Identify the blocked Join check using original telemetry or a reproducible matching failure. Distinguish discovery, pinned session, feed, history, renewal and freshness. Preserve the browser checks.
- [x] Verify checksums of the five assets, exact source, guest OS and installed service settings. The current installer targets Debian 13 amd64. An Ubuntu runner does not certify an Ubuntu guest.
- [x] In a fresh guest with no NIC, prove Join, Get 100 TEST and pay Bob 7 plus 9 in fees. Save the block 3 ID and CID, 84 TEST balance and encrypted backup privately.
- [x] Demonstrate closed intake and resolution of an accepted pending request. [Separate installed pending trial on ca0e902](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/49839263794/job/153568081597) passed. [Installed replay pinned to the published manifest](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/49842930086/job/153581109183) also passed after publication. The pending payment finalized once, the listener closed, and all three journals verified with zero pending. [Separate receipt, boot and browser traces in #188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7777769789). Refuse reboot on a stuck request, active marker, stale journal or checkpoint mismatch.
- [x] Use the packaged control reboot. Capture the three journal boundaries and verified checkpoint at the payment root before the reboot request.
- [x] Show a different kernel boot ID on the same disk, reopened signer journals, identical room, chain, account and receipt prefix. Restore in an empty browser, verify payment one, then finalize 5 plus 9 in fees at block 4. Record the new ID and CID, 70 TEST balance and final stopped checkpoint.
- [x] Record both receipts, ordered boot evidence and asset hashes in #188 before publishing. Do not substitute a process restart, preflight archive or another build. Never post a wallet backup, key, password or VM image.

## Ubuntu report addendum · 16 December 2026 UTC

The signer reported ready at height 1 at 15:19:09 and renewed at 15:19:10. The relay started. The harness waited 1.5 seconds for the Join link before reloading. Around 15:26 it timed out. At 15:26:16 drain failed with TargetClosedError. The next boot had closed=true, online=0, height=1 and refused the unclean checkpoint. The original operator confirmed the disk is powered off, preserved and unmounted. No console trace, HAR or per-request access log exists for this run. Reload interruption is a hypothesis, not a finding about the original guest.

In qualification navigate once, keep the page alive and record JOIN-TRACE before wallet creation on each boot. The trace reports elapsed milliseconds, visible status transitions, verification stage, HTTP outcomes by route class, and sanitized error categories only. Compare with timing_test.py only in a separate loopback experiment. Never use the reload experiment in the guest acceptance path.

**Reproduced in separate local browser contexts on one fresh block 1.** [Timing trace](join-timing.json) for a463ea3, Chromium 158.0.8127.0. Each of five short waits ended while checking history after two proof responses. One uninterrupted navigation progressed through renewal to Connected in 4.761 seconds with six proof responses. All observed HTTP responses were 200. No console errors were captured. Repeated reloads interrupted proof verification in the reproduction. The original Ubuntu logs support this explanation but cannot exclude a second fault. Never enable Join based only on the relay's heartbeat.

A [fresh installed diagnostic guest](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/49839263794/job/153568082563) at ca0e902 reached Connected in 3.152 seconds on first boot and 3.827 seconds after reboot without reloading. Discovery, session, feed and all 6 then 12 proof reads returned HTTP 200 with no captured browser errors. This guest used the OS library variant. Its receipts are separate from the downloaded package.

## Publication and separate slow-start finding

GitHub recorded the two receipts in #188 at 16:11:40 UTC. [TEST pre-release 485079602](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/join1-demo-test-v0.1.0-pre.1) was published at 16:12:22 UTC. All five downloaded files matched the recorded hashes. The service remains private.

In an additional software-emulated Debian guest on a463ea3, setup exhausted its 360 polls before the original signer finished reopening. It tried to derive a room from missing pins and stopped before serving participants. This was separate from the Ubuntu reload loop. The follow-up installer keeps the relay closed until the signer publishes both pins and an open feed. It reports progress and refuses to write an empty room if the signer exits or the digest is invalid. This change is outside the published archives.
