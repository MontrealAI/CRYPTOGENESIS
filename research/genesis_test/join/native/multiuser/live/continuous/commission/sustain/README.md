# Continuing the private TEST chain · Poursuivre la chaîne TEST

[Decisions](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7813018225) · [Installed evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7811995898) · [Staged Pages entry](../entry/) · [NODE route](../route/)

**Private qualification only.** No changes to the Ubuntu guest or its reserved next-day payment. Each experiment used disposable TEST under separate local custody. No public bootstraps, signer migration, release signing, enrollment or protocol changes. Never promote these fixture roots as the installed chain.

**Essais privés uniquement.** La chaîne du fondateur conserve ses reçus, ses journaux et ses soldes. Les résultats ci-dessous proviennent de chaînes d’essai distinctes. Ne jamais répéter l’installation pour changer la limite. Préserver le suivi du lendemain. Les TEST n’ont aucune valeur monétaire.

## Results on December 17

| Experiment | Observed result | Boundary |
| --- | --- | --- |
| [Height 13](evidence/height13.json) | The original policy refused another turn at 12 with HTTP 503. Three matching journals, zero pending. The stopped relay moved from 12 to 32. The earlier receipt verified offline. The same three seats reopened at 12. The restored French wallet spent 5 plus fee 9 from 84 to 70. Final balances 40, 70 and 86. | Same isolated history, two service lifetimes. No guest reboot or settlement at 33. |
| [Wallet](evidence/journey.json) and [repeat](evidence/repeat.txt) | Grant of 100 through A. Stop A. Same receipt and wallet through B. Pay 7 plus 9 through B. Discard the acknowledgement, reload, verify 84 with no duplicate submission. Read mode hides spendable balance. | Two TLS listeners share one machine, authority, quota and admission process. The harness intercepts browser requests, supplies staged HTML and maps test names to loopback with fixed Host and Origin. No public network or Safari claim. |
| [Proof switch](switch.py) | Two offline Helia stores each pinned the first 8 blocks, 33 objects and 5,178,679 bytes. Fresh EN then FR browsers independently verified the same height-4 payment using the same 15 CIDs. A's reader exited before B opened. | One host, intercepted requests, one pre-signed short-lived directory. No external peers, renewal or independent retention claim. |
| [Policy checks](check.py) | Six tests cover stopped transition, failed replacement, wrong boundary, budget, resource refusal and admission without a final-height counter. Six gateway tests and nine original preview tests passed. | 32, 33 and 65 are synthetic framing checks only. The extra rows deliberately repeat a previous payload. Never treat them as signed blocks. |

The two [raw graphs](evidence/) contain disposable public proof bytes only. Native replay from a new checkout after a workspace interruption matched 53 objects (8,031,816 bytes) and 13 objects (2,068,102 bytes). The first run's process log was lost in that interruption. The reconstructed height harness is provided for reproduction. The archived graph establishes the transaction history, not the timing or mechanics of the restart. The browser journey was repeated from the recovered source with the stricter gateway-role binding. Its [second replay report](evidence/repeat.json) has independent transaction IDs. The original 22 gateway, exchange, mirror, replica and local ingress tests passed in the kit environment with Helia and both clients supplied. A preliminary run without the pinned Wasmtime dependency failed, and two TLS cases skipped before both older clients were assembled. TLS rotation used disposable certificates.

## Limits and continuity

The [local policy](../single_host/private_service.py) supports 2 through 32. Height 12 is a relay setting. [extend.py](extend.py) tests a stopped transition within that range. Its default is read-only. The custodian-only apply path saves the old policy, syncs it, checks the boundary again and atomically replaces only the policy. It never creates a signer or re-enrolls a room. This is a private diagnostic bridge. **32 is not a Community end height.**

[ongoing.py](ongoing.py) composes the existing #215 admission checks with a resource guard without a fixed lifetime. For a separate lab only, use its returned middleware in place of the managed height policy at the sole locked admission point. Preserve the rest of the #215 stack including its publisher generation, quorum and lease checks, #205 turn lock and one-item mailbox. The original installed mode remains unchanged. This opt-in has policy tests only. Reconcile with the [parallel continuity work](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7813086491) before any integration. Require actual native settlement past 32 on one exact successor with early receipt, account, nonce and obligation checks.

[Capacity](capacity.py) can deny grants separately from transfers. It counts confirmed grants and returns to the sponsor from an operator-controlled public projection. It starts at 9,799 TEST, charges 114 per grant and never mints. Three grants leave 9,457 or at most 82 more grants absent other constraints. That arithmetic describes the fixture. The one-grant limit in the route test was deliberate. A return must be certified, and fees are never assumed to recirculate. Before public use bind the calculation to authenticated native replay, account for reservations under the sole admission lock and approve the actual lifetime budget, reserve and fairness controls. A new wallet is not proof of a new person.

Local bounds include a 75-second turn, 32 turn operations and 12 submission attempts per 10 seconds, 128,000-byte submission, 16 KiB compact response and 8 MiB header cache per front. See [gateway limits](../route/README.md) for separate durable counters. Low disk and too little space for the next cumulative feed stop admission. Space checks are not disk reservations. The original v1 feed and raw object bounds are 1 MiB each. The 13-block feed was 5,939 bytes. 67 raw objects including renewals were observed against 53 historical objects. Budget signer journals, renewals, temporary storage, indexes and backups separately. Segmented publication and long-running load remain open. Never prune original proof links to force progress.

## Recovery under exclusive custody

1. Leave the installed policy untouched during overnight observation. Record independently the room, confirmed root, height, receipt IDs, trust pin and highest route version. Keep all private records off GitHub.
2. On uncertainty close the participant route and use the [original PAUSE procedure](../single_host/GUEST.md). Reconcile pending requests by original ID. A dropped acknowledgement does not warrant another payment.
3. Stop intake first, drain the only mailbox and use the original orderly control stop. Require both services inactive, three matching current journal boundaries, no outstanding response and exactly the independently verified sealed root. Do not force a shutdown or remove refusal markers.
4. Preserve a coherent encrypted backup under exclusive custody. The stock backup omits the preview directory, route identity and configuration. Protect them at the same boundary. Test proof recovery without a signer. Never start a second signing copy.
5. Only after authorized review and qualification, start the compatible successor against the same state with writes paused. Compare the original prefix, obligations, balances, nonces, old receipt, route floor and current journal boundaries. Require a fresh valid lease before an operator removes their own pause. On failure remain read-only. Roll back compatible binaries only. Never rewind history, a signer journal or a route version to clear an error.
6. A physical host outage still stops finality. Keep independently available proof reads explicitly historical. A mirror cannot restart consensus.

## Reproduce in a fresh, unprivileged Debian lab

Use the [pinned inputs and build](../single_host/README.md) for B. D is fresh mode-0700 scratch outside the checkout. Use the exact [website inputs](../entry/README.md) for PAGES. Run separately from this directory, with no installed system or existing signer data. New signer runs generate different roots.

~~~bash
set -euo pipefail
umask 077
python -I -B replay.py "$B/private" "$D/replay"
cmp evidence/height13.json "$D/replay/height13.json"
cmp evidence/journey.json "$D/replay/journey.json"
python -I -B check.py "$D/replay/height13"
python -I -B ../route/test_gate.py
python -B -m unittest discover -s ../single_host -p test_preview.py
python -I -B ../node_access/build.py "$B/builds/candidate/web" "$D/static"
node ../node_access/test_transport.mjs "$D/static"
python -I -B ../entry/check.py "$PAGES" "$B/private/chromium" "$D/static"
python -I -B -u journey.py --fresh-lab "$B" "$D/journey" "$PAGES" "$D/static"
python -I -B -u rehearse.py --fresh-lab "$B/private" "$B/fronts" "$B/builds/candidate/web" "$D/run"
~~~

The original wallet helper logs a fixed “after 6” message when PAUSE takes effect. Use the sealed replay height, not that legacy label. For the cold switch use Node 24.24.0 and the [u1 dependency ZIP](../continuation/README.md) as U1. Only its dependencies are used.

~~~bash
echo "5aee91e795d719f66178cd9da0c78ea2841b71a1f7dabd8feac0abdb9745c13a  $U1" | sha256sum -c -
unzip -qq "$U1" 'node_modules/*' -d "$D"
cp read.mjs ../../pin_history.mjs "$D/"
python -I -B switch.py "$D/replay/height13" "$PAGES" "$D/static" "$B/private/chromium" "$D"
~~~

## Public handoff remains closed

No existing hostname, route operator or provider-enforced zero-overage reference is confirmed. Preserve Pages and obtain an independently authenticated application bootstrap and an isolated origin under the [current trust decision](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7813359287). Accept only a separately approved NODE participant origin on TCP 443 with renewable TLS, private transport, verified operator limits and emergency shutdown. No external route to signing, admin, IPFS management or validator processes. Browser signaling is disabled in this staging profile. Field checks for direct peers, replacement relay, cellular Safari and independent desktop remain separate. Publish writable participation only following actual installed acceptance.
