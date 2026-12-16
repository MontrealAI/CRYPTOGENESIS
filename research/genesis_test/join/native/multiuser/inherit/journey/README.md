# SOVEREIGN Ω · Restoring a TEST wallet and funding work

[Shared entry](https://sovereign-live.montrealai.chatgpt.site/) · [24-block archive](https://sovereign-receipts.montrealai.chatgpt.site/#continuity) · [Room owner and limits](../../live/README.md) · [Operating decisions](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184) · [Evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188)

**Durable commissioning and the physical outage trial remain on hold.** These are separate, valueless laboratory histories. A published entry can show that finality is paused. The history viewer verifies earlier signatures without a wallet. It cannot establish a current quorum. The archive owner retains the existing origin and links. This directory adds a portable verifier for a different trial. No new public service or authority.

**Aucune ouverture permanente.** Le lien de la salle reste accessible sans portefeuille. Si la finalité est suspendue, utilisez les archives en lecture seule. Chaque essai utilise une chaîne distincte et des TEST sans valeur. Les reçus historiques ne garantissent pas la reprise du réseau. Ne communiquez jamais votre sauvegarde ni son mot de passe.

## What to verify

**Engineering observation, 15 December 2026.** The [shared preview](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7754091003) at its own h1 initially displayed a pause, then Connected and three signatures after browser verification. English and French wallet choices were visible. This is a temporary single-host preview. It is separate from the [12-certificate hosted preflight](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7754045907), the archive and every case below. The room's operator reports hosting-layer HTML changes. Do not import other wallets or use it for durable custody.

[Source 8214f99](https://github.com/MontrealAI/CRYPTOGENESIS/commit/8214f998afe85f98768de437b6e747eeb7edfeaa) · [installed files](evidence/build.json) · [anchor](evidence/anchor.json) · [recorded actions](evidence/run.json) · [all deltas](evidence/reconciliation.json) · [cold replica](evidence/reopened.json). Installed file-map SHA-256 `312b197c530a5c221aacb632894bd8724d500f1b589ccb55f569597ee542bbaf` over the checked-in build.json bytes.

**Linux operator control, Chromium 158.0.8127.0 and WebKit 26.5 wallets.** The 27-block control used native operators on a single computer. Browser wallets verified the chain and signed their own actions. It cannot qualify browser validator availability. The matched run with Chromium validators reached h10 and stopped with open escrow. An older build reached h16. None of these histories can resume a lost signer.

| Height | Certified result on the Linux control |
|---|---|
| 1–4 | Two separate 100 TEST grants. The first visitor paid Bob 7 plus 9 while the second claim waited. Reload and lookup used the original transaction. Activity, address, 84 TEST and nonce 1 matched after encrypted restore in fresh French WebKit. |
| 5–6 | The first relay and proof route were isolated and D retired from the test. A, B and C certified 5 TEST to the other visitor, then 1 TEST to Bob. The visitor had 70 at nonce 2 and then 60 at nonce 3. |
| 7–14 | Compute activation. The restored visitor funded 40. Alice submitted the [first report](evidence/first.json). The replacement D to E and Commerce activation preserved 40 in escrow. The operators reopened their journals. Bob reviewed and the sponsor accepted. Two seats could not certify. The worker settled once. |
| 15–21 | C to F, a payment and a fresh 5 TEST commission. The other visitor used the same method on h16, submitted the [second report](evidence/second.json) and settled after review and acceptance. |
| 22–27 | Worker cancellation returned 4 on a third commission. A conditional contract deployed and returned 0 for the tested nonzero input, using 5 fuel and 9 fee. A reviewed storage change raised the page allowance from 80 to 81. A payment of 2 plus 9 finalized under the new state. |

Each checkpoint reconciled to 10,000 TEST across accounts and escrow. The fee account ended at 192, included in that total. Further resolutions of the three Jobs were refused. The restored visitor ended at 0 with nonce 8. There were no outstanding Jobs on this control. The surviving route handled 461 raw reads, the first route stayed at 60. Three fresh WebKit contexts verified h3, h14 and h21 without a wallet. After the operator process exited, the separate read-only verifier checked h27 in Chrome. [Reader manifest](evidence/reader.json) covers 133 files. A Helia restart returned all 109 raw objects, 16,581,206 bytes. The retained JOIN-1-27-TEST.zip SHA-256 is `12ff1a8765299e16e8e96b8f88ce17762f1cf5a5e520edd0c9d74bbb32224e8d`. It includes the raw history and portable verification site. It is a local handoff artifact.

[Reuse comparison](evidence/comparison.json) · Four counterbalanced runs per method per input. Same raw reads, checks, replay and output serialization. On the second mission the reused method took 3,574.914 ms median compared with 3,349.411 ms for ordinary one-pass analysis. Both returned identical reports. The observed result was slower. Concurrency, human effort, rights, real operating costs and independent reuse remain uncontrolled. No economic benefit was demonstrated.

[Separate research decoder](block_probe.py) · [Results](evidence/block-probe.json). The additional self-contained i64 result block passes on this research build. Both browsers matched all 138 comparisons, including the original 74, the recorded block gap and 63 additional trials. This build still abstains on a 56-byte loop with no back edge (037e20020b). Native result 8, fuel 2, fee 64. Reproduce with `python block_probe.py "$pinned19/trial.json" "$tmp/probe.json"`. The research decoder is excluded from the integrated wallet, the verifier and the standing preview.


## Evidence boundaries

* [96-row capability inventory](../CAPABILITIES.md) covers 37 native ledger kinds, 31 Compute actions and cross-cutting services. Run `python ../spec.py` to detect vocabulary drift. Keep its original 18/19-block scope. [Room-specific overrides](../../live/ROOM.md) apply only there. The following journeys add coverage to the private app under [compose.py](compose.py). No general Compute admission follows.
* **Holder.** In the private application, choose Create or Restore, then Get TEST, Send, Receive, Fund a Job or Verify. Fund stays locked before governed Compute admission. The transfer form shows destination, amount, fee and total. A sent intent uses lookup by its original ID. A new grant request after a tip change can race a pin acknowledgement. The lab writer consumes a renewal only when the account policy and grant payload match the one being processed. It fails on unrelated inputs. This is a two-claim test, with no general queue throughput claim.
* **Worker and reviewer.** [jobs.js](jobs.js) previews ordinary requests before approval. The wallet signs only an unchanged quote on the same tip. The sponsor chooses a certified history CID. A worker recomputes visitor grants, transfers and ledger fees. The sponsor, worker and reviewer compare the specification, evidence and verdict under separate keys. One controller drives them. Work delivery and comparison still require the harness. Cancel by the worker returns open escrow. Expiry, prerequisite refunds, dispute UI and human adjudication require separate tests.
* **Validator.** [journey.py](journey.py) uses Seat, the native round implementation, journals and Web Locks. The controller routes round frames. Wallet submissions use WebSockets. The two Helia services explicitly pin and reread every raw dependency. The first service refuses both paths after h4. This is simulated route loss on one computer. The optional `--native-reference` only replaces the operator fixtures on the controller page with explicit Linux calls in [control.py](control.py). Never report that control as browser validation. Neither mode authorizes shutdown or enrollment. See the [prior panel rehearsal](../survive/README.md) for browser voting over relay.
* **Developer.** [differential.py](differential.py) compares pinned Wasmtime 51.0.0 with per-engine replay and an interrupted worker restart on the exact 19-block history. The Chromium record includes all 74 queries and responses. The WebKit summary shares the digest. The typed decoder handles a single layout with bounded i64 expressions, including nested local.get / i64.eqz / if choices. The 54-byte count-leading-zeros case and earlier conditional now match. A valid 56-byte module with a result block, instruction bytes 027e20020b, commits natively with 8, fuel 2 and fee 64. The browser abstains. No claim of unrestricted imports, loops, memories, host calls, isolation or equivalence at all fuel boundaries.
* **Reader.** [long.py](long.py) uses the separate retained payment build. Native producers replaced validators at 43 and 79. Chromium and WebKit both stopped at 46, resumed to 64, extended to 256 with 577 additional requests, refused rollback, prefix substitution and a valid CID containing the wrong receipt, and matched h5 from a fresh page. Cold reads used 141,915,880 bytes in 770 requests. WebKit took 124.508 s and Chromium 131.903 s on Linux. Maximum block triple was 805,612 bytes. Sampled Pyodide linear memory was 36,306,944 bytes. Process memory, ledger state, seen IDs and the manifest remain separate costs. There is a 1 MiB per-object bound. Process loss requires cold replay. No physical phone or guaranteed resource ceiling.
* **Operator.** [replica.py](replica.py) imports each manifest and its closure into a fresh local Helia store, exits that process, then opens the same store against an empty source. A new client retrieves all raw objects, checks their CIDs, rejects an unknown object and replays the history without keys. This measures stored-proof recovery on one machine. It does not restore signers or prove off-host pin retention.

## Reproduce

Use the [verified installation procedure](../survive/README.md), including the original browser assets, Python 3.12.16, OpenSSL 3.5, Wasmtime 51.0.0, Node 24.24, Playwright and matching browser builds. Enable assertions. From this directory use a fresh temporary directory. The two imported UI and Job sources come from the existing archive implementation. Their hashes are checked at build time.

```sh
top=$(git rev-parse --show-toplevel)
export PYTHONPATH="$top:$PWD/../../../web"
export PYTHONDONTWRITEBYTECODE=1
tmp=$(mktemp -d)
export FLAG="$tmp/archive-input"
mkdir "$FLAG"
for f in operations.py phone.js
do
  git show "33f960ee376c87656663011e9f65968208c7106a:research/genesis_test/join/native/multiuser/flagship/$f" > "$FLAG/$f"
done
cp ../survive/route.mjs "$tmp/"
npm install --prefix "$tmp" --no-audit --no-fund --ignore-scripts --no-save helia@7.2.1 blockstore-fs@4.0.1 datastore-fs@12.0.1 multiformats@14.0.8 ws@8.23.2
export ROUTE="$tmp/route.mjs"
python ../spec.py
python verify.py
python differential.py "$pinned19/trial.json" "$tmp"
python long.py "$retained256" "$tmp"
```

The original 19-block input SHA-256 is `6115a8561e66c17d5b7ca1b108e8a5ca359c2b667cd9044898517288b5723b10`. Extract the retained 256-block tar.xz (SHA-256 `5e42b7c3cd2cfa81bdd6369fd34a75ebe570316a16a2429269b03585be19128e`) into a writable directory. It contains 1,025 verified objects including all prefix manifests. The negative test writes an extra incorrect manifest. A separately generated 256-block control uses `python ../survive/history_fixture.py "$tmp/other" 256` and has unrelated anchors.

To commission a **new disposable laboratory only**, run `python journey.py "$tmp/browser"` or `python journey.py "$tmp/reference" --native-reference`. Never execute these to recover an existing chain. To review a stopped trial run `python prefix.py "$trial"`. Only the last completely indexed prefix is credited. To reconstruct the exact completed rehearsal, use the retained folder and a new, empty destination path.

```sh
python reconcile.py "$trial"
python reuse.py "$trial"
python replica.py "$trial" "$tmp/reopened.json"
python viewer.py "$trial" "$tmp/reader"
python audit_reader.py "$tmp/reader" "$trial"
python verify.py "$trial" "$tmp/reader"
```

The last command requires the recorded build, anchor and observation files. The portable verifier includes only raw public TEST history, code, receipt selectors and file hashes. Compare its SHA256SUMS with the separately pinned digest before trusting the distribution. Serve only the generated reader on an approved static origin. Never serve the operator kit or evidence work directory. A receipt fragment contains a manifest CID and a transaction ID. Changing origin requires the same signed bytes, pinned anchor, fragment and working raw routes. No signing keys are needed.

## Stopped trials

[First eight attempts](evidence/stopped.json) · [open escrow](evidence/unresolved.json) · [keyless prefix replay](evidence/prefixes.json). The first writer confused a renewed claim with a pin acknowledgement. The third attempt passed an unsupported locale argument. Other Chromium renderer exits occurred before h1, or after h1, h7, h14 and h16. Separating seat pages, restricting compilation and combining accounting fixtures did not establish a cure. A WebKit controller exited during replacement after h9 with 40 TEST still escrowed. A shared-interpreter experiment stopped twice at h1. The initial native harness shared dispatch globals and refused setup. Its corrected version uses separate namespaces. The matched Chromium run stopped after replacing the seat at h10, again leaving 40 TEST locked. A new fixture cannot discharge either obligation. The separate raw archive of runs 09, 10, 11, 12 and 14 has SHA-256 c986222234f30e0b6ff5d46cd34f396c927dbd473baf16143aa1e5421f0c7b2c. Restarting the h9 Helia store against an empty import directory recovered 37 objects, 5,562,797 bytes, 9,960 TEST in accounts and 40 TEST escrowed. No root cause for the renderer exits is asserted.

## Field and succession runbook

1. The standing entry owner controls the shared deployment. Delivery coordination uses #184. Obtain the TEST host operator’s written C$0 window, exact outage scope, re-entry procedure and roster privately. A qualified payment-only build can proceed independently. Use its [own preflight](../survive/preflight.py). Never borrow a hash or authorization from a different app.
2. Inventory all physical dependencies, including HTTPS, discovery, relay, witnesses, signing stores, checkpoint renewal, proof writers and replicas. Verify the removal leaves three eligible distinct seats, the required witnesses and usable routes. Check the full window after a separate rehearsal. Record who covers incidents, who takes over and which storage, transfer, request and session quotas are committed.
3. From a Mac save the encrypted backup locally and its passphrase separately. Record the public transaction ID, checkpoint, chain, address, balance, nonce and receipt CID privately. Resolve uncertain submissions by the same ID. Only the authorized operator may take the scoped host offline. A separate observer must confirm its absence.
4. On fresh cellular iPhone Safari, use the same entry, restore and compare the checkpoint and activity. Require an uncached read of every referenced block via a surviving provider, then a new certified payment while the original host remains offline. Measure transfer, wall time, working set and both receipts. No quorum, conflicting records or uncertain custody means stop signing and retain historical verification.
5. Full-shutdown recovery requires separately accepted exclusive custody, durable anti-rollback journals, confirmed fencing of prior signers, independent recovery of trusted pins, replay including outstanding work, and witnessed resumption with a new authorized change. This lab deletes its ephemeral signers. It has no such recovery path. No reset, migration of trial balances, production authority, financial launch or permanent capacity claim.

**Relève.** Conservez les preuves et les décisions séparément des clés. Vérifiez les blocs, les frais, les dépôts et les reçus à partir de l’origine approuvée. Sans quorum ou sans garde exclusive, suspendez la signature. L’ouverture exige des responsables identifiés, une relève indépendante, une capacité mesurée à coût supplémentaire nul et un essai physique autorisé.
