# SOVEREIGN Ω · Verify a TEST receipt / Vérifier un reçu TEST

**[Open the bilingual archive](https://sovereign-receipts.montrealai.chatgpt.site) · [Job escrow](https://sovereign-receipts.montrealai.chatgpt.site/#jobs) · [Earlier trial](https://sovereign-receipts.montrealai.chatgpt.site/#prior)**

Read-only. No account, wallet, key, relay, authorization link or running signer needed. Select a block to share its receipt. The first load retrieves the browser runtime and one full history. The address fragment identifies the history root and transaction. The verifier takes authority from the compiled catalog, never from that fragment. Keep the same fragment when changing mirrors.

**Archives en lecture seule.** Sélectionnez un bloc pour copier le lien du reçu. La vérification se fait dans le navigateur sans clé. Les quatre historiques sont distincts. Chaque reçu prouve une opération passée. Aucun solde actuel, accès au réseau ou mandat en direct. Les TEST sont sans valeur.

## One chain · two Jobs

[Open the rehearsal](https://sovereign-receipts.montrealai.chatgpt.site/#continuity). This is the 21-block prefix of the [24-block private browser history](../flagship/README.md). Reproduce the last three blocks, including guest execution, using the private audit tools. The verifier replays the original certified inputs and recomputes the work reports before displaying the receipts.

| Select | What the history shows |
|---|---|
| [Block 3](https://sovereign-receipts.montrealai.chatgpt.site/#receipt/bafkreigw5z5ed77mau7wnssqbvdvk476tfok6ckfen2d4ytddqa2oz5vna/bb82c9bbca938c063ceebdf70fa79d75a51c400238149a45ea5307a71bd7a289) | Payment of 7, fee of 9, debit of 16. The address later funds both Jobs. |
| Blocks 8–13 | 40 held through a validator replacement and Commerce activation. |
| [Block 14](https://sovereign-receipts.montrealai.chatgpt.site/#receipt/bafkreigw5z5ed77mau7wnssqbvdvk476tfok6ckfen2d4ytddqa2oz5vna/009201aa1b597013911975a4d52604298e0f04566942ce6c95630598bc015738) | 40 less a 3 fee. The report covers six blocks. |
| [Block 21](https://sovereign-receipts.montrealai.chatgpt.site/#receipt/bafkreigw5z5ed77mau7wnssqbvdvk476tfok6ckfen2d4ytddqa2oz5vna/fce6e5730d394e91e7f21028c0d90b7291b347529d356a8c21a94c9f8d5accfa) | Another worker receives 5 less a 3 fee. The second report covers 16 blocks including the later replacement. |

The reports reconcile grants, visitor payments and fees. They do not establish economic value. See [capability register and ownership gaps](../flagship/CAPABILITIES.md).

**Une chaîne, deux mandats.** Au bloc 3, vérifiez le paiement. Au bloc 11, les 40 TEST demeurent en dépôt. Aux blocs 14 et 21, vérifiez les versements et le rapprochement des comptes. Le navigateur recalcule les deux rapports. Aucun paiement en direct.

## Three separate control histories


- Payments and Earlier trial reproduce separate, temporary 7 and 8 block signed TEST histories. The page fetches every selected archive block by raw CID, verifies SHA-256, both signature families, witness succession and native settlement packets, then checks the complete native replay digest before display. A known prefix CID resolves only for an included transaction. The page replays the retained full history and shares its full root.
- Job escrow uses a third history, the exact native 11-block control from proofs.zip. Follow the payment at 1, staged admission at 2, funding and delivery at 3–4, replacement at 5, Commerce at 6, review and acceptance at 7–8, payout at 9, second replacement at 10 and payment at 11. The proof root here is a new content-addressed encoding of unchanged certified inputs. The worker reconstructs native settlement digests. There were no separate receipt files in that control. Fixture roles shared a controller.
- The archived Jobs needed no guest Wasm. The disposable reader retains runtime constants and refuses guest operations. It cannot propose or vote. It compares complete replay rows, account maps, state and settlement commitments, limits, fees and, for the 11-block control, nine unsigned simulation results with the pinned native reference. This does not test general Wasmtime parity or prove that limit enforcement matches for arbitrary workloads.
- A site can replace its own software. Authenticate this commit and compare STATIC-SHA256SUMS independently through [#188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188). A local JSON export is a report only. The static site is an archive mirror, with no off-host IPFS or uptime claim.

## Restore or move the archive

Use Python 3.12 on a clean machine. Obtain restore.py from the authenticated commit. The destination must be new. The first argument can also be a local archive directory. An incomplete restore must never be served.

```sh
python3 -B restore.py https://sovereign-receipts.montrealai.chatgpt.site 45b73885bd65653a29dee5fa5ee3694ad9db17f9ed0bebb81c12a0178b33b7a3 restored
cmp STATIC-SHA256SUMS restored/SHA256SUMS
(cd restored && sha256sum -c SHA256SUMS)
python3 -m http.server --bind 127.0.0.1 --directory restored 8000
```

Open the local root in a new browser profile. Replay all four histories and compare the catalog, transaction IDs and final state roots. For a new mirror, serve this exact folder over HTTPS including extensionless blocks, JS, Wasm and package files. No redirects, transformations or server execution of Python. Retain the old origin or forward the path with its fragment. Test old links from a clean profile before cutover. Stop serving a mismatched copy and restore from an independently checked copy. A mirror move gives no authority to resume signing.

## Reproduce from source

Follow the parent [native instructions](../../README.md) to restore the pinned web assets and run-ref. Use Python 3.12, OpenSSL 3.5, Wasmtime 51.0.0. From the native directory run

```sh
export PYTHONPATH="$PWD/run-ref:$PWD/web:$PWD/multiuser"
(cd multiuser && sha256sum -c SHA256SUMS)
python3 -B multiuser/verify.py
python3 -B multiuser/archive/build.py /tmp/join-static
cmp multiuser/archive/STATIC-SHA256SUMS /tmp/join-static/SHA256SUMS
cmp multiuser/archive/catalog.json /tmp/join-static/catalog.json
node multiuser/archive/test_links.mjs /tmp/join-static
```

Only the static output belongs on a public host. Keep the private validator laboratory, backups, journals, service configuration and operator routes offline. No live chain is selected by this catalog.
