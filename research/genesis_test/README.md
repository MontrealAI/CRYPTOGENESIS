# Send your first TEST payment · Envoyez votre premier paiement TEST

**Private rehearsal complete. Public service closed.** No public wallet URL, validator enrollment, reward, monetary value or conversion into SOV. This is a separate disposable TEST origin. It has no effect on software publication, constitutional adoption, Financial Genesis or any launch gate.

**Essai privé terminé. Service public fermé.** Les unités TEST sont sans valeur et non convertibles en SOV. Aucune récompense et aucune admission de validateurs. Le reçu archivé reste vérifiable hors ligne. Il ne donne accès à aucun réseau public.

## A payment on each side of a governed seat change

**Local, valueless TEST.** Both wallets, four active validator processes, one incoming validator, governors and witnesses ran under one administrator. [Download this separate seven-block history](seat-h7.zip). All rows below belong to that one chain. The [driver](replace_peer.py) uses the installed peer protocol and a test-only launch configuration. It never exposes membership controls to the browser. No general validator enrollment, roster expansion or independent operator claim.

**TEST local sans valeur.** Deux portefeuilles, quatre sièges actifs, un remplaçant et une seule administration. Le validateur sortant a signé le premier paiement et le remplacement. Son successeur a signé le paiement de retour. Après redémarrage, le portefeuille a renvoyé exactement les mêmes octets. Chaque virement et ses frais ont été comptés une fois. La relecture ci-dessous fonctionne sans clé privée. Aucune ouverture publique, rémunération ou conversion en SOV.

| Block | Event | A | B | Fees collected |
| --- | --- | ---: | ---: | ---: |
| 1–3 | Bootstrap and two 100 TEST grants | 100 | 100 | 37 |
| 4 | A sends 7 to B, fee 9. Validators 0, 1 and 3 certify | 84 | 107 | 46 |
| 5 | Governors 0, 1 and 2 approve. Validators 0, 1 and 3 certify replacement of 3 by 4 | 84 | 107 | 46 |
| 6 | B returns 3, fee 9. Validators 0, 1 and 4 certify. Acknowledgment dropped | 87 | 95 | 55 |
| 7 | After restart and identical retry, A sends 2, fee 9 | 76 | 97 | 64 |

The sponsor retains 9,762 and the demo account 1 throughout h3–7. All 10,000 TEST remain accounted for. The browser verified the h4 receipt before replacement. After recovery it verified h4 and h6 again on fresh EN/FR pages. The disconnected spare validator synced to h6 and all four tips matched before shutdown. The old and new receipt packets remained identical. Retry, process interruption and recovery are observations from [the browser exercise](seat_journey.py). The archive proves certified history, duties, transaction identities and effects. It cannot prove physical separation, network failure or current uptime.

### Replay without signing · Relecture sans signature

Use the pinned source in a clean checkout, Python 3.12+, OpenSSL 3.5+ and libsodium. Run from this directory. Compare the ZIP digest, profile pin and transaction IDs independently. The replay authenticates all seven checkpoints at their signed issuance times and executes every block. Expected last line ends with `A=76 B=97 fees=64 supply=10000`.

```bash
sha256sum --check SHA256SUMS
src=$(mktemp -d)
git worktree add --detach "$src/source" f1451c5747db481977bc0b1bf2aac89130108ad7
PYTHONPATH="$src/source" python3 -P -B -S replay.py seat-h7.zip ff996f8a32c4fb0895e0dbe1550b5af57a729a9bc577428a13031ceb6c679b61 9e58b715fab8bb8f404ed15f2d6a1d5f344f631ef1ae665dbeab9a5f949403ce9b6557e1406d39aecd4890edc5a42ac2:0c4cd08a83714b98dbc2724679136de1f63dd21bed508eafa5cea40056ccb42ce7a6f6cf8c56c8bc581010e44258fef1 0cf6cbcef6e6c1eaebc999adfcf3885640bcbdabcfbb90c1936c558881a693c2 --after=d7841de6dd52a3ce70111be77fa14699f8054e28c931451dbded4517f6602f76
```

| Pin | Value |
| --- | --- |
| Chain ID | `5740db287789d9f29fb81eab85e5211f9528ca1364433dee55aa5a0ac477e95b74c1bacc73fd91933bf4041c794f8bcf:baa149fb592cda9ee30c0bcc183c5dc3f25cacc42985ce062f48ac5feadb76cbd181afbb904840f4bc23f9950d17cd55` |
| First block | `eeebc6695c985f6efab99703dbef95f3553b8221b330ad63acd95b8247cf60bcdc51f8f1ccc84c9220f5bc4ea27a0741:cf0da1db898aa48f153d207ee58f5df73a0817c694f995fec8e026185d09db83a6ff025cc52e1e2ca8e92fe194e3357b` |
| Handover h5 | `48150a2e297848f3fd67f74ba2bc3b03abac0940eb612a2ecfbf2dad839665fd93ddc07936384c5a5382794d11698c21:9ee3e9e50b40391ebbfcf6e31658c92364d9d7a5b00f5b147bec7b08ac365ee35542157c5834cddf99072fd5083d2b3c` |
| Terminal h7 | `c01f7177e74845d5702b3f48932095fc5c0fe6d375cc635c58db70a58a3dba6d9d40d26e3256fd1e8e7a73e4dac253a9:3a94d0ab77587d5f689c7296d3db934fdca6d4faec3a10f409defe0ab12a61b900484fdd55f0a93db434214a1d0d99ac` |
| Terminal state root | `e83d2b6ff53df929bd15982547be723ee760cfad5acae2e8da4ce39b658466641e69354c87491346a9fd9aac7fc578c3:f33a150f2a1bdbf19c4ad09d8f1b7e626a67d755707962e8c224c7be57a6b0de32e498171fbb48243055250baf657e43` |
| Terminal witness file SHA-256 | `a6c6a98def6b4125e78b5d06c4d06686d6044b2f79d964456ad411a3af644cb2` |
| ZIP SHA-256 | `ff996f8a32c4fb0895e0dbe1550b5af57a729a9bc577428a13031ceb6c679b61` |
| Browser JS SHA-256 | `71dff94019453fa4b383821e88b7f8b483b8ae8c312879f8a1dc438c13589be6` |
| Gateway SHA-256 | `5cadff61f602bdee3c72ddb1b5fa8cf180c2c20aa58d12b09480b1d2f0b28b99` |

### Browser verification boundary

The wallet requests `/bodies/{height}/{count}?certified=1` on the existing read route. Missing certificates, missing pages, an invalid witness head, unexpected epochs or unsupported operations fail closed. The legacy body-only response remains available without the query. Each account view and receipt rechecks the chain of certified parents from genesis, the pinned first block and any prior session head. The current private browser bound is 64 blocks and four per page. The browser verifies both signature families for three of four current validators, three of four distinct governors and both entrant keys. A replacement takes effect at the next block. Previously used identities and authority keys stay reserved in this strict profile. The browser checks transaction inclusion and account proofs. Native replay additionally executes all ledger rules and checks accounting.

### Reproduce the browser observations

After the preparation below, use a separate development Python with Playwright and Chromium. Supply `--chromium /path/to/chromium` if necessary. The first command generates a new disposable history and prints its own pins. The second uses synthetic, newly signed fixtures to isolate membership checks, with no live peers. The ordinary launcher has no replacement control. The driver exercises a stopped and reopened local signer store, not production certificate rotation or multi-site custody.

```bash
python3 seat_journey.py "$build/env/bin/python" "$build/app.js" "$lab/seats" "$lab/seats.zip"
PYTHONPATH="$src/source" python3 -PB test_membership.py "$build/app.js"
```

The browser test refuses nine missing or altered evidence cases. The isolated test requires a valid control and rejects two governors, validators substituted for governors, wrong possession, one missing signature family, a stale nonce, reused keys, early incoming votes and late retired votes. Test origins are distinct and never combined.

## Check the original payment

The [six-block catch-up test](#catch-up-and-renewal) below is a separate history. The original five-block ZIP is byte-for-byte unchanged. Its [original adapter and instructions](https://github.com/MontrealAI/CRYPTOGENESIS/tree/318b360402a519446fd1804a0a52c94b3b836207/research/genesis_test) remain available.

The [archive](payment-h5.zip) contains the network profile, five certified blocks, witness checkpoints at heights 1, 4 and 5 and the browser receipt for height 4. The ZIP has no role state or wallet secrets. Use Linux, Python 3.12+, OpenSSL CLI 3.5+ and libsodium. Work in this directory. Compare [SHA256SUMS](SHA256SUMS) with the separate pins in #188.

To verify without the Actions download, obtain a clean copy of the [pinned source](https://github.com/MontrealAI/CRYPTOGENESIS/tree/f1451c5747db481977bc0b1bf2aac89130108ad7) in a separate directory. With a Git clone containing that commit, run the following commands.

```bash
sha256sum -c SHA256SUMS
src=$(mktemp -d)
git worktree add --detach "$src/source" f1451c5747db481977bc0b1bf2aac89130108ad7
export PYTHONPATH="$src/source"
python3 -P -B -S replay.py payment-h5.zip 8b5ca94f2b1c21a18024d5e7cc876bf4f5c3ce58fd5b96ed15ffc2aee26e8a62 30fc76d332c361432fcb79c47bdf61672b79bfc9af5f95aa8ee5548137dd697b61c9ef2de9de1d5bf1ae8af2bf7114e4:61d42bba8e52e510923f961730b892d348e0aa72a218dad3d1bb149d214965e1ba7f2680bb6b9f79a15988129d34146c 8e2abf23a91129df3ed1f65f31e0d62bf100d0f3a3c81999972dff4c79877e79
unset PYTHONPATH
```

For an installed replay after preparation below, use the same arguments with `"$build/env/bin/python" -IB` in place of `python3 -P -B -S`. Neither replay needs a server, a wallet, network access or a signer. PASS ends with `A=87 B=95 fees=55 supply=10000`. Certificate verification is historical at signed issuance times. There is no current availability or third-party witness claim.

| Height | One history | A | B | Cumulative fees |
| --- | --- | ---: | ---: | ---: |
| 1 | Sponsor sends 1 TEST to demo account | — | — | 9 |
| 2 | First sponsored account, duplicate request | 100 | — | 23 |
| 3 | Second sponsored account | 100 | 100 | 37 |
| 4 | A sends 7 to B, fee 9, lost acknowledgment, same bytes retried after restart | 84 | 107 | 46 |
| 5 | B sends 3 to A, fee 9 | 87 | 95 | 55 |

The [verifier](replay.py) disables key generation and signing, authenticates the witness policy and three checkpoints, commits each block, matches the browser proof, checks all five transaction identities for uniqueness and verifies account balances, nonces and supply. The remaining balances at height 5 are 9,762 sponsor, 1 demo recipient and 55 treasury. Replays refused a wrong ZIP digest, missing first checkpoint, swapped checkpoint, empty receipt certificate, wrong profile pin, wrong transaction ID and a changed amount, including repacked inputs with recomputed outer hashes where relevant.

| Reference | Exact value |
| --- | --- |
| TEST chain and genesis digest | `677d2d3b82477fbe1c56bd744205523a348922ae329fbbb622a267f686b3ecca9a9fe915c8d66824481eeb3725d579db:fc93eea1cbd89c4f5c106e5503e8c2db6b414bc1620adcf13907b4906884bd7131d6eb89f5b0044ef387ce7db7c543b9` |
| Profile pin including witness policy | `30fc76d332c361432fcb79c47bdf61672b79bfc9af5f95aa8ee5548137dd697b61c9ef2de9de1d5bf1ae8af2bf7114e4:61d42bba8e52e510923f961730b892d348e0aa72a218dad3d1bb149d214965e1ba7f2680bb6b9f79a15988129d34146c` |
| First certified block | `5e537561be74b0806d8116236852089354295c7a331872d90892e6341955ce950539ee747467fdae9aa37cfd3ff78b4a:54d666ad036f5b35a1fd48af49ecdc3eb1140a9138792439c5d432401b80f6ce8057b6534981f8aca4ef96ab732cbaa3` |
| Payment ID | `8e2abf23a91129df3ed1f65f31e0d62bf100d0f3a3c81999972dff4c79877e79` |
| Certified payment block | `3a0110f26aab682259999fcb26e28d965847aa0a54ed18791c10f02d1caaab06c9f71a98cfef6d71a422ce90aed84d7d:cf8afea1585ec0ec8f9c413634241eaff9b9ce5cac445a8aeaa9e05f33055765d147fd6c7d84e304f188bf320f907b81` |
| Return ID | `fdda7587b34446638a4077ac13c002c382169fbc0cbd70795e183f58501b0f14` |
| Final block | `ab02ed97d17e5fb4653a4e769fd57ed0a0e699b9da38c5e30acbc6cdf2f502b6798ad064787d687514c84f3dd19328d9:000c3454919e7091d174533406b8d8132087cd98cd3d7b57e653bf771479beaefa194ce7ee4fc557c8e1057fd6bef083` |
| Terminal state root | `90d4248ab32d17e5cec1cedc1852b0750c8673fe11d088cb17758dc7b08603dd5e95f8291690349b153a9b176b18ef09:7061e2ee6d92b59d0bad0869116ca5f99a9206109ad8a84df25645bf261950b0a8d8b1a325de570f69bc3e8be4027dcb` |
| ZIP SHA-256, 765442 bytes | `8b5ca94f2b1c21a18024d5e7cc876bf4f5c3ce58fd5b96ed15ffc2aee26e8a62` |

## Build a new private session

The [unsigned candidate](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/49353825547/artifacts/16789633410) and [prior installed acceptance](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7709283210) are inputs. The two earlier archives were created with earlier adapters. [PR #195 at merge](https://github.com/MontrealAI/CRYPTOGENESIS/tree/16b083992aa5f9bfd5c8b5949bad96aadb51f4a1/research/genesis_test) retains their verifier and build instructions. Use the original downloaded ZIP. Repacking changes its digest. Actions downloads may require GitHub access.

| Input or output | SHA-256 |
| --- | --- |
| Candidate ZIP | `bd169d00519f657dc831eba16ab9d5940a71ce0870384da8d0dd956c41141550` |
| Source tar | `8ca330ab6f0f75ecac92ff8732cec425d553c14743d4acb48e81f06599c66239` |
| Unchanged 3.3.3 wheel | `ddc362a25a0e2c180ce6591ddffa03506b5bedab456c450f81e862fdd58aaaff` |
| Updated browser adapter bundle | `71dff94019453fa4b383821e88b7f8b483b8ae8c312879f8a1dc438c13589be6` |

The service uses the wheel's wallet, sponsored enrollment journal, durable transaction pool, native peer relay and four standard validator processes with mutual TLS. The browser entry point bundles unchanged wallet modules from that source with a new interface. The candidate's standalone wallet HTML and standalone Linux executable were not used as the service. No changes to the candidate itself. The new service, page, build, tests and replay are pinned in the manifest.

Exercised on Linux x86-64 with Python 3.12.16, OpenSSL 3.5.10, wasmtime 51.0.0, Node 24.24.0 and esbuild 0.28.2. This host differs from the producer's Python 3.14.10. Use a fresh private directory outside any repository. Preparation needs unzip, tar, venv, npm and access to the locked dependencies or a local cache.

```bash
umask 077
lab=$(mktemp -d)
build="$lab/build"
bash prepare.sh /absolute/path/to/unsigned.zip "$build"
"$build/env/bin/python" -IB service.py "$lab/volume" "$build/app.js" --init
```

Keep the profile pin printed after READY separately. Each init requires a new directory and produces a new chain. With a private browser profile that trusts only this session's test certificate for loopback, open `https://127.0.0.1:8443/index.html` or `/fr.html`. Compare the profile pin in the footer before use. No remote scripts, accounts, extensions or downloads are required by the visitor.

1. Create a wallet and keep the private TEST recovery code offline. Use disposable browser profiles only. Never enter a real wallet phrase. Open another profile and repeat.
2. Get 100 TEST in each. Paste the second funded address into the first wallet, check the destination, amount and fee, then sign and send. The default address is the demo recipient.
3. Copy the receipt link into a fresh profile. The browser checks the network profile, payment inclusion, three-of-four dual-family validator approvals and the two-of-three witnessed checkpoint at issuance. It derives the four seats at each height from the pinned genesis and certified replacements. It also requires a fresh signed head and checks the intervening block hashes back to the pinned first block. Use the offline replay for ledger execution.
4. On a lost acknowledgment, retry the identical request. The browser stores a pending signed request under the chain and account in local storage. It never persists the recovery code there. Recovery in a fresh profile restores keys and balance only. If a request remains uncertain, reconcile the original ID before another payment. A stale quote or exhausted budget can require operator review.

En français, créez deux portefeuilles dans deux profils distincts. Notez chaque code TEST hors ligne. Obtenez 100 TEST dans chacun. Collez l’adresse du second dans le premier et vérifiez les frais avant de signer. Ouvrez le lien du reçu dans un profil vierge. En cas de doute, réessayez la même demande. Le navigateur vérifie les signatures et l’inclusion. La commande ci-dessus vérifie tout le registre archivé.

## Exercise the private package

Use a separate Playwright environment (tested with 1.62.0 and Chromium 158.0.8127.0). Stop the service before using this command. Use an unused local port and new paths. The harness accepts the self-signed loopback certificate only in its disposable test contexts. Pass `--chromium /absolute/path` for a local Chromium binary.

```bash
python3 journey.py "$build/env/bin/python" "$build/app.js" "$lab/trial" "$lab/trial.zip"
sha256sum "$lab/trial.zip"
```

Run replay.py against the new ZIP using its new SHA-256, printed PIN and TX. Do not substitute this run's history for the archived one. The browser test uses English desktop and French touch emulation, opens each receipt in the other layout, duplicates funding and transfer requests, pauses two child validators, drops the queued payment response, verifies pending status, returns quorum, restarts the whole service after certification, recovers the sender and retries byte-for-byte. It also checks fresh-profile recovery, a missing proof, an invalid certificate and an inconsistent checkpoint. A preliminary run found a race between publication of a witness file and a certified pool row. The final relay reconciles only on its witnessed head. No false finality was observed.

## Catch-up and renewal

[Review 4923940819](https://github.com/MontrealAI/CRYPTOGENESIS/pull/195#discussion_r4923940819) identified a missing receipt when the gateway advanced by more than one height. The fix retains a separate signed checkpoint for every observed height, including intermediate blocks, before reconciling the pool. A single verified replay collects the commitments for the batch. A restart checks saved checkpoints against the certified blocks and fills gaps from verified history. No receipt is pruned during the lifetime of this disposable volume. Preserve exported archives separately after retirement.

**Live check.** The receipt JSON keeps its original issuance-time witness, transaction and validator certificate. A browser also needs a two-of-three witnessed head valid against its own clock. It authenticates pages of up to four certified blocks from the pinned first block through that head, checking heights, chain, parent commitments and the target block. An expired, missing or inconsistent live head cannot certify a wallet result. The browser hides an expired result and rechecks changes to the receipt fragment. This small-volume check costs more as history grows. The session stops new intake at height 64.

**Renewal.** The gateway refreshes the live checkpoint when 60 seconds or less remain, or when a new height arrives. Following downtime the previous signed evidence is authenticated at its recorded verification time solely as a lower bound for replay. The gateway verifies the peer history and retained anchor, authenticates new witness signatures and advances protected state before serving. Never set the system clock or extend an existing signature. Mismatched history, invalid signatures, missing protected state and clock rollback must stop recovery. The simulated clock volume used by the test is disposable.

A separate test on a stopped copy of a fresh five-block run removed the height 4 receipt checkpoint. Restore reconstructed it with the same block and validator certificate. A newly signed replacement can have a new issuance time. Normal restart preserves existing valid receipt bytes. A simulated refresh 59 seconds before expiry renewed the same head. Clock rollback and changes to either origin were refused. The live head, browser receipt and continuous chain of parent hashes are all required. In an initial expiry test, fragment-only navigation did not fetch a new result. The updated browser explicitly checks fragment changes, and the rerun exercised this path.

**Fresh reproduction.** After preparation, run the following in the Playwright environment. Add `--chromium` with a local browser path if necessary.

```bash
python3 journey.py "$build/env/bin/python" "$build/app.js" "$lab/gap" "$lab/gap.zip" --catchup --port 8543 --preview-port 8544
sha256sum "$lab/gap.zip"
```

The optional preview uses a different loopback HTTPS origin for the four static files under the Pages project subpath. Only the configured frontend origin can submit browser POST requests. The static listener exposes no wallet API and the gateway serves no page in this mode. This exercises the split locally. It does not deploy to Pages. The local deployment record pins the wheel provenance, service bytes, rendered assets, origins, profile, chain and initial checkpoint. Retain its hash separately. Use identical ports and binaries for restarts. An older volume without those pins requires separate qualification.

**Recorded result.** Two browser-signed payments were queued at height 3. The test-only [driver](catchup.py) withheld gateway observations while it delivered those exact envelopes in sequence to the real four-validator cohort. It did not author blocks or alter validator decisions. Both responses were deliberately lost. One refresh observed the jump from 3 to 5. Both original byte strings were retried after service restart and retained their identities. The restored network then certified a new transfer at height 6.

| Block | Transfer | A | B | Total fees |
| --- | --- | ---: | ---: | ---: |
| 3 | Both grants complete | 100 | 100 | 37 |
| 4 | A sends B 7, fee 9 | 84 | 107 | 46 |
| 5 | B sends A 3, fee 9 | 87 | 95 | 55 |
| 6 | A sends B 2, fee 9 | 76 | 97 | 64 |

A separate gateway restart advanced the **test clock** by 3,700 seconds. The browser test used a matching clock with 10 seconds of margin. The old live head failed. The renewed head matched height 6 and all five wallet receipts reopened. This measures expiry behavior through a controlled clock, without claiming an hour of uptime. The [ZIP](catchup-h6.zip) includes the six original checkpoints, deployment record, certified history, intermediate receipt and explicitly labeled simulated renewal. The public data proves the ledger effects and signed commitments. Seven repacked or mispinned cases refused a swapped or missing height 4 checkpoint, stale or absent renewal, altered payment amount, wrong profile and wrong transaction ID. Retry timing, browser behavior and restart are observations from the test harness.

Verify the archived result with the installed runtime. For source-only replay use `PYTHONPATH="$src/source" python3 -P -B -S` as above.

```bash
"$build/env/bin/python" -IB replay.py --catchup catchup-h6.zip 41e1bb74b82f51f8721d82b4b63976f736d1b41de153be01b0021c3395c5e8c1 5dee36a57155807b77fbdcc6d3f371761e96259e0e8337624c72828f301f11aa2ee2702c57e0074ea224d63a1ca0d379:031d7823cf4a3f2bf7559fcff9344003e0bf7674b8dc36195aeeb5c08ed3e9e50cadeb2511362772874c711dc3191d19 33bc3d91aa0633d7130df2633662d3dd690cd2c34fae03e430c81e6126e0ff40
```

Expect `A=76 B=97 fees=64 supply=10000`. For a fresh trial substitute its ZIP path, measured SHA-256, printed PIN and first payment TX. The two archives must never be combined.

- Chain ID `01b34155c2157d17621a022a79c482fc1608246c9396c63e5cd5163acca4b6afc1aacdbe4c31804fccdc0c18c0291318:7f8b8b4782fa05d9086646c9db2e6d59080212b38bae61c69c3bbcac5f10c45f95461496d7c1816087841eefad80ceb8`
- First block `088c4a0cff6360001f1c6dd93cfba0ca60aad8c2514dd91f5546cc3368b71fc3b4a1f339ecfcbd62751634cf33fd28b2:68e31514924f675fcdad57fd1e3c6cbb1231191ce8fa03b4203ac2c25293fb2b7c3cc8d12ff57ae90eb47b8ce48eabb1`
- Payment block `b2f3297fbb132a54fe26362d6f2564c0b1ff6f13bd4697cbb7733fd6f9e3f2851e6a53f02cc7240350ecc4736722d37a:546102afb6e2d967e6a50d653f39703c4543425bc6da71b5bf2f632916e9b10edbc4863056646d949b53cfe5da6dd06d`
- Final tip `49d774fcb0e1cb16c920b1293a513331d4679b39a5dec3e79ed7150cb0befe1fd38a8cb1720c0d6e7e79bcb363c01752:e56c8f7c1d871bfe5c77bfdc5419cd6d4b8c0ede9069f4aa80a89ddabe443575ea0cb9f97abab57594cb30cff27f2d69`
- Terminal state root `7e2dc7c85d8b2e3219ecf4b4808c2ff06903834c67ecc07aa64c03c2431d91586794691d1a0e72483c9c904bb4769322:98b13b3ca3f69b6ca579c5be3e3776d14cabaa0de1f6c6bcb84122438de1bad201fd19c883021602f1b0dafaeb862ca0`

**Essai de rattrapage.** Le relais est passé du bloc 3 au bloc 5 en une seule lecture. Les deux paiements ont conservé leur reçu et leurs frais uniques après redémarrage. Le bloc 6 confirme la poursuite sur le même historique. Après une avance simulée de 3 700 secondes, le navigateur a refusé l’attestation périmée puis vérifié les cinq reçus avec l’attestation renouvelée. Le test sur téléphone physique et sur réseau externe reste à faire.

## Operator limits and recovery

- **Status** · Local only, operator stopped after testing. One controller, no independent custody. The HTTP gateway serializes requests. It accepts at most 180 requests per rolling minute on each listener for GET and POST and 128 KiB per POST. CORS preflights have no application-level quota. One grant per derived account, 16 maximum, 100 TEST plus 14 sponsor fee each. New intake ends at height 64. These limits do not provide public abuse resistance.
- **Recovery** · Stop with SIGTERM or Ctrl+C and wait for all peers to exit. Keep one private, access-controlled cold backup of the complete volume, including journals, peer stores, keys, witness floor and relay pool. Never run two copies. Restore only the latest known consistent volume under the same owner. For the default single origin restart with `"$build/env/bin/python" -IB service.py "$lab/volume" "$build/app.js" --pin "$pin"` using the separately retained pin. Check the known receipt, height, balances and tip before intake. A stopped copy passed local TLS readback of both pages and returned the original receipt and identical history. Wrong pin refused.
- **Incident or reset** · Stop intake on inconsistent history, compromised TEST material, unresolved payment identity or exhausted resources. Preserve evidence, post a sanitized status in #184 and reconcile offline. Live checkpoints expire after one hour. Session certificates last two days. Use the authenticated recovery procedure above. Missing trust or failed renewal stops service. Never silently initialize over a volume. Announce any approved reset as a separate TEST origin and preserve verifiable receipts. No TEST carryover to SOV. This run did not exercise an upgrade.
- **Before public use** · Do not forward this fixture or expose a workstation. The infrastructure owner and Deployment Authority must approve a dedicated C$0 HTTPS runtime, limits on CPU, memory, disk and egress, retention and a named duty owner. That owner covers uptime, budget cutoff, backup, recovery, incident response and public status. Separate peer and faucet custody, isolate ingress, provide trusted TLS, publish independent pins and status, qualify the resulting exact adapter, then repeat on external desktop and physical mobile networks. Public links on the homepage and Continuity Proof await that evidence and publication authorization. Archived Continuity Proof and this separate experiment remain distinct.

## Private Linux handoff

[Operator runbook](STAGING.md) · [offline kit builder](pack_linux.py) · [cold restart test](test_operator_kit.py)

The operator ZIP packages the original unsigned TEST wheel, pinned wasmtime wheel, revised adapter, browser bundle, public evidence, notices and loopback-only commands. It contains no initialized volume. Keep the ZIP and hash privately after downloading. It is a staging artifact, with no release tag, public service or founding authority.

To reproduce it, use the prepared directory above. From this directory run the following in a clean checkout on Linux x86-64.

```bash
"$build/env/bin/python" -IB -m pip download --only-binary=:all: --no-deps --require-hashes -r "$build/runtime.txt" -d "$build"
python3 -IB pack_linux.py "$build" "$lab/SOVEREIGN-TEST-linux-x86_64.zip"
python3 -IB test_operator_kit.py "$lab/SOVEREIGN-TEST-linux-x86_64.zip"
```

Expected inner ZIP SHA-256 `6f0fdba3ff683c817842c696167b7d357305c1f15eeff98283455a630c170840`. Check this before unpacking. The smoke test initializes a separate disposable volume, checks TLS, static assets, signed head and replay, refuses a live backup, stops all peers, restores a cold copy and verifies the same tip. It also refuses an incorrect backup digest and an unexpected restored tip. The five-, six- and seven-block archives are separate from the smoke test. The PR #195 staging artifact remains pinned to its original build.
