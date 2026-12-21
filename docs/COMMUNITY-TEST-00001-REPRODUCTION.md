# Community TEST 00001 — independent reproduction runbook

**Status:** valueless TEST only. This runbook is not authorization to launch infrastructure, access the Founder’s nodes, initialize Genesis, sign a payment, or open the network publicly.

Start with §1 and §2 on a disposable Ubuntu 24.04 x86-64 system. A team with no access to the Founder’s machines can reproduce the published build and its inactive installation. Repeating the private field commissioning additionally requires a custodian-authenticated handoff; reproducing it does not mean generating a replacement Genesis or copying an operating signer.


## Current checkpoint (2026-12-21 UTC)

**Block 2 is the verified handoff point. The one-use private Safari trial is complete; the public TESTnet is not open.** Start here for any subsequent authorized operational resume. The height-one instructions in §§4 and 6 describe the historical run, not today's chain tip or unspent authority.

| Item | Verified outcome |
|---|---|
| Original Community TEST 00001 Genesis SHA-256 | `91a46050af0da613c3f6f7e885c7f58dcec8f7ee0c9f3992f70704af4b724a70` |
| Physical iPhone Safari over cellular | Submitted the exact **pre-signed** TEST transfer once. This did not exercise browser-local signing or phone-side verification of the resulting Block 2. |
| Native settlement | 3-of-4 finality; 5 TEST transferred; 9 TEST fee; Alice 89, Bob 93, fee collector 18; total supply 10,000 valueless TEST. |
| Witnesses and persistence | Two Ubuntu history witnesses verified the native result and signed the checkpoint. All four original validator seats persisted height 2 under one Founder administrative domain. |
| Closeout | All five existing AWS instances stopped; baseline access restored; nine temporary native-run schedules retired. Final billing was not independently audited. |

[Exact transaction ID, block ID and proof digests](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7921749405) · [AWS closeout](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7921764700) · [Operational handoff](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7921842608)

For a clean-room reproduction, use §§1–3 on a disposable TEST chain; no Founder credentials or existing live volumes are required. For a separately authorized operational resume, obtain the retained Block 2 seal and witness checkpoint through the approved private custody handoff. Verify exact digests, Genesis, the native certificate and the witnessed floor; reconcile all original validator stores before allowing any fresh send. Do not reinitialize Genesis, roll back to height 1 or resubmit the settled transaction. If a future submission is ambiguous, reconcile its exact transaction ID, rather than issuing another payment.

The next qualification is the [bilingual visitor wallet (#297)](https://github.com/MontrealAI/CRYPTOGENESIS/pull/297): create or restore a wallet, obtain TEST, sign and send in the browser, independently verify native finality, then recover the receipt on return. Record a clean browser run with exact build and platform in #188 and distinguish disposable evidence from same-chain field evidence. The closed draft does not enable public funding or submission. Public opening remains a separate decision.

**FR** — Le dernier point de reprise vérifié est le **bloc 2**. L’essai privé sur iPhone a transmis un paiement présigné; il ne démontre ni la signature dans Safari ni la vérification du bloc 2 sur le téléphone. Les quatre validateurs ont conservé le bloc; les cinq instances AWS ont été arrêtées. Reprendre la chaîne existante seulement avec l’autorisation applicable et le point de contrôle authentifié. Ne pas retransmettre le paiement. L’ouverture publique reste distincte.

## 1. Identify and verify the exact release

| Input | Authoritative value |
|---|---|
| Validator implementation | Original v3.3.3; exact protected original source `f1451c5747db481977bc0b1bf2aac89130108ad7`; original modules stay byte-identical |
| Publisher integration | [`b1fe8530f7eef851bd5a357429ed060aa12da6da`](https://github.com/MontrealAI/CRYPTOGENESIS/commit/b1fe8530f7eef851bd5a357429ed060aa12da6da) |
| Protected workflow | [Run 50643947967](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/50643947967) and its [pinned workflow source](https://github.com/MontrealAI/CRYPTOGENESIS/blob/b1fe8530f7eef851bd5a357429ed060aa12da6da/.github/workflows/v333-public-input-qualification.yml) |
| Release | [`community-00001-test-b1fe8530f7ee`](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/community-00001-test-b1fe8530f7ee) |
| Outer `community-00001-TEST.tar` | `69f116de1b1074b375feb47b5bb2b069e3a868fdca39e30756b659be6fcaf2ef` |
| Inner `sovereign-validator-TEST.tar.gz` | `a46cd79931027cbcff6e66806cf6071e1d745dd64dcdc06fb74480bd5df6ec33` |
| Installed `MANIFEST.json` | `37f2353edfda06836a31ecbe85010a95e59892dd131a18ef1edb5b5642a15626` |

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

## 3. Reproduce commissioning without touching the real chain

Use four separately enrolled disposable validator roles, a signer-free gateway, and separate witness roles. Label a simulation or disposable chain honestly. In the Founder-operated topology, four hosts under one account are **one administrative domain**, not four independent custodians.

| Phase | Required observation; stop if it fails |
|---|---|
| Install and recover | Manifest verified per host. Distinct encrypted state volume and original identity per seat; duplicate signer refused. Restore the prior certified tip from each state volume, not an older archive with a similar name. |
| Witness continuity | Verify independently retained prior certificate and exact genesis, chain ID, height, tip and state commitment. Obtain a fresh 2-of-3 witness checkpoint anchored to that same floor. Freshness alone cannot resolve a conflicting floor. |
| Safety and route | Verify the exact five already-authorized targets, account plan, pricing coverage, disjoint validator and gateway STOP targets, guest deadlines and independent AWS shutdown/cleanup readback. Reserve time for shutdown to be observed, not just requested. Only the gateway serves HTTPS; the two exact origins have normal public certificate validation, restricted reachability and no signer. Remove any temporary certificate-validation ingress before serving the application. |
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

## Résumé de reprise (FR)

Une équipe indépendante peut vérifier les deux archives (§1), reconstruire leur contenu en suivant le workflow épinglé (§2) et refaire les essais sur une chaîne jetable (§3), sans clé du fondateur ni compte AWS partagé. La reprise de la chaîne privée exige la remise authentifiée des éléments du §4. Réutiliser le bon point de contrôle certifié, ne pas créer une nouvelle genèse. En cas de soumission ambiguë, vérifier le résultat sur la chaîne avant toute autre action. Consigner les décisions dans #184, les preuves expurgées dans #188 et conserver les données privées hors de GitHub. Ce document ne permet ni l’ouverture publique ni un nouveau paiement.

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
