# Community TEST 00001 — independent reproduction runbook

> **Current field handoff (23 December 2026, Montréal):** Block 5 is the latest reported certified original-chain floor; public opening remains pending. The Block 3 status and pinned reproduction steps below are historical evidence, not current activation instructions. See the [bilingual portable launch handoff](COMMUNITY-TEST-00001-PORTABLE-HANDOFF.md) for the current evidence and release acceptance checklist.
>
> **FR — Point sur le terrain :** le bloc 5 est le dernier bloc certifié rapporté de la chaîne d'origine; l'ouverture publique reste en attente. Les procédures historiques ci-dessous ne sont pas des instructions d'activation actuelles. Consulter le [dossier bilingue de déploiement portable](COMMUNITY-TEST-00001-PORTABLE-HANDOFF.md).

**Status:** valueless TEST only. This runbook is not authorization to launch infrastructure, access the Founder’s nodes, initialize Genesis, sign a payment, or open the network publicly.

Start with [the clean-checkout command](#reproduce-from-an-empty-machine) on disposable Ubuntu 24.04 x86-64. Sections 1 and 2 explain publisher verification and a separate source rebuild. A team with no access to the Founder’s machines can reproduce the published build and its inactive installation. Repeating the private field commissioning additionally requires a custodian-authenticated handoff; reproducing it does not mean generating a replacement Genesis or copying an operating signer.


## Start here · Community TEST 00001 launch readiness

**Historical qualification snapshot dated 22 December 2026, preserved for reproducibility.** For the current certified floor (Block 5) and visitor/operator navigation, use the [Community TEST start page](COMMUNITY-TEST-00001-PORTABLE-HANDOFF.md#english).

**Engineering PASS / public service HOLD (22 December 2026).** The software has been integrated and qualified; no public payment URL is yet certified. This status page distinguishes an inactive rehearsal from the original live chain and an actual public opening. Before any operational decision, consult the latest authenticated [operator decision in #184](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184) and [evidence register in #188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188). Historical sections below are not current launch instructions.

**FR — Qualification logicielle réussie / ouverture publique en attente (22 décembre 2026).** Aucun lien public de paiement n'est encore certifié. Consulter les décisions et les preuves les plus récentes dans les registres ci-dessus avant toute opération. Les procédures historiques ci-dessous ne sont pas des instructions de lancement en vigueur.

### 1. Know exactly what is qualified / Identifier la version qualifiée

| Evidence / Preuve | Status / État |
| --- | --- |
| Integrated signed engineering revision / Révision intégrée signée | [`3b77de52ea318ecf67a57d809a865accff10303c`](https://github.com/MontrealAI/CRYPTOGENESIS/commit/3b77de52ea318ecf67a57d809a865accff10303c) |
| Canonical hosted workflows / Vérifications hébergées | [27/27 PASS](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7967663791) |
| Published TEST inputs / Entrées TEST publiées | [Authenticated prerelease](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/community-00001-test-b1fe8530f7ee) |
| Reproduced inactive continuity package / Paquet inactif reproduit | 52,592,640 bytes; 277/277 entries verified / entrées vérifiées |
| Certified original-chain block at this historical checkpoint / Bloc certifié de la chaîne originale à ce point historique | 3; original 100 TEST grant finalized once / versement de 100 TEST déjà finalisé |
| Live public opening / Ouverture publique | Pending field acceptance / En attente de validation sur le terrain |

Inactive package SHA-256: `0e4bba5d7b7de83ea63f510c385b4410a08b398c80abeb190db18aa58df669c4`. This digest identifies the package reproduced at the pinned engineering revision, not a package of any future documentation commit. Both published input attestations were verified; the derived continuity archive has **no separate publisher attestation or tagged release**. See [exact qualification evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7967663791).

### 2. Independent reproduction (inactive only) / Reproduction indépendante (inactive uniquement)

An engineer without access to the original chain can use the [pinned reproduction runbook](https://github.com/MontrealAI/CRYPTOGENESIS/blob/3b77de52ea318ecf67a57d809a865accff10303c/docs/COMMUNITY-TEST-00001-REPRODUCTION.md#reproduce-from-an-empty-machine) and the qualified [package builder](https://github.com/MontrealAI/CRYPTOGENESIS/blob/3b77de52ea318ecf67a57d809a865accff10303c/research/genesis_test/community_reproduction/package.sh) on a disposable unprivileged environment. The [canonical reproduction job](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/51160106391/job/158002842633) records successful verification of the stock inputs. Use the exact selected source revision and fresh output directory; independently verify the resulting package before using it. These existing scripts qualify only disposable histories and loopback browsers. They do not activate the original validators, authorize cloud access, or create a public service. Never substitute a disposable-chain receipt for a live-chain receipt.

#### Existing script entry points / Points d'entrée des scripts existants

These links refer to the exact engineering revision, not the changing documentation branch.

| Script | Intended purpose / Utilisation prévue | Successful result / Résultat attendu |
| --- | --- | --- |
| [`reproduce.sh`](https://github.com/MontrealAI/CRYPTOGENESIS/blob/3b77de52ea318ecf67a57d809a865accff10303c/research/genesis_test/community_reproduction/reproduce.sh) | Independent disposable qualification; clean checkout and Linux x86-64 prerequisites. / Qualification indépendante jetable. | Verified published inputs; disposable tests and stage report. / Entrées publiées vérifiées et résultats des essais. |
| [`package.sh`](https://github.com/MontrealAI/CRYPTOGENESIS/blob/3b77de52ea318ecf67a57d809a865accff10303c/research/genesis_test/community_reproduction/package.sh) | Assemble the deterministic inactive package from the authenticated stock tar and exact clean, pinned Git tree, with a new output path. / Assemblage déterministe du paquet inactif. | Compare its archive hash with the recorded digest. / Comparer l'empreinte obtenue à celle consignée. |
| [`run-package.sh` (packaged as RUN.sh)](https://github.com/MontrealAI/CRYPTOGENESIS/blob/3b77de52ea318ecf67a57d809a865accff10303c/research/genesis_test/community_reproduction/run-package.sh) | Verify and exercise an unpacked inactive distribution on disposable, unprivileged Linux x86-64; no operator arguments. / Vérification et essais de la distribution inactive sans privilèges. | Local continuity rehearsal, not live admission or payment. / Répétition locale de continuité, ni admission ni paiement réel. |

The builder includes this runbook and the source-tree identity in the archive; rebuilding from a different revision (even a documentation-only change) yields a different package. Keep this exact qualified archive separately identifiable. For a missing prerequisite, wrong revision, unexpected hash, or failed check, stop and consult the relevant failure record rather than adjusting pins, reusing an output or treating a rehearsal as a live launch.

**FR** — Reproduire uniquement dans un environnement jetable et sans privilèges. Utiliser la révision exacte et vérifier les entrées authentifiées ainsi que l'empreinte du paquet. Une réussite locale ne valide ni le réseau réel ni l'ouverture publique.

### 3. Operator acceptance checklist / Liste de validation de l'exploitant

The [current handoff](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7966299462) and [field acceptance record](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7967663791) control verification. Consult any later authoritative decision before relying on these records. Do not infer operational authority from a documentation update, artifact download, old schedule, or offline test.

| Phase / Étape | Acceptance criteria / Critères |
| --- | --- |
| Original chain / Chaîne originale | Certified Block 3, original grant once, four original persistent stores, 10,000 valueless TEST, SOV inactive; no replacement Genesis. / Bloc 3 certifié, versement initial unique, quatre états persistants d'origine, 10 000 TEST sans valeur, SOV inactif. |
| Operational readiness / Préparation opérationnelle | One authenticated, authorized controller; independently verified recovery, cost coverage, shutdown and cleanup protection. / Un seul exploitant autorisé, récupération, couverture des coûts, arrêt et nettoyage vérifiés. |
| Live settlement / Règlement réel | Fresh independently verified payment on the original chain; durable native receipt and consistent readbacks. / Paiement vérifié sur la chaîne originale et preuve native durable. |
| Public entrance / Accès public | Stable authenticated HTTPS origin, functioning live observer and visitor funding, independent real-browser acceptance and return/recovery. / Origine HTTPS stable et authentifiée, consultation et financement fonctionnels, validation sur navigateurs indépendants et récupération. |
| Opening / Ouverture | Founder-approved public opening; TEST-only label, truthful custody disclosure and verified service availability. / Ouverture approuvée par le fondateur, affichage TEST, garde annoncée avec exactitude et disponibilité vérifiée. |

The current status remains HOLD: no new live field result is recorded by the qualification run. The Founder retains custody and STOP authority. Never re-use the expired H2/H3 windows or submit an already-finalized grant. Keep private keys, recovery material, operator credentials and private addresses out of public documentation.

### 4. Visitor experience — acceptance guide, not a live link / Expérience visiteur — guide de validation, pas un lien actif

When the public entrance is qualified, a first-time visitor should be able to follow this sequence from one official link, on a supported phone or desktop:

1. **Open / Ouvrir** — Select English or French. Identify the Founder-operated valueless TEST network and its actual availability.
2. **Discover / Découvrir** — Confirm the same Community TEST 00001 history and see current certified blocks.
3. **Get TEST / Obtenir des TEST** — Create or recover a browser wallet and request eligible test funding once. Clearly show pending, finalized or unavailable status.
4. **Send / Envoyer** — Choose a recipient and amount; review the transfer and displayed fee; approve once in the wallet.
5. **Verify / Vérifier** — Show native finality and a durable independently verifiable receipt, not merely gateway success.
6. **Return / Revenir** — Reopen or recover the same wallet, reconcile an interrupted request without duplicating it, and retrieve the original receipt.

No account, installation or invitation should be required for the ordinary visitor. The network supplies the live backend; an interface host must not claim that a static preview is live. If any service or proof is unavailable, clearly show the unavailable or pending state instead of displaying fabricated success. Recovery information remains private to the visitor.

**FR** — Une fois l'ouverture validée, le visiteur choisit sa langue, consulte les vraies preuves de blocs, crée ou récupère son portefeuille, demande des TEST admissibles une seule fois, effectue un paiement et vérifie sa finalité native. Il retrouve le même portefeuille et la même preuve lors de son retour. Aucun compte, installation ou invitation pour le parcours ordinaire. Une panne doit être signalée clairement, sans simuler un succès.

## Historical evidence and prior rehearsals

The dated sections below preserve historical reproduction and recovery evidence. Their block heights, operator names, addresses, windows and permissions do not establish current authority or readiness. Use the current checklist above for launch decisions.

## Historical · Consolidated same-chain recovery candidate · 21 December 2026

**Last verified live state remains H2.** [Journal evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7926773209) supersedes the 20:44 uncertainty below. The four original queues held the same 100 TEST grant, and all four journals passed read-only inspection. [One private recovery](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7927839166) is scoped to Dotty on Mac Studio. No gateway, new admission, payment, new Genesis or opening. The four validators share Founder administration. TEST has no monetary value.

**FR** — Reprendre la chaîne au dernier bloc certifié vérifié, le bloc 2. Préserver la demande de 100 TEST déjà en file. Seule Dotty exploite AWS depuis le Mac Studio. Ne rien renvoyer. Les quatre validateurs relèvent du fondateur. Les TEST n’ont aucune valeur monétaire. L’ouverture publique exige une décision distincte.

**Resume from STOP.** [23:33 field closeout](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7930467066) supersedes previous activation instructions. Four guest read-only checks and owner H2 passed before a native hold. All five hosts were reported stopped. No H3 was established. The old start is consumed. Reconcile current original journals and retained decisions by exact ID under fresh authority before any write. A missing attach claim by itself does not establish pending status. Never reuse a consumed start or rebuild the chain.

**FR** — Les cinq machines ont été signalées à l’arrêt. La tentative est close. Avant toute écriture, vérifier en lecture seule les quatre journaux et toute décision conservée pour l’identifiant d’origine. Ne jamais relancer une autorisation consommée.

### One checkout for the disposable tests

The [pinned source](https://github.com/MontrealAI/CRYPTOGENESIS/tree/ce4f9005527c887b54c097b1fb2a07729a31d23c) consolidates #303 and #308 through the #326 stack on the #305 merge, with operator changes from ed264968eba1f81ba10208ff2b26759d4986e690 and the #328 regression from f5d8b7776ef350fb9efd273a010a726ff69b0482. Its field directory Git tree is `c1633ad775735d084ab3984a6d554c1d3fcca05f`. Run as an unprivileged user with OpenSSH client, ssh-keygen and /usr/sbin/sshd already installed, plus the dependencies below. The SSH fixture uses only loopback. No sudo, original data or field controller belongs in the disposable run.

```bash
set -euo pipefail
revision=ce4f9005527c887b54c097b1fb2a07729a31d23c
git clone --no-checkout https://github.com/MontrealAI/CRYPTOGENESIS.git resume-00001
cd resume-00001
git checkout --detach "$revision"
field=research/genesis_test/browser_visitor_field
test "$(git rev-parse "HEAD:$field")" = c1633ad775735d084ab3984a6d554c1d3fcca05f
echo "76477c97a286a0b896afbe17a2faddbd224e3b8e8f0e2ef43b62162ecff71fac  $field/qualify_pending.sh" | sha256sum -c -
bash research/genesis_test/community_reproduction/reproduce.sh
```

For a focused rerun with the already authenticated, extracted stock kit from §1, use `env -i PATH="$PATH" bash "$field/qualify_pending.sh" "$KIT"`. The runner verifies isolated imports, tests controller and broker command compatibility, boot staging, native composite H2 and the four-seat crash/restart over pinned local SSH. The #304 decoder is included verbatim as `disposable_poll_304.py` (SHA-256 `6372855b982b077719166638d775d659ba49c78c96267298c6fa43c773d83a05`). The disposable reader copies DB and WAL into scratch for the generated seats. It cannot replace the separately pinned field WAL dependency. Older companion instructions using four fixture arguments refer to their respective private test environments.

The [field diagnosis](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7930622400) showed a 120-second split. Require all four assembled case.stop values to equal the approved expiry, broker stop and plan.latest_stop. Reject an earlier or later archive. Preserve the separate native.guest_stop at or before the scheduled STOP. The schedule must allow its full 59-second margin, and the witness validity can shorten native work further. Never edit a sealed packet in place. Verify the entire measured inventory and reseal for the new run. Preserve original stores and previous claims. Private native-context, scope, barrier and witness markers localize failures. They do not prove finality.

This revision passed five isolated imports, 97 unit checks and both stock disposable recovery paths locally. The signed H2 test exercises all four scope readers, the independent journal barrier and native H3 request. Both Linux AF_UNIX SOCK_SEQPACKET bind scenarios failed at socket creation with EPERM in the local sandbox. Keep both mandatory in the full 99-test suite. Require the [reproduction workflow](https://github.com/MontrealAI/CRYPTOGENESIS/actions/workflows/community-00001-reproduction.yml) and all normal checks on the proposed head. The kernel mount boundary is simulated in the disposable recovery. No provider or physical phone receipt is implied.

[Earlier local acceptance receipt](COMMUNITY-00001-RECOVERY-RECEIPT.json) covers component runs at ccf2ad246d095293d31abae248600b203208e6ea only. [Earlier protected checks](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/50896169798) covered #305 only. Record the exact PR head, CI run URLs, conclusions and any later field delta in [#188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188). Pending CI carries no PASS.

### Operational handoff and interrupted recovery

1. Dotty checks [#184](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184) and the current private claims before any action. Match the exact ID, original chain, 96-hex:96-hex parent, review, H1/H2 seals, retained witness, seat bindings and private source inventory. A SHA-256 artifact pin cannot replace the native tip. Preserve all previous claim files. Stop on disagreement.
2. [Ubuntu replay evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7928103767) applies to #323. Repeat for this package. Keep the native process in the [pinned Ubuntu amd64 image](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7927990592) `sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09`. CloudShell host libcrypto lacks the required GLIBC_2.38. Follow the [host bridge](../research/genesis_test/browser_visitor_field/CLOUDSHELL-HOST-BOUNDARY.md) with the checked-in filename `cloudshell_host_bridge.py`. Keep credentials and SSH identity on the host. Verify UID, fixed clients, socket, pinned host keys, existing ephemeral EIC route, exact current free-plan envelope, automatic STOP and cleanup of all temporary access before starting. For a [verified retained route](../research/genesis_test/browser_visitor_field/PENDING-RETAINED-EICE.md), independently prove both pre-existing rules and complete baseline lists unchanged. Never revoke a retained rule or invent a cleanup schedule for it. Preview reads provider data only. A local argv check cannot authenticate a remote guest.
3. Follow the [measured operator](../research/genesis_test/browser_visitor_field/TRUSTED-SOLE-OPERATOR.md) with the [boot installer](../research/genesis_test/browser_visitor_field/PENDING-BOOT-INSTALLER.md). The existing privileged boot delivery must be confirmed separately. Follow the [one-start broker protocol](../research/genesis_test/browser_visitor_field/PENDING-ONE-START-BOOT.md) with four authenticated host-only boot archives. Preview must omit all active flags and boot delivery. Check the four original root/data pairs, leases, no other writer, exact guest launchers and fresh read-only reports. Never substitute a credential-bearing container, unverified source, alternate root or grant. Only Dotty may select explicit active mode under a fresh, unconsumed and exactly scoped approval. Require fresh Ubuntu witness proofs and the immediate same-device recheck before writing.
4. On any interruption, freeze further actions and reconcile the exact ID against all original histories, journals and queues. Preserve all proof files privately. Missing files alone prove nothing.

| Verified evidence | Safe interpretation |
|---|---|
| Four fresh H2 predecision journals and four exact queues, no native decision or later evidence | Still pending. No resend or reuse of an activation claim. |
| Replayable `native-h3-retained.json` with exact parent, ID and 3 votes, missing witnesses or any store readback | Native H3 retained. Preserve it and any `verified-witnessed-candidate.json`. Reconcile missing evidence only. Never rerun consensus to replace a decision. |
| Same H3 independently replayed, 3/4 votes, 2/3 witnesses, matching receipts and state on all four original stores, empty queues and 10,000 TEST | Chain verified. Compare the four seat records to `h3-four-receipt-manifest.json`. Require separate operational closeout. |
| Mixed, stale, incomplete or contradictory evidence | Unknown. Preserve state, keep STOP armed and hold. |

5. Confirm all five hosts stopped including the untouched gateway. Compare the original network baseline and verify temporary access and schedules removed independently. A controller result alone cannot prove schedule removal. Publish only sanitized outcomes. After verified H3 and closeout, seek separate payment authority. Reopen the same wallet in physical Safari over cellular, check the existing grant, sign once locally and recover the same receipt after response loss and reopening. The guided H3/H4 trial is height-specific. Do not use it as a general visitor service. Pages serves the bilingual interface only. Public opening remains closed.

## Earlier checkpoint (2026-12-21 UTC)

**Block 2 remains the certified handoff. The public TESTnet is closed.** Start here for any subsequent authorized operational resume. The height-one instructions in §§4 and 6 describe the historical run, not today's chain tip or unspent authority.

The [later private visitor attempt](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7924037165) restored all four original stores to Block 2 and reached the authenticated page on physical iPhone Safari over cellular. The renewed 900-second witness expired before funding. No grant, payment or higher block was observed. The [closeout](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7924054156) records all five stopped, original access rules, zero temporary schedules and expiring access material cleared. Do not reuse the link or trial authority. Read the [field corrections](../research/genesis_test/browser_visitor_field/PHYSICAL-SAFARI-FIELD.md) before any new decision. Stage non-signing work before witness issuance. Never extend native validity to cover setup. The guided attempt below supersedes this first observation.

### Pending grant at Block 2

21 December 2026, 20:44 UTC

**Keep the original 100 TEST grant pending.** The [authorized read-only check](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7925946838) resolved the earlier uncertainty about admission. [Four original volume readbacks](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7925998545) matched the exact private ID in **4/4 pending queues and 0/4 certified histories** (`PendingOrPartial`). All agreed through certified Block 2 and on the witness floor. Whether any round state is still active remains unverified. Neither funding finality nor a visitor payment has been demonstrated. [Closeout and owner decision](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7925998858) confirm 5/5 stopped, gateway never started for this check, access baseline restored and both temporary schedules removed. The single read-only window is closed.

1. Keep the original grant, wallet, reservation, journals, pending queues, write-ahead logs and round state intact. Retain the four authenticated readbacks and digest manifest through the private inventory below. The [#303 observer and fixture instructions](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e7757d28a419f36d07bf7b72681743fb42d0cc7d/research/genesis_test/browser_visitor_field/EXACT-ID-READBACK.md) document a separate diagnostic. The public checkout cannot independently authenticate private volumes.
2. **Disposable restart observed at 20:46 UTC.** In the [separate four-process experiment](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7926046530), one grant was admitted before an interruption. With a renewed same-floor witness proof, the same four fixture stores resumed with zero new admissions. One native 3-of-4 Block 3 and two history witnesses agreed across all four durable stores, queues emptied and 10,000 TEST were conserved. This was outside the clean browser workflow. It does not establish a live Block 3 or a live payment.
3. **First unverified condition.** Before any operational continuation, require authenticated read-only evidence of the original active marker, existing round schema and anchor, durable validator bindings and the one exact pending ID on each store. Preserve votes, outboxes and existing databases. Never initialize or repair a missing or incompatible journal. The empty-queue wrapper cannot resume this state. Any qualified continuation must use the original transaction without another grant signature, submission or admission.
4. Dotty alone coordinates AWS under a separate #184 decision. No new request, replacement wallet, queue clearing, resend, payment or repeat diagnostic. Stage non-signing setup before starting the witness clock. Preserve any authenticated successor to Block 2.

**FR** — Les quatre files contiennent la même attribution de 100 TEST. Aucun historique certifié ne la contient. Le bloc 2 reste le dernier bloc certifié vérifié. Conserver les données du tour en cours. La reprise a réussi sur quatre validateurs jetables. La compatibilité des journaux d’origine reste à vérifier en lecture seule. Ne pas signer à nouveau, renvoyer ni réadmettre la demande. Les cinq instances sont arrêtées. Seule Dotty coordonne une éventuelle reprise autorisée.

### Earlier reconciliation hold · 21 December 2026, 20:07 UTC

The following journal assessment and planned readback are historical. The 20:44 result above supersedes the unknown queue status. Do not repeat the check.

**Do not repeat the retry, request another grant or send a payment.** The [subsequent guided field attempt](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7925008841) used [4e8f4cc](https://github.com/MontrealAI/CRYPTOGENESIS/commit/4e8f4cceb4c074919ca1c22aad88f558d3a78e1d). Four original stores restored H2. Physical Safari over LTE displayed verification through H2 and submitted a signed registration. The coordinator received a single sponsor response and preserved an admission claim. No H3 seal or grant receipt was reported. Admission is **unknown**. No payment was submitted. The operator reported five hosts stopped. Verify access and schedule cleanup separately against the latest #184 and #188 records.

1. Dotty alone coordinates any authorized field access. Keep admission closed. Retrieve the retained registration, grant ID and exact signed grant, sponsor reservation, coordinator claim and journal from the existing private custody case below. Check their bindings and original commitments privately. Never reconstruct a missing ID by signing again.
2. Compare that exact ID against all four original committed histories, pending queues and WALs under the recovery procedure below. Check for later certified history before treating H2 as current. Independently replay any successor and verify its native certificate, witness continuity, receipt and four-store persistence. Preserve differences and pending evidence. Silence, timeout or a missing receipt cannot release the hold.
3. Append the reconciliation outcome in #188 and refer any new operational decision to #184. Keep the ID private under the field report. An unresolved result leaves all sends frozen. CI uses separate disposable histories and cannot resolve this claim.

**FR** — La reprise guidée a eu lieu. Safari a transmis la demande et le parrain a signé une fois. Le bloc 2 reste le dernier bloc certifié vérifié. L’admission demeure inconnue. Dotty doit rapprocher l’identifiant conservé des quatre historiques en lecture seule. Ne rien renvoyer, ne rien signer de nouveau.

**Earlier pre-signed Block 2 settlement**

| Item | Verified outcome |
|---|---|
| Original Community TEST 00001 Genesis SHA-256 | `91a46050af0da613c3f6f7e885c7f58dcec8f7ee0c9f3992f70704af4b724a70` |
| Physical iPhone Safari over cellular | Submitted the exact **pre-signed** TEST transfer once. This did not exercise browser-local signing or phone-side verification of the resulting Block 2. |
| Native settlement | 3-of-4 finality; 5 TEST transferred; 9 TEST fee; Alice 89, Bob 93, fee collector 18; total supply 10,000 valueless TEST. |
| Witnesses and persistence | Two Ubuntu history witnesses verified the native result and signed the checkpoint. All four original validator seats persisted height 2 under one Founder administrative domain. |
| Closeout | All five existing AWS instances stopped; baseline access restored; nine temporary native-run schedules retired. Final billing was not independently audited. |

[Exact transaction ID, seal and proof digests](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7921749405) · [AWS closeout](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7921764700) · [Operational handoff](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7921842608)

For a clean-room reproduction, use §§1–3 on a disposable TEST chain; no Founder credentials or existing live volumes are required. For a separately authorized operational resume, obtain the retained Block 2 seal and witness checkpoint through the approved private custody handoff. Verify exact digests, Genesis, the native certificate and the witnessed floor; reconcile all original validator stores before allowing any fresh send. Do not reinitialize Genesis, roll back to height 1 or resubmit the settled transaction. If a future submission is ambiguous, reconcile its exact transaction ID, rather than issuing another payment.

The [#297 two-wallet regression](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7923720600) and [#299 visitor proof](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7924295769) used disposable histories. Preserve the pending grant and qualify continuation first. Browser payment signing, native payment finality, on-device receipt and recovery remain unproven on this visitor path. Follow [#184](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7925998858) and any later decision. Never start a second trial because a receipt is missing.

**FR** — Le premier paiement transmis par iPhone était présigné. Lors de l’essai suivant, les quatre validateurs ont repris le bloc 2 certifié et Safari a ouvert le portefeuille. Le témoin a expiré avant l’attribution des TEST. Aucun nouveau paiement observé. Les cinq instances ont été arrêtées. Seule Dotty pilote la reprise autorisée. En cas de doute, rechercher l’identifiant dans l’historique certifié sans renvoyer la transaction.

### Reproduce from an empty machine

The [#299 merge](https://github.com/MontrealAI/CRYPTOGENESIS/commit/7d6fdc40b2eaa78fe22fe4dca48fac4c2bb93b98) and its [clean hosted run](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/50891945950/attempts/1) passed in 296 seconds. See [stage timings and rendered manifests](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7926151672). Compare the [reviewed checkout and independent automated run](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7925233911). Both language directions use disposable grants. This test never resumes a private queue.

Use an unprivileged account on disposable Ubuntu 24.04 x86-64 with Bash, Git, GNU tar/coreutils, CPython **3.12.16** (with venv and pip), Node **24.24.0**, and GitHub CLI 2.106.0 or compatible with the §1 attestation flags. Use the matching venv package for your Python installation. Install OpenSSL, libnss3-tools and Chromium system libraries. Ensure python3, python3.12, node, npm, gh, certutil and openssl are on PATH. Use a writable Linux temporary directory that permits execution. Allow GitHub release, Git, attestation, npm and PyPI access. Authenticate the CLI locally with read access. Never put credentials in a command or report. Use the full reviewed commit from the #188 result being reproduced. In a PR use its head SHA, after merge use the recorded main SHA.

On Ubuntu 24.04 the browser libraries include `libnss3 libnspr4 libatk1.0-0t64 libatk-bridge2.0-0t64 libcups2t64 libdrm2 libxkbcommon0 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libgbm1 libasound2t64 libpango-1.0-0 libcairo2 libx11-6 libxcb1 libxext6 libdbus-1-3`. Check `gh attestation verify --help` first. A TLS trust error during Git fetch means checkout failed. Use a trusted worker with GitHub access and leave certificate verification enabled.

From an already clean checkout of the reviewed SHA run **`bash research/genesis_test/community_reproduction/reproduce.sh`**. To start in an empty directory instead, first set `revision` to the full reviewed SHA from #188 in your shell. Then paste the block as a unit.

```bash
(
set -euo pipefail
umask 077
: "${revision:?Set revision to the full reviewed commit from #188 first}"
[[ $revision =~ ^[0-9a-f]{40}$ ]]
git init -q community-replay
cd community-replay
git remote add origin https://github.com/MontrealAI/CRYPTOGENESIS.git
git sparse-checkout init --no-cone
git sparse-checkout set '/docs/COMMUNITY-TEST-00001-REPRODUCTION.md' '/research/genesis_test/community_reproduction/' '/research/genesis_test/browser_return/' '/research/genesis_test/browser_visitor_*/'
git fetch --filter=blob:none --depth=1 --no-tags origin "$revision"
git checkout --detach FETCH_HEAD
test "$(git rev-parse HEAD)" = "$revision"
bash research/genesis_test/community_reproduction/reproduce.sh
)
```

For the [#297 HTTPS regression](../research/genesis_test/browser_return/README.md), install OpenSSL, NSS certutil (Ubuntu libnss3-tools) and Chromium system libraries on the disposable host. Allow npm access. The same command now also runs the checked-out EN/FR candidate on a **separate** disposable native history. Expect Chromium 158.0.8127.0, Playwright 1.66.1, two one-use grants, EN and FR signatures, a truncated response per payment, damaged history refused, and both receipts verified twice after reopening. Require exactly two payment POSTs total, height 5, 89 and 93 in the new wallets, supply 10,000. See the linked test for the earlier duplicate transport failure and its scope. No result in this job establishes operational recovery or phone-side verification.

For [#299](https://github.com/MontrealAI/CRYPTOGENESIS/pull/299), the same command continues into [visitor.sh](../research/genesis_test/community_reproduction/visitor.sh). It supersedes manual browser path edits and local checkout assembly in the original smoke notes. Use the reviewed revision above for the wallet, adapter and gateway. The earlier fixture comes from the exact Git tree below. The script reuses the locked Chromium binary with a fresh profile, Python Playwright 1.62.0 and [hash-locked Linux wheels](../research/genesis_test/community_reproduction/visitor-requirements.txt). Keep the verified kit pristine. Even an extra Python bytecode cache failed inventory during development. Extract fresh authenticated bytes and run with bytecode writes disabled.

| Disposable check | Required evidence |
|---|---|
| [Visitor profile](../research/genesis_test/browser_return/visitor_profile_test.mjs) and [coordinator](../research/genesis_test/browser_visitor_service/test_private_h2_h4_disposable.py) | Possession without pre-enrollment, six refusals, synthetic Block 2 through grant and payment, lost acknowledgements reconciled once. Control and exchange checks use fixtures. |
| [Baseline English Chromium](../research/genesis_test/browser_visitor_https/driver.py) | Create and recover, obtain 100 TEST at H3, sign 7 to Alice locally at H4, lose the acknowledgement, reopen, then verify the same ID in a clean French profile. Exactly one payment request, 84 TEST remaining, native 3-of-4, two witnesses, 10,000 conserved. |
| [Baseline French Chromium](../research/genesis_test/browser_visitor_field/disposable_edge/edge_browser_driver.py) | Separate legacy regression through the signer-free gateway, fresh wallet, grant, local signature and independent device verification of H4. Finalized status only tells the driver when to check. |
| [Guided private wallet](../research/genesis_test/browser_visitor_field/guided/README.md) | Run EN→FR and FR→EN on distinct disposable histories at 390 × 844. Require the private banner, unavailable proof refusal, device-only creation, hidden optional backup, explicit grant and signature, lost payment response and exact H4 receipt verified after restoring the same wallet in the other language. The server must see one grant and one payment per history. Check expiry disables actions. |

The [guided overlay](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7924295769) is the **only private visitor candidate**. The earlier base wallet remains a regression input. The intermediate renderer at `88ae4785d4094a35b84f7912515950aba7171441` changed the gateway digest and is superseded. This checkout restores the pinned base so the guided renderer and unit plan agree. Use the [preparation checklist](../research/genesis_test/browser_visitor_field/preprompt/PREPARE-FIRST.md) and [current operator decision](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7924187993) for scope. Readiness and cutoff tests only check synthetic data. Dotty alone controls field operation.

**Recovery input.** In each guided run, open the optional backup privately before closing the tab. Keep the payment ID separately. Select **Recover a wallet** / **Récupérer un portefeuille** on the other language page and enter the saved code locally. Verify the retained ID against the certified history. The test checks the same account, 84 TEST balance and H4 receipt. It does not imply automatic discovery on a fresh device. A fixture with an unavailable feed must refuse creation. The edge smoke test separately rejects stale witness reads and writes, then closes its socket. Expired guided controls stay disabled. The synthetic five-target STOP readback prevents further admission. No fixture reads provider state.

The #299 origins use ephemeral loopback HTTPS with a test certificate public key pin. Neither browser run measures public TLS, physical Safari or live persistence. No field controller, vault or private witness handoff runs here. The [earlier one-run approval](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7922752317) is consumed. Check #184 and #188 for any later result before considering an operational resume. A higher certified floor always takes precedence. Never repeat a grant or payment to repair missing evidence.

The [read-only job](../.github/workflows/community-00001-reproduction.yml) runs the [same script](../research/genesis_test/community_reproduction/reproduce.sh). It consumes the authenticated release. §2 separately describes rebuilding the publisher from source. The script checks both attestations before extraction, compares the nested bytes, verifies the inactive inventory and stages the closed pages. It fetches the [original #297 fixture](https://github.com/MontrealAI/CRYPTOGENESIS/tree/92a843838ae37264a742b490461d5cfd46fef15e/research/genesis_test/browser_return) by SHA and checks its Git tree. No checkout of #290 or #292 is needed. Both inputs are inside the outer release.

Expect both attestations, inactive 770 modules / 1,448 files / 42 loaded and simulated DOM PASS. The fresh fixture starts with 100 + 100 + 0 + 9,799 + 1 TEST. Four local seats certify a first 7 TEST transfer, two 100 TEST grants (14 fee each) and transfers of 7 and 5 (9 fee each). The two new wallets finish at 70 and 112, supply 10,000. The stock CPython reader verifies the native certificates and witness checkpoints. The JavaScript DOM, storage, response loss and route substitution here are simulated. This exercise proves neither real browser operation nor persistence on separate hosts.

Stop on a dirty checkout, missing input, wrong tool version, hash, signer, ref, nested bytes, inventory, replay, balance or exit status. Fix the cause in a clean directory. Never omit the provenance flags. The script removes its own private temporary directory on exit. After a hard kill discard the disposable worker including any temporary files. Keep only the source checkout and sanitized results. In #188 record UTC, exact commit, run/attempt link, tool versions, each failed stage and its correction. A second engineer should repeat on a fresh machine and report the recovery identifiers below without opening custody material.

### Operational recovery only after separate authorization

The following are **reported field evidence** from [#188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7921749405). The public test cannot independently replay retained private bytes.

| Original chain, certified height 2 | SHA-256 or transaction identifier |
|---|---|
| Settled transaction, never submit again | `d43522bc127762b6f0ab3447b30035cfcd0438962b3a720e865d53cf0779cdbd` |
| Native Block 2 seal | `8825ef4705f0522c4ebd19ca8e70efcc5b73017214ad611b5a37d2ceede95d81` |
| Witness checkpoint | `0058d10ae1ec9b078eb8d60f3a8ec46b48d194d8454944d7e52e028782218ba2` |
| Native-only coordinator used for settlement | `e2c42ad873898ff443b600fed94b59ed77b3e0e0d0e9615e378e4d8a814d858c` |

1. Confirm current scope, STOP owner and the latest #184 decision. Keep admission closed. Through the approved private custody channel obtain the [approved Genesis](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7892871642), authenticated role and storage bindings, seal history, witness policy, retained packet and exact controller inventory. Authenticate against independently retained pins. Missing evidence or a newer or conflicting floor means stop and reconcile.
2. Hash the original bytes against the table. Use the stock verifier to replay from the original Genesis through height 2, verify 3 distinct votes of 4, the exact transaction once, balances and supply. Verify two distinct witnesses of three, policy digest, predecessor, issuance and signed height, chain ID, native block ID and state root against replay. Obtain those last three values privately. The seal digest is **not** the native block ID. The public settlement report does not supply it. Check historical validity at issuance and require fresh authenticated witness continuity on that same floor before a restore.
3. Fence duplicate signers. Compare all four original stores read-only under exclusive control, including committed WAL data. Require the same certified height, tip, state and witness floor. The clean-start check for empty queues and no active round applies before fresh work. It currently fails. Never clear pending data to pass it. Follow the [current hold](#pending-grant-at-block-2) for the interrupted grant. Use only authorized **restore**. Never use open, initialize Genesis, downgrade to height 1, discard sidecars or resubmit Block 2. The [field controller reported all four H2 restores](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7924037165). An outside engineer cannot attest to current disk state from this repository.
4. Require separate authority for any new transaction. Retain its ID privately before sending. On ambiguity freeze sends and reconcile that ID against certified history. Absence or gateway acknowledgment cannot establish finality. Never re-sign or automatically retry. Preserve the original evidence and escalate unresolved cases to the STOP owner.

#### Private recovery inventory

Use the [Founder-approved custody route](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7921842608). Vincent Boucher is the accountable operator and STOP owner. Identify the case by **Community TEST 00001**, the original Genesis digest and the H2 seal above. Through the established authenticated Ubuntu custodian and Mac Studio controller exchange, request the sealed inventory and an independently authenticated copy of its commitments. Confirm current authority in #184. Do not request files or recovery locations in a public issue. A missing item, unclear provenance, conflicting copy or inaccessible backup is a recovery blocker. Keep the originals unchanged.

| Retrieve privately through the designated custodian | Verify before use |
|---|---|
| Genesis review packet, chain ID, policy and roster, original H1/H2 seals and all retained witness renewals | Hash raw bytes before parsing. Compare with the approved review and the recorded [offline replay](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7922570454). The settlement packet above identifies a historical observation. Authenticate every successor and use the latest verified predecessor. Never assume the public H2 packet is the most recent renewal. |
| Four encrypted stores, role and volume bindings, WAL and sidecars, backup inventory, original identity locks | Have the authorized custodian compare read-only snapshots and restore evidence against the independently replayed state. Test access to existing backups by rereading them. Independent backup availability remains unproven here. |
| Approved local signer custody, witness and sponsor bindings, exact private controller sources and dependency manifests | Check public role identities, independently pinned file hashes, signer fencing and the [H2 wiring contract](../research/genesis_test/browser_visitor_field/FIELD-H2-WIRING.md). Keep each secret with its custodian. Never transfer validator keys to the gateway or reuse the H1 controller. |
| Authorized scope, STOP and access baseline, authenticated route bindings, rendered app manifest, native receipts, reservations and pending IDs | Compare private deployment bytes and settings with independent approvals, verify outstanding IDs read-only and reconcile every store. Verify the fresh witness only after non-signing setup. A replacement machine or clean software build does not recover the ledger. |

**Reproduction corrections.** [First clean runner](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/50866812151) passed both attestations and inactive verification, then failed at the native fixture. Its suppressed diagnostics do not establish the precise cause. The initial command implicitly selected a host OpenSSL CLI. Explicitly select both bundled libraries, including the memory backend, to eliminate that dependency. GitHub CLI 2.46.0 lacks attestation support. The script now checks the flags first.

**Superseded field paths.** The [SQLite sidecar refusal](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7918954936) led to [database plus WAL recovery](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7919067690) at height 1. [Changing cellular addresses](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7921134435) led to separate [one-file intake](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7921339052) and [closure](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7921365897) before native settlement. Old approvals, timing, access rules and R7 inputs below are historical only.

## 1. Identify and verify the exact release

| Input | Authoritative value |
|---|---|
| Validator implementation | Original v3.3.3; exact protected original source `f1451c5747db481977bc0b1bf2aac89130108ad7`; original modules stay byte-identical |
| Publisher integration | [`b1fe8530f7eef851bd5a357429ed060aa12da6da`](https://github.com/MontrealAI/CRYPTOGENESIS/commit/b1fe8530f7eef851bd5a357429ed060aa12da6da) |
| Protected workflow | [Run 50643947967](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/50643947967) and its [pinned workflow source](https://github.com/MontrealAI/CRYPTOGENESIS/blob/b1fe8530f7eef851bd5a357429ed060aa12da6da/.github/workflows/v333-public-input-qualification.yml) |
| Release | [`community-00001-test-b1fe8530f7ee`](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/community-00001-test-b1fe8530f7ee) |
| [Publisher job](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/50643947967/job/156270452846) | [Attestation 84221740](https://github.com/MontrealAI/CRYPTOGENESIS/attestations/84221740) covers both subjects, [Rekor entry 4513401564](https://search.sigstore.dev/?logIndex=4513401564). Verify each archive independently. |
| Outer `community-00001-TEST.tar` | `69f116de1b1074b375feb47b5bb2b069e3a868fdca39e30756b659be6fcaf2ef` |
| Inner `sovereign-validator-TEST.tar.gz` | `a46cd79931027cbcff6e66806cf6071e1d745dd64dcdc06fb74480bd5df6ec33` |
| Installed `MANIFEST.json` | `37f2353edfda06836a31ecbe85010a95e59892dd131a18ef1edb5b5642a15626` |
| Deployment adapter / browser build | `bf264e1505c202a2741acf8bb4a1357f3a539ecf` / `3855fda5625971e5444983c471a96a97f72d9e89` |
| Grant controls / progress | `9ceb8d4d4c9c8399db577b0976deeea9f5ae0bd9` / `9678acbe147bafd8fbf466ff04427b079708820e` |
| Bundled runtime | CPython 3.12.16, OpenSSL 3.5.10, candidate/runtime.json SHA-256 `b5209a94c06ecdffb3b46e02cda4b23f089c0a4d79c3eaaa8c77213ce9803984` |
| SOFTWARE.json SHA-256 | `5b5a160ffc44413e89f9ba9fcd07f24a8fb565f25ec516f7de024aaa8c91898b` |
| [Effective TEST profile](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7892861021) | 4 validators, 4 governors, 3 witnesses, 5 initial accounts. PQ-only ML-DSA-65 and SLH-DSA-SHA2-128f, bounded v2 validator expansion, payments only. One Founder administration. |

[Guided regression source 085761a](https://github.com/MontrealAI/CRYPTOGENESIS/commit/085761acc015051c0c0d26e71d964056b2f630a2) restores the original gateway and combines it with [guided wallet 4e8f4cc](https://github.com/MontrealAI/CRYPTOGENESIS/commit/4e8f4cceb4c074919ca1c22aad88f558d3a78e1d). The subsequent [amount correction](https://github.com/MontrealAI/CRYPTOGENESIS/pull/299#discussion_r5006917785) binds the guided amount to the approved 7 TEST before review and signing. An incorrect amount used to risk reserving a nonce for a request the gateway would refuse. The [settled-wallet correction](https://github.com/MontrealAI/CRYPTOGENESIS/pull/299#discussion_r5007004127) also checks the certified phase and nonce before signing. Review and signing stay disabled after H4, including in a fresh profile. Require the disposable negative test and use the full tested checkout SHA in #188 for the complete automation. The following SHA-256 commitments identify the invariant inputs. Every ephemeral render gets its own build digest.

| Asset | SHA-256 |
|---|---|
| Browser core.zip | `4be250e6778d3de2a6b090a9a3cb01ad7761de5d8f8f0031f1317cd6c5f5c380` |
| Browser pq.js | `be434653832542e15b488c373112c2d26d7c4820a474124ef771e9e8792e738f` |
| Browser worker.js | `279f547a798cff51b9d24e4f8e7c1553e648f82e759ab80f5c1d8631e7721b01` |
| Gateway and base renderer | `164cded503a54b4e99c0d0f3a7cc7ff35174d7d863ebc5365c4a1df41ffaa9d8` |
| Guided renderer | `a63f01fb82ccbdbf93a16d0fe43445a1af24823e2c607663b66f4675e218027e` |
| Guided entrance | `128361e4a1e6dd4ca3d986a97edb49040ca4e2f1509dca676fa3f6c012c60c59` |
| Native dependency inventory | `a6420012a483678f59ff33f634c95014a092a31569602425834d9eae6e98d8f1` |

[verify_stock.py](../research/genesis_test/community_reproduction/verify_stock.py) compares 770 installed modules against original Git tree `aec0f1238818588b9dffd60c5611fb7d378798bd` and every file inside the browser core. The two desktop trial utilities excluded by the [release recipe](https://github.com/MontrealAI/CRYPTOGENESIS/blob/b1fe8530f7eef851bd5a357429ed060aa12da6da/research/genesis_test/native_runtime/stage.py) stay excluded. The [npm lock](../research/genesis_test/browser_return/https/package-lock.json) selects @sparticuz/chromium 158.0.1 and playwright-core 1.66.1. Native, simulated DOM, standard Chromium and guided mobile viewport tests use distinct fixtures. Each guided test has one loopback origin, a sponsor validity of 12 blocks, grant 100 plus 14 fee and payment 7 plus 9 fee. The pinned synthetic witness lasts 3,600 seconds and the disposable gateway fixture ends after 600 seconds. Neither value defines a field limit. The observed live witness lasted 900 seconds.

Run with Bash, GNU tar, SHA-256 tools, and the GitHub CLI ([attestation verification reference](https://cli.github.com/manual/gh_attestation_verify)). Use your own GitHub account if authentication is needed. Do not use anyone else’s credentials.

```bash
set -euo pipefail
umask 077
work="$(mktemp -d)"
cd "$work"
repo=MontrealAI/CRYPTOGENESIS
release=community-00001-test-b1fe8530f7ee
source=b1fe8530f7eef851bd5a357429ed060aa12da6da
gh release download "$release" --repo "$repo" --pattern community-00001-TEST.tar --pattern sovereign-validator-TEST.tar.gz
sha256sum -c <<'SHA256'
69f116de1b1074b375feb47b5bb2b069e3a868fdca39e30756b659be6fcaf2ef  community-00001-TEST.tar
a46cd79931027cbcff6e66806cf6071e1d745dd64dcdc06fb74480bd5df6ec33  sovereign-validator-TEST.tar.gz
SHA256
for archive in community-00001-TEST.tar sovereign-validator-TEST.tar.gz; do
  gh attestation verify "$archive" --repo "$repo" \
    --signer-workflow "$repo/.github/workflows/v333-public-input-qualification.yml" \
    --source-digest "$source" --source-ref refs/heads/test/v333-operational-publisher \
    --deny-self-hosted-runners
done
tar -xOf community-00001-TEST.tar sovereign-validator-TEST.tar.gz |
  cmp - sovereign-validator-TEST.tar.gz
```

Fail on any mismatch. Do not substitute a workflow artifact download wrapper for the release archive, accept a different signer, or satisfy provenance with a checksum alone.

## 2. Reproduce the build and inactive verification

1. Open the pinned workflow source above, not the current default branch. Reproduce its two build legs on independent clean workers using the specified interpreter, native libraries, toolchain and dependency pins. The Community assembly entry point is [`assemble_community.py` at the publisher revision](https://github.com/MontrealAI/CRYPTOGENESIS/blob/b1fe8530f7eef851bd5a357429ed060aa12da6da/research/genesis_test/community_software/assemble_community.py). Follow the workflow’s checkout layout and environment. Do not replace the build inputs with current package versions.
2. Compare the complete archives from build A and B, then compare the release hashes above. The historical workflow is evidence of its run, not evidence of your new build. Record your own SHA-256 results and worker provenance.
3. In the verified private working directory from §1, check the bundled runtime. Do not start network services or enter keys:

```bash
tar -xzf sovereign-validator-TEST.tar.gz --no-same-owner
cd SOVEREIGN-Validator-TEST
manifest=37f2353edfda06836a31ecbe85010a95e59892dd131a18ef1edb5b5642a15626
printf '%s  MANIFEST.json\n' "$manifest" | sha256sum -c -
env -i PATH=/usr/bin:/bin ./python/bin/python3.12 -ISB verify.py "$manifest"
```

Record the exit code, inventory verification and inactive check. A local rehearsal on disposable identities is not evidence that the operating validators restarted.

## 3. Additional disposable topology checks outside the automated rehearsal

Use four separately enrolled disposable validator roles, a signer-free gateway, and separate witness roles. Label a simulation or disposable chain honestly. In the Founder-operated topology, four hosts under one account are **one administrative domain**, not four independent custodians.

| Phase | Required observation; stop if it fails |
|---|---|
| Install and recover | Manifest verified per host. Distinct encrypted state volume and original identity per seat; duplicate signer refused. Restore the prior certified tip from each state volume, not an older archive with a similar name. |
| Witness continuity | Verify independently retained prior certificate and exact genesis, chain ID, height, tip and state commitment. Obtain a fresh 2-of-3 witness checkpoint anchored to that same floor. Freshness alone cannot resolve a conflicting floor. |
| Safety and route | Verify the exact five already-authorized targets, account plan, pricing coverage, disjoint validator and gateway STOP targets, guest deadlines and independent AWS shutdown/cleanup readback. Reserve time for shutdown to be observed, not just requested. Only the gateway serves HTTPS; the selected origin has normal public certificate validation, restricted reachability and no signer. Remove any temporary certificate-validation ingress before serving the application. |
| Admit one payment | Only after all four validator restores agree with the expected floor and have no pending payment, forward one reviewed intent through an authenticated one-use mailbox. Acknowledge transport separately from finality. If a response is lost or admission is ambiguous, reconcile the native chain by exact transaction ID; do not submit again blindly. |
| Verify and close | Verify the 3-of-4 native certificate separately from the 2-of-3 witness checkpoint. Replay native state, verify amount/fee/conservation, and require readback from all four stores. On the physical iPhone cellular path verify actual Safari trust and on-device native finality. Stop all five and read back their stopped states and the removed temporary access. Reconcile costs after usage appears. |

Required negative cases: changed/missing checkpoint, wrong seat or disk, duplicate signer, wrong TLS origin, wrong authorized payment bytes, duplicate or late delivery, and late/missing STOP. Keep the actual outcome for each; do not replace a failure with a later pass.

## 4. Historical handoff for the first private trial

The durable evidence stops at certified block 1 until a new native certificate is independently verified. Use the [decision register #184](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7899846430) and the [engineering register #188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7899847717) together. The private approval is for one valueless payment, existing five hosts, C$0, and a maximum 20-minute window with independent shutdown and verified cleanup. The Founder removed the aggregate 256 MiB traffic ceiling for that trial only. Any public opening or further payment needs its own authority.

An independent execution team needs these inputs from the authorized custodian, not from a public issue:

- The authenticated private commissioning code archive, complete file manifest, exact immutable archive digest, and instructions for obtaining the expected digest independently. Keep an escrowed backup in a separately controlled private store.
- The approved Genesis and role-review packet; current retained height-one seal plus later persisted witness packet; per-host authenticated identity and volume bindings; and authorized role-specific access. Obtain pins separately from the copy they authenticate.
- A fresh witness renewal and the one authorized signed intent produced on the Founder’s system, via the established private handoff. Do not move vaults, signing keys or recovery credentials to the gateway, GitHub or CI.
- Exact window, current allowlist, both origin and certificate readbacks, private return channels, rollback/STOP contacts and cleanup receipts. Keep operational IPs, URLs bearing access data, credentials, signed payment files and private receipts out of the public repo and Actions logs.

The [staged R7 evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7899847717) verified 36 files and selected the later persisted checkpoint. The [subsequent controls checkpoint](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7900562281) is local-only; neither proves a live restart or phone settlement. If these private artifacts are unavailable, §1–§3 remain repeatable. **Do not claim the Founder’s private field run is reproducible from this public runbook alone.**

## 5. Record a reproducible result

Publish a redacted record in #188. Put changes of operating authority in #184. Record repository and exact source/tag, artifact hashes, test environment and start/end UTC, independent reproduction vs operator report, what was not run, final verdict, and a disposition for each failed check. For a live authorized run add certified height and native/witness verification, persistent readbacks, AWS stop/cleanup, and cost reconciliation. Keep known-good source commits and inputs by immutable digest; privately archive exact artifact bytes before CI retention expires. Test the backups by independently re-reading them, not only by recording their names.

The entry point prints a disposable-only summary with the actual commit, tree, UTC stage boundaries, elapsed seconds and exit status. Actions also retains it on the job summary. Copy it and the per-language guided manifest hashes and timings from the log into #188 while available. The fixture input digest is SHA-256 of the matching lines of `git ls-tree -r --full-tree HEAD` in Git order, including line feeds, for the workflow, community_reproduction, browser_return and browser_visitor_* paths. It covers checked-in configuration. Report rendered bytes separately. A cancelled process may leave an incomplete summary. Count only completed stages. Use the last observed stage and job conclusion if cleanup could not run.

Append one sanitized #188 comment per result. Link corrections to earlier attempts without editing their outcomes. Use these fields even for partial runs. Write “unobserved” where evidence is absent.

| Field | Include |
|---|---|
| Scope and build | Fixture, physical observation or verified live result, #184 authority, owner, exact checkout and tree, release and runtime pins, browser and OS version, reviewed configuration digest and rendered manifest digest. Hash only public-safe evidence for publication. Keep sensitive configuration and signed material private. |
| UTC timings | Start, software verification, setup complete, witness issuance and expiry, four-seat restore, link ready, grant, payment, verification, recovery, STOP and cleanup. Record durations, failure stage and timing sources. |
| Settlement | Only authorized public transaction IDs, native height, certificate and witness verification, device receipt result, exact-ID reconciliation, conservation and all four post-close store comparisons. No raw envelopes. |
| Closeout | Five stopped, baseline rules restored, temporary controls and access removed, billing status, failure or success, first blocker, next certified floor and owner. Link the exact workflow run and attempt for CI. |

## Résumé de reprise (FR)

Une équipe indépendante peut vérifier les deux archives (§1), reconstruire leur contenu en suivant le workflow épinglé (§2) et refaire les essais sur une chaîne jetable (§3), sans clé du fondateur ni compte AWS partagé. Pour la reprise, suivre les consignes du bloc 2 ci-dessus. Les sections 4 et 6 sont historiques. Réutiliser le bon point de contrôle certifié, ne pas créer une nouvelle genèse. En cas de soumission ambiguë, vérifier le résultat sur la chaîne avant toute autre action. Consigner les décisions dans #184, les preuves expurgées dans #188 et conserver les données privées hors de GitHub. Ce document ne permet ni l’ouverture publique ni un nouveau paiement.

## 6. Historical field corrections from the 2026-12-21 UTC preflight

[Decision and owners](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7900802193) · [Reproduction evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7900894851)

**HOLD before activation.** The last independently replayed private height is 1. Dotty coordinates AWS from the Founder-designated Mac Studio; see the [controller decision](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7901374913). Vincent Boucher owns the local unlock, physical iPhone gesture and STOP. The separate verification worker replays the artifacts and compares each store. The field controller must also stop on any unmet condition. These roles share one administrative domain.

| Additional software input | SHA-256 |
|---|---|
| Native candidate runtime manifest | `b5209a94c06ecdffb3b46e02cda4b23f089c0a4d79c3eaaa8c77213ce9803984` |
| Reader source before private build | `cbe7f9f46f4f5d1060e971c5b3e07770a73a2bc58754cd63344af3032d59e7f3` |
| Browser verifier worker | `279f547a798cff51b9d24e4f8e7c1553e648f82e759ab80f5c1d8631e7721b01` |
| Private R7 code archive, 36 entries | `5966443c4f3ff3fd8776628524f96a1a95ed60c285ebe39bdba9be031de70405` |
| Post-R7 control overlay, 3 entries | `225d4873566bbaf551988df82c0a41e533988d07ba9757ab7febb22ecd1cbbff` |

### Reproduce the inactive verification on an incompatible Linux host

The observed host glibc 2.34 failed to load a required GLIBC_2.38 symbol. Keep the published libraries unchanged. On a trusted Linux x86-64 host with the previously verified Ubuntu base available, run from the extracted validator directory after §1. The verifier requires a writable temporary directory. This command provides volatile space and keeps the kit read-only. It does not run the SSH controller.

```bash
set -euo pipefail
base=docker.io/library/ubuntu@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09
manifest=37f2353edfda06836a31ecbe85010a95e59892dd131a18ef1edb5b5642a15626
docker run --rm --pull never --network none --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=64m --cap-drop ALL \
  --security-opt no-new-privileges --user "$(id -u):$(id -g)" \
  -v "$PWD:/kit:ro" -w /kit "$base" ./python/bin/python3.12 -ISB verify.py "$manifest"
```

The latest preflight matched an [unchanged witness-size synthetic return](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7901964700). Seven actual controls were independently read back, then [the unused schedules were cleared](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7902160659) after verifying all five hosts remained stopped and baseline rules unchanged. This does not record a live payment or consume its approval.

### Private controller sequence

1. Recheck the current Free Plan, applicable coverage, exact host and encrypted-volume bindings and original access-rule identities. Inventory the scheduler by group and name. Read back UTC trigger times, enabled state, action, exact targets, principal, policy, disabled flexible windows and zero retries. Past one-time triggers can still appear enabled. Require separate four-seat and gateway STOP plus independent revocation of every temporary rule. The [Founder’s narrow R7 exception](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7901011121) allows only the temporary scheduler group, a role restricted to stopping the five hosts and removing this trial’s temporary rules, and one-time schedules for those actions. Check C$0 coverage first. Keep all other resource restrictions. Do not modify unrelated schedules. Remove temporary controls after verifying closure.
2. Validate the archived four-seat commitment against [the original R2 report](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7893921719). Retain the **later** packet as the next predecessor. Check both packet signatures, original seal, transaction, issuance order, policy, state, tip, floor and height using the stock verifier. Historical evaluation at the archived observation time only establishes past validity. Require a newly authenticated 2-of-3 renewal on that exact floor, valid beyond the guest cutoff. [Ubuntu’s locked preflight passed](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7900988262). Confirm the existing authenticated Ubuntu role channel and measured return time with Dotty before arming a live clock. Do not create another remote access path.
3. Pin the rendered app, API, service and actual verifier inventory separately. Verify public trust and the current single-host cellular restriction for both origins. Require challenge removal before application access. Browser proof bytes and the one-use submission gate stay separate. Measure all four restores and retain each response. Deliver only the actual controller restore marker to the gateway. The predicted digest is for comparison only.
4. Admit the one reviewed canonical envelope at most once. Before opening admission, use observed transport timing and the selected controller’s real deadlines to reserve quorum, witness return, persistence, and independent shutdown readback. These are operating allocations, not protocol limits. Never extend past the approved outer window or silently change the pinned controller; if a proposed timing change needs different code, qualify that exact artifact first. Save the original transaction ID privately before releasing the bytes. On ambiguity switch to read-only reconciliation immediately.
5. Preserve the next seal as soon as it exists. Bind the returned witness packet to the exact seal and transaction and independently authenticate both signers. Record native finality, current witness, controller receipt, four closed-store comparisons, Safari result, cleanup and billing as separate outcomes. Preserve any failure even when a later check passes. A failed browser check cannot undo a certified payment. A fresh payment by a returning wallet requires separate authority outside this private run.
6. Read back all five stopped states and original security-group rule identities. Verify that temporary credentials, channels and access are retired. Keep independent protection until shutdown and cleanup are observed. Leave existing encrypted backups in place. No additional field backup destination is approved. For a new destination, record the access list and retention privately and get explicit approval first. Verify any approved copy by rereading every artifact. Reconcile the final net charge only after billing has caught up.

**FR** — Toujours au bloc 1 lors de la reprise vérifiée. Confirmer les échéances réelles des arrêts et du retrait des accès. Renouveler le dernier point de contrôle conservé. En cas de doute, rechercher le paiement par son identifiant sans le signer ni le transmettre une deuxième fois. La décision d’ouverture publique reste distincte.
