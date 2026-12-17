# Community Continuity Challenge · Défi de continuité

**One private, closed, valueless TEST history.** This is a reproducible software test. No public link, operator assignment, signing handoff, distribution authority or physical outage. Keep this fixture out of distribution packages. The [archive field trial](../../archive_trial/README.md) concerns a **different** block 2 in the original 516-block archive.

**Essai privé clos, sans valeur monétaire.** Un seul ordinateur a exécuté les rôles. Aucun service public, aucune panne physique, aucune attribution de siège. Le bloc 2 de cette expérience est distinct du reçu initial de l’archive de 516 blocs.

## What ran

[Browser observations](evidence/observations.json) · [Actual run log](evidence/trace.txt) · [Native replay](evidence/ledger.json) · [Public proofs](evidence/history.json.xz) · [Offline mirror](evidence/mirror.jsonl)

The browser used the [candidate Passage inventory](../../../mesh/passage/evidence/candidate.json) unchanged, verified on both fronts. Its SHA-256 is `d9d0d2f97e43f2507b5388eea283be71fb0f62e5af449104a6d5846599687348`. The harness uses the two signed-directory localhost origins, the [linked adapter](../../../mesh/passage/adapter/README.md), the [shared admission gate](../../../overlap/relay.py), and separate browser contexts. Wallets sign inside the browser. The private worker uses the staged TEST profile, four native seats, their distinct local stores and the sustained native round protocol. The previous fixed-trio restart service remains unchanged.

Each missing seat closes its own queue and store **before** the other seats admit the item. The missing proposer produces no proposal or vote. The native peers exchange progress frames, reach the normal timeout, choose the next proposer, and commit. A separate signer-free process runs [forward.py](../forward.py) on the installed mirror2 reader and validates the pre-block authority, native rounds, execution, two-witness checkpoint and settlement before projection. A returning seat opens only its original journal and catches up by checking the missing seal. The test creates no missing-round journal and copies no signer.

| Block | Action | Absent | Certified votes | Result |
| --- | --- | --- | --- | --- |
| 1 | TEST Compute profile | D | ABC | Chain pinned |
| 2–4 | Three browser grants | A, B, C in turn | BCD, ACD, ABD | 100 TEST each |
| 5 | Pay 5 | A | BCD | B proposed in round 1 |
| 6 | Pay 6 | B | ACD | C proposed in round 1 |
| 7 | Pay 7 | C | ABD | D proposed in round 1 |
| 8 | Pay 8 | D | ABC | A proposed in round 1 |
| 9 | Pay 9 | C and D, then D | ABC after C returned | Pending at 8, one settlement |
| 10 | Governed replacement of D with E | D | ABC | Old roster certified the change |
| 11 | Restored wallet paid 11 | A | BCE | New voter E participated |

- Three initial turn requests across both fronts were 27.367 ms apart from first to last. All preceded the first submit. Each of the three grant requests and six signed payments was also repeated once after certification. All nine repeats returned known IDs. The final wallets held 69, 67 and 64 TEST with two debits each. The recipient held 146. Fees were 96. Native replay reconciled 10,000 at every height.
- At height 8 two peers actually prevoted and neither reached a decision. The French UI displayed **En attente** with the payment ID, hid the spendable balance and disabled Pay. New intake returned 503. The test restored a third seat, retained the two active round journals, checked the original ID on chain at 9 and used the same-request lookup when visible. No second signed payment was needed.
- After closing the original browser contexts, the harness stopped the first HTTPS listener and kept it stopped through blocks 10 and 11. On the surviving origin a new French browser context verified the historical block-2 grant in **5.100 s**. In another empty context the third wallet was restored from an encrypted backup. **16.053 s** from viewer navigation to spend-ready at height 10, including automated form interaction, **7.791 s** from import. Its subsequent payment reached block 11. These are separate single measurements. Only the second origin was used after the switch. This does not establish a stable failover URL.
- The installed archive check recovered all 46 objects (7,249,097 bytes), checked the original v1 link on this history, interrupted ingestion, restored a stopped copy without the source, repaired damaged and missing data, checked selected retention and refused excess traffic. Low free space was injected. No provider charge or real disk exhaustion was tested.

**Résultats locaux.** Les trois demandes initiales ont précédé le premier envoi. Chacun des quatre proposeurs a été absent à tour de rôle. Les trois autres ont certifié le paiement après le délai normal. À deux voix, le portefeuille indiquait « En attente » sans débit certifié. Le paiement initial a été réglé une fois au retour de la troisième voix. Après l’arrêt de la première passerelle et le changement de registre, le deuxième accès a permis de vérifier le reçu en 5,100 s, de restaurer le portefeuille et de retrouver un solde utilisable en 16,053 s depuis l’ouverture. Le siège E a participé au bloc 11. Ces durées locales ne prédisent pas celles d’un téléphone sur le réseau cellulaire.

## Replay without signing · Relecture sans signature

Use an independently checked [mirror2 review installation](../../archive_trial/README.md) as APP in the pinned Debian environment. Run from this folder. The proof file contains only the synthetic public profile, chain pins, linked target, seals, checkpoints and settlement proofs. The replay checks the archive digest before bounded decompression. No signing key, recovery data, active routes, wallet or journal is needed.

~~~sh
set -eu
umask 077
python -I -B audit.py "$APP" evidence/history.json.xz \
  --sha256 eb9bb32e84664e6e507a7cfd6fe122433195b16fc2be449e605fea6a7876357a
sh check_mirror.sh "$APP"
~~~

Le vérificateur contrôle les preuves et les soldes historiques sans ouvrir de service. Il ne restaure aucune autorité de signature. Les preuves seules ne démontrent ni les gestes dans le navigateur ni une perte physique.

## Repeat with a new synthetic identity

Use a disposable Debian 13 amd64 environment, the mirror2 prerequisites, Chromium 158.0.8127.0, certutil, cryptography 50.0.0 and the checked [FRONTS build](../../../mesh/fronts/README.md). Use only absolute paths. Set WEB to the web subdirectory of the [candidate build](../../../mesh/passage/README.md). The laboratory binds IPv4 loopback ports 8765, 8871 and 8872 and trusts its temporary localhost certificate in a fresh test home. The installed reader is a separate child process. RUN must be a **new** directory in private scratch. Never use an operational disk, existing wallet or service profile. Keep the entire run directory private.

~~~sh
set -eu
umask 077
RUN="$(mktemp -d)/challenge"
python -I -B -u browser.py "$RUN" "$FRONTS" "$WEB" "$APP" "$CHROMIUM"
python -I -B audit.py "$APP" "$RUN/public-history.json.xz" --from-run "$RUN"
~~~

Each run produces fresh identifiers. The earlier nine-block control passed. A separate eleven-block run reached the correct final balance, then failed an observation check because the harness labelled the restored wallet by the new gateway index. This version tracks the wallet separately and checks its address. The archived evidence comes entirely from the subsequent successful run.

## What the physical trial still needs

| Dependency | This test | Required evidence on the assigned deployment |
| --- | --- | --- |
| Voting and witnesses | Native seats and local synthetic witnesses, one controller | Approved roster, exclusive journal custody, surviving proposers, checkpoint renewal and catch-up under each loss |
| Admission | Two local fronts share one allocator and spool | Consistent fenced admission and retries after loss of the allocator host |
| Proofs | Separate process and Helia on the same machine | Independent full copies, physical shutdown, checked backups, reboot and measured storage and traffic limits |
| Access | Local HTTPS ports, one signed directory authority | Surviving HTTPS address, DNS, TLS renewal, independent bootstraps, direct and relayed proofs, authenticated software and chain pins outside the serving path |
| Infrastructure | One host, power source, network and administrator | Actual loss of each host including B, approved C$0 ceilings and independent incident coverage |
| Participants | Automated Chromium including a phone-sized viewport | Uncoached newcomer, cellular Safari, external desktop and unattended next-day verification |

[Operating decisions](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184) · [Evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188)
