# AGIJobManager — native Capacity v7 reproducible TEST

**Research, not production or financial activation.** This is a synthetic native TEST history under common administration.

## Exact public build

The source repository is MontrealAI/AGIJobManager at commit `4d59ede09854e43b7c2928c8e8b2978fd01a3eb2`. The pinned compiler is solc 0.8.37 and the dependency is @openzeppelin/contracts 4.9.6. The supplied npm lockfile preserves package integrity pins. The manifest binds 249 original source units, exact settings, compiler identity and four compiler artifacts. Run the materializer with a checkout of the exact upstream revision and the lockfile-installed dependencies (use npm ci --ignore-scripts --no-audit --no-fund).

```sh
node capacity-agi-materialize.cjs capacity-agi-public-source-manifest.json AGI_CHECKOUT NPM_DIRECTORY NEW_ARTIFACT_DIRECTORY
```

Actual clean public-source rebuild reproduced all four original and port compiler artifacts byte-for-byte. The only AGIJobManager change is explicit constructor-level native domain admission; its 24,477-byte deployed runtime template remains identical before linking. Ethereum mainnet/testnet domain checks are preserved. The unmodified original and an incorrect native-domain constructor were both actually refused, not worked around by spoofing the domain.

Use the previously published OpenZeppelin exact pinned materializer in the parent Capacity research directory to reproduce the two additional OZ compiler artifacts, which are also hash-pinned by the runner. No production keys or signatures are necessary.

## Native trial

Use an isolated exact native runtime at previously qualified source `28dfd9c3105380e664f02aea4174e08075b7a060` (corresponding public installed tree `0dd75ad5` prefix, published draft `bb48e212029ce777af026a820ac0fa921c943238`), with pinned native dependencies and supporting OpenSSL. Run the corrected source from this directory on six exact artifacts:

```sh
python -IB capacity-agi-v7-public-runner.py --artifacts ARTIFACT_DIRECTORY --output NEW_PRIVATE_OUTPUT
python -IB verify-per-height.py NEW_PRIVATE_OUTPUT
```

The first independent exact-28df producer reached H43 with 18 successful CREATEs (8 linked libraries, 6 mock prerequisites, 4 application contracts), 13 successful CALLs, 5 expected reverts, and correct native root and monetary conservation. AGIJobManager consumed 5,638,446 gas, ENSJobPages 3,255,976. Two separate jobs demonstrated completion/settlement and cancellation/refund, unauthorized/duplicate acceptance and duplicate cancellation refused. All five application reserves and the isolated mock settlement-token balance of the manager finished at zero. No real USDC or SOV used.

The bounded recent compute receipt map contains at most 32 entries. The initial enhanced test incorrectly attempted to look up all 36 prior application receipts in that terminal cache, after verifying the terminal history. The original harness failed with a KeyError. This is a history-retrieval distinction, not a deployment or execution error. The corrected test authenticates every original receipt at its certified height while replaying exact signatures, state roots and monetary conservation, without expanding the cache. Raw signed synthetic TEST records are separately preserved and not publicly distributed here.

Distributed capacity measurement, full Ethereum transaction envelope compatibility, physical independent custody, real public onboarding and production qualification remain open. This experiment does not establish the complete AGIJobManager upstream test suite or general economic profitability.

**Independent reproduction and provenance.** The original independent producer used exact 28df (`c18cb1f38c2bb5b947d7d755850079a175f240461529f76118515e8c0147519d` installed wheel). A second fresh H43 producer used the earlier `7d8c4ddc9dfd4700c85c7dd5e571369ad5b65903` installed runtime, despite the runner descriptor naming 28df. Both are distinct TEST histories. The second H43 history was replayed independently by both its producer runtime and the exact 28df installed reader. All 36 receipt proofs reconstructed at their original certified heights; terminal head, all state roots and supply matched; terminal recent map stayed at 32. The runner instructions above require the exact 28df install, not the earlier runtime.
