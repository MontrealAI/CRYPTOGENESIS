# Single-host TEST · qualification record

**PASS for a closed four-seat software run. FAIL for the combined published Debian signer trial. No live deployment.** [Build inputs](manifest.json) · [Checksums](SHA256SUMS) · [How to reproduce](START-HERE.md)

**Essai fermé à quatre sièges réussi. Échec de l’essai intégré du signataire Debian publié.** Aucun déploiement sur la machine du Fondateur. Aucune adresse de paiement publique. Les reçus attestent des opérations historiques sans valeur monétaire.

## One history from browser to proof store

The [executable changes](https://github.com/MontrealAI/CRYPTOGENESIS/commit/5f2cd3678ef0b914170a1b6cf9c31eca05deea01) use the [combined inputs](https://github.com/MontrealAI/CRYPTOGENESIS/commit/587178750faa0262f68b921933fbc19ccaa61613). The 43 paths from #206–209 were disjoint on #200. The source tree of the #200 merge matches its input head. These review commits do not change the intended branches or authorize either deployment or a release. Digests of the retained release inputs were checked locally. No fresh operational release download is claimed.

[Browser observations](evidence/observations.json) · [Event trace](evidence/trace.txt) · [Live NODE reads](evidence/network.jsonl) · [Certificate and receipt ledger](evidence/ledger.json) · [Original receipt references](evidence/links.json) · [Public proof graph](evidence/history.json.xz) · [Cold replay](evidence/cold.json)

| Height | Observation in this run | Result |
|---|---|---|
| 1 | New private TEST chain, 3 of 4 votes. One admission queue shared by two HTTPS paths. Alternate site and Helia listener cannot take writes. | PASS |
| 2–4 | Three independent EN/FR Chromium wallets requested turns within 4.514 ms. All three requests preceded the first submission. Each received 100 once. Three identical repeats reconciled via the relay. | PASS |
| 4 | Fourth browser grant refused with 403. No new queue entry or height. The wallet allowed 91 plus 9 from 100 and disabled zero and 92. This tests enforcement, not public exhaustion messaging. | PASS |
| 5–8 | Scheduled proposers A, B, C, D absent one by one. Three remaining votes certified each payment after a round change. Each payment cost 9 in addition to the amount. | PASS |
| 8 → 9 | Only A and B prevoted. The tip did not advance. The French wallet kept the pending ID, hid the balance and disabled pay. The gateway returned 503. A new browser verified the height-2 receipt in 5.853 s before recovery. The same ID settled at 9. | PASS |
| 10 | Closed both browser front applications, reopened the alternate site, relay and proof service with the persisted route identity. Versions observed at start, before close and after reopen were 1, 6 and 7. ABC certified D → E. With all browser write routes down, a fresh French browser verified the height-7 payment from Helia in 9.112 s. | PASS |
| 11 | Restored the third wallet from its encrypted backup on the alternate origin in 20.106 s from navigation. Checked the same account and nonce 1 at height 10. Paid 11 plus 9 through the relay. BCE certified. The original site and direct listener remained down. All nine retries returned their known IDs. | PASS |
| Paused | Intake returned 503 and the refreshed wallet showed no spendable balance. Stopped seats and both intake listeners. Reopened Helia with no source path. Fresh browser sessions verified heights 2, 7 and 11 in 5.088, 7.575 and 9.052 s. | PASS |

Tested Debian 13 amd64, Node 24.24.0, Python 3.12.16, OpenSSL 3.5.10, Chromium 158.0.8127.0. Different viewport sizes and fresh storage contexts on one computer. Browser traffic used loopback HTTPS. Native NODE traffic used libp2p TCP and a replacement Circuit Relay v2. The browser did not run this libp2p test. The lab supplied the alternate entry location and digest and shared one OS account, clock, network and administrator. There is no claim of physical isolation, autonomous Internet discovery, independent witnesses or a public cost cap.

## Independent checks of the closed history

- GossipSub delivered 11 announcements. The follower authenticated and executed each head. Direct reads fetched 18 objects through height 4. After provider and relay replacement, 28 further objects came through the circuit. We observed 12 failed dials and 9 failed reads, 7,249,097 payload bytes and a transport peak of 104,720 KiB. Helia allocated 7,950,336 bytes after shutdown. Payload excludes transport overhead. The separate observer store occupied 7,360,512 bytes. Browser proof reads totaled 307, including fresh sessions and repeat verification.
- Native replay matched all 11 signed transitions, with 69, 67 and 64 TEST in historical participant accounts, nonce 2 each, 146 for Bob and 96 fees. The total remained 10,000. Replay from the compressed public graph matched the original replay byte for byte. The offline checker also regenerated all 11 original manifest CIDs. No current balance follows.
- Cold local proof replay from the stopped Helia copy verified the earlier payment at 7 against the anchor at 11 in 2.927 s. A different transaction, tip and chain were each refused. The original proof verified again. This validates historical safety when the original writer is gone.
- Under these TEST rules any three of A/B/C/D before the change, then any three of A/B/C/E after it, can form quorum. The old set certifies the transition. This is a test roster only. Each voting domain could host at most one of these four votes to tolerate arbitrary loss of one domain. No replacement-host outage was tested. Proof access, admission, clock, witness, power and network survival require separate evidence.

## Failure record and field decision

[Adverse outcomes and last observed roots](evidence/failed.json). One initial import selected the existing exercise module, corrected by using a distinct visitor module. The first four-seat run timed out verifying history at height 8. The worker refused advancement. The successful rerun used a fresh test identity, closed each completed browser earlier and ran the heavy browser workloads separately with a disk-backed temporary directory. No timeout or verification threshold was relaxed.

The separate published Debian three-seat runtime reached observed height 3 before its Chromium execution target crashed. The host-wide OOM kill count moved from 28 to 29 during this interval. The system had about 9.7 GiB of total memory with substantial competing use. That counter does not identify the killed process. The failed run cannot prove shutdown, reboot, overnight service, sufficient capacity or a safe restart. Do not reconstruct it. Qualify on a dedicated guest with signer cgroup telemetry, free memory, encrypted storage and the original exclusive custody controls. Preserve the earlier [separate six-block results](../single_host/RESULTS.md).

The approved private preview can proceed independently of field work. A qualified public route, signed NODE distribution and physical outage evidence remain absent. This run did not modify Pages, the closed [516-block archive](../quorum/challenge/network/archive-receipt.json), mesh1, u1, existing wallets or protected releases.

## Separate regressions

The single-host preview suite passed 9 tests. The admission contract suite refused a second allocator, stale turn, quorum loss and publisher loss. The static browser test passed signature, expiry, CID fallback, turn binding, lost reply, rotation, rollback and conflicting feed checks. Both archive release control scripts passed, including refusal of missing or incorrect authentication. Their synthetic checks grant no release authority.

The synthetic LEGACY audit and four archive tests passed on the original separate fixture with a single claim and 100 → 107 → 93 TEST. Three chartered Jobs tests verified protected obligations, settlement and refund across successive rule changes, including voter turnover. The six native Compute and four Compute v2 tests passed. Two of four certified-time governance tests initially errored because the optional Ethereum worker was missing. All four passed with the exact dependencies in sovereign_compute/prague-requirements.txt. None of these separate histories demonstrates an upgrade with open Jobs on the 11-block browser history.

Reproduce from the repository root with the pinned runtime and optional dependencies installed in a dedicated environment.

~~~bash
python -B -m unittest -v tests.test_chartered_jobs tests.test_native_compute tests.test_compute_v2 tests.test_certified_time_governance
~~~
