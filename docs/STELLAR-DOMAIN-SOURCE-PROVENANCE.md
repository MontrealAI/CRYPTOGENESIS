# Replaying historical domain escrow on a successor

[Français](STELLAR-DOMAIN-SOURCE-PROVENANCE-FR.md)

An installed successor wheel replayed the original five native blocks, both signed domain journals and the seven source-provenance refusal cases. It recovered the original payment of 17 test units, authorized return of 5 and held allocation of 11 plus its 2-unit fee reserve. Its historical receipt matched every field of the original published receipt except elapsed time. The same installed wheel produced and verified another valueless ceremony with fresh keys, a different genesis and the same economic outcomes. [Measured receipts and source profiles](evidence/stellar-domain-replay-succession/)

The original producer committed the SHA-256 of each of its 15 declared source files to its trace. The verifier authenticates this historical inventory against the digest computed independently from the producer’s Git tree. It checks the installed copies separately against one of the two reviewed dependency inventories below. The successor changed `qualification/native_account_expansion.py`. Its digest is appropriate for running the reviewed successor, while the original trace still requires the earlier digest. The three external pins continue to select the native head, domain authorities and execution trace. A fresh ceremony from another revision requires the files recorded by that producer to equal the installed copies. [Verifier](../qualification/stellar_domain_reader.py) · [Original domain experiment](STELLAR-DOMAIN-ESCROW.md)

| Role | Git commit | Git tree | SHA-256 of the 15-file inventory |
| --- | --- | --- | --- |
| Original producer | `ae5d545bee21252937edf42cbe92ed00aa8cbf03` | `25d724418f567c8d04a40cc17127dcaacc446cb0` | `b61c69ef7fea75dc53bd20d1ce94cb1241827b0fc7cb18803a313eab64f9d2a4` |
| Reviewed successor dependencies | `fa59052194132d47290bc587a0adcbc917cdd053` | `62742f0a92e91cc908da748f7f780e02de157e11` | `ff7b99de4eca9a84a473f16d981aef43b21ce18a2c1a3230c48b17d0ec6cb7ec` |

Run these commands in a clone containing both commit objects to derive each profile using Python’s standard library and Git. The helper reads the file names and contents from the selected commit. A cold reader can subsequently verify the signed archive offline using its installed wheel and separately selected pins. [Source extractor](../scripts/stellar_domain_source_profile.py)

```sh
profiles=docs/evidence/stellar-domain-replay-succession
python scripts/stellar_domain_source_profile.py ae5d545bee21252937edf42cbe92ed00aa8cbf03 | cmp - "$profiles/producer.json"
python scripts/stellar_domain_source_profile.py fa59052194132d47290bc587a0adcbc917cdd053 | cmp - "$profiles/successor.json"
(cd "$profiles" && sha256sum -c manifest.sha256)
```

The installed-wheel controls substituted the original and successor revisions in both directions, supplied an unrelated revision, substituted the successor’s source inventory for the historical one, removed a declared file, and altered an installed file before reading both histories. Both altered source inventories received newly computed trace pins. All seven commands exited with status 2. After restoration of the original bytes, both ceremonies verified again with Git explicitly unavailable. The two enrolled inventories cover the 15 historically declared files. The tests also exercise native cryptography and ledger behavior. A change to another dependency requires separate behavioral qualification. [Seven refusals and cold results](evidence/stellar-domain-replay-succession/replay-succession.json) · [Regression tests](../tests/test_stellar_domain_escrow.py)

## RC.7 wallet and native reader

At `a270e0efe74395dc0d72cb21dad51d5497c24758`, the installed wheel incorporated the sponsor-bound Job lookup from `d12f9ffedb1acfdc59e33e2746a8d6073e5773c5`. The original producer still commits its 15 files. The executing reader now also authenticates eight files used by the wallet, Jobs, CLI and native state proofs. The original, earlier successor and updated 23-file profiles are retained. The new profile is `71e73afc74a0d77458f8653d3417bf9b785178bbe0c33005f2b89e14d677d914`. A separate check compared all 455 installed project Python modules and 82 other package files to their exact Git blobs. The full package inventory had SHA-256 `59f26453e07598cc8ef4bbf4b0bad8317b21766c06f7b473464ac4be2096bb23`. [Complete inventories and qualification](evidence/stellar-native-sdk-replay/)

That wheel reproduced the original five-block domain receipt and the five original checkpoints from the 49,152-account study. It separately generated and cold-replayed fresh domain and 63-account histories. Nine domain tests and 13 Frontier Capture tests passed, including wallet and native CLI inspection. On the 32,776-account archive at height 4,719, the wallet verified sponsor-2’s settled 17-unit Job and sponsor-3’s refunded 5-unit Job. Both had zero escrow. Each membership proof occupied 50,795 bytes. Recovery authenticated 4,519 snapshot objects, three terminal validator votes and the committed 80,502,104-unit state. A changed SDK failed the historical reader and the exact current package check. Restoring the genuine preceding SDK allowed its enrolled historical reader profile, while the exact current package check rejected that substitution. [Historical wallet records](evidence/stellar-native-sdk-replay/recovered-wallet-jobs.json) · [Adverse controls](evidence/stellar-native-sdk-replay/combined-adverse.json)

Run the small installed-wheel gate in an unused directory outside the checkout. The second command streams the separately supplied 32,776-account archive and its terminal native snapshot. It uses the external head from this repository. [Gate](../scripts/stellar_state_wave_ci.sh) · [Wallet reader](../scripts/stellar_recovered_wallet_jobs.py)

```sh
trial=$(mktemp -d)
bash scripts/stellar_state_wave_ci.sh "$PWD" "$(git rev-parse HEAD)" "$trial/ci" small
"$trial/ci/environment/bin/python" -I scripts/stellar_recovered_wallet_jobs.py \
  SOVEREIGN_OMEGA_32776_Account_Funded_History.zip \
  --sha256 e1521fdc1b14d5e0a706a8cfe82d2217098eb7f8420ecb68c9c2d43e4b91ab13 \
  --head docs/evidence/stellar-native-sdk-replay/recovered-wallet-head.json \
  --libcrypto /lib/x86_64-linux-gnu/libcrypto.so.3
```
