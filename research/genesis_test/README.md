# Send your first TEST payment · Envoyez votre premier paiement TEST

**Private rehearsal complete. Public service closed.** No public wallet URL, validator enrollment, reward, monetary value or conversion into SOV. This is a separate disposable TEST origin. It has no effect on software publication, constitutional adoption, Financial Genesis or any launch gate.

**Essai privé terminé. Service public fermé.** Les unités TEST sont sans valeur et non convertibles en SOV. Aucune récompense et aucune admission de validateurs. Le reçu archivé reste vérifiable hors ligne. Il ne donne accès à aucun réseau public.

## Check the payment first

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

The [unsigned candidate](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/49353825547/artifacts/16789633410) and [prior installed acceptance](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7709283210) are inputs. The history above was created here. Use the original downloaded ZIP. Repacking changes its digest. Actions downloads may require GitHub access.

| Input or output | SHA-256 |
| --- | --- |
| Candidate ZIP | `bd169d00519f657dc831eba16ab9d5940a71ce0870384da8d0dd956c41141550` |
| Source tar | `8ca330ab6f0f75ecac92ff8732cec425d553c14743d4acb48e81f06599c66239` |
| Unchanged 3.3.3 wheel | `ddc362a25a0e2c180ce6591ddffa03506b5bedab456c450f81e862fdd58aaaff` |
| New browser adapter bundle | `4e749e62f33342a5ec7f106696abcccd35cc029aab48e6e441e34c123cb0f919` |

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
3. Copy the receipt link into a fresh profile. The browser checks the network profile, payment inclusion, three-of-four dual-family validator approvals and the two-of-three witnessed checkpoint at issuance. The browser assumes the fixed validator roster of this fixture. Use the offline replay for ledger execution.
4. On a lost acknowledgment, retry the identical request. The browser stores a pending signed request under the chain and account in local storage. It never persists the recovery code there. Recovery in a fresh profile restores keys and balance only. If a request remains uncertain, reconcile the original ID before another payment. A stale quote or exhausted budget can require operator review.

En français, créez deux portefeuilles dans deux profils distincts. Notez chaque code TEST hors ligne. Obtenez 100 TEST dans chacun. Collez l’adresse du second dans le premier et vérifiez les frais avant de signer. Ouvrez le lien du reçu dans un profil vierge. En cas de doute, réessayez la même demande. Le navigateur vérifie les signatures et l’inclusion. La commande ci-dessus vérifie tout le registre archivé.

## Exercise the private package

Use a separate Playwright environment (tested with 1.62.0 and Chromium 158.0.8127.0). Stop the service before using this command. Use an unused local port and new paths. The harness accepts the self-signed loopback certificate only in its disposable test contexts. Pass `--chromium /absolute/path` for a local Chromium binary.

```bash
python3 journey.py "$build/env/bin/python" "$build/app.js" "$lab/trial" "$lab/trial.zip"
sha256sum "$lab/trial.zip"
```

Run replay.py against the new ZIP using its new SHA-256, printed PIN and TX. Do not substitute this run's history for the archived one. The browser test uses English desktop and French touch emulation, opens each receipt in the other layout, duplicates funding and transfer requests, pauses two child validators, drops the queued payment response, verifies pending status, returns quorum, restarts the whole service after certification, recovers the sender and retries byte-for-byte. It also checks fresh-profile recovery, a missing proof, an invalid certificate and an inconsistent checkpoint. A preliminary run found a race between publication of a witness file and a certified pool row. The final relay reconciles only on its witnessed head. No false finality was observed.

## Operator limits and recovery

- **Status** · Local only, operator stopped after testing. One controller, no independent custody. The HTTP gateway serializes requests. It accepts at most 180 requests per rolling minute globally and 128 KiB per POST. One grant per derived account, 16 maximum, 100 TEST plus 14 sponsor fee each. New intake ends at height 64. These limits do not provide public abuse resistance.
- **Recovery** · Stop with SIGTERM or Ctrl+C and wait for all peers to exit. Keep one private, access-controlled cold backup of the complete volume, including journals, peer stores, keys, witness floor and relay pool. Never run two copies. Restore only the latest known consistent volume under the same owner. Within the checkpoint lifetime restart with `"$build/env/bin/python" -IB service.py "$lab/volume" "$build/app.js" --pin "$pin"` using the separately retained pin. Check the known receipt, height, balances and tip before intake. A stopped copy passed local TLS readback of both pages and returned the original receipt and identical history. Wrong pin refused.
- **Incident or reset** · Stop intake on inconsistent history, compromised TEST material, unresolved payment identity or exhausted resources. Preserve evidence, post a sanitized status in #184 and reconcile offline. A checkpoint expires after one hour without renewal. Session certificates last two days. Fail closed on expired or missing trust. Never silently initialize over a volume. Announce any approved reset as a separate TEST origin and preserve verifiable receipts. No TEST carryover to SOV. This run did not exercise an upgrade.
- **Before public use** · Do not forward this fixture or expose a workstation. The infrastructure owner and Deployment Authority must approve a dedicated C$0 HTTPS runtime, limits on CPU, memory, disk and egress, retention and a named duty owner. That owner covers uptime, budget cutoff, backup, recovery, incident response and public status. Separate peer and faucet custody, isolate ingress, provide trusted TLS, publish independent pins and status, qualify the resulting exact adapter, then repeat on external desktop and physical mobile networks. Public links on the homepage and Continuity Proof await that evidence and publication authorization. Archived Continuity Proof and this separate experiment remain distinct.
