# Direct Prague factory call · isolated TEST experiment

This directory is opt-in research. It contains a patch for a **separate local clone** of #420. It has no effect on the installed runtime, ordinary v3 rules, a field chain or the public release. Never import a live wallet, origin, access token or endpoint. This fixture has no financial authority.

## What changed

Unchanged Uniswap V2 Factory calls CREATE2 to install 11,293 bytes of Pair runtime. Code deposit alone costs 2,258,600 gas. The ordinary v3 call ceiling is 2,000,000 even though top-level creation allows 8,000,000. A helper that changes the immediate caller cannot substitute for applications that depend on that identity.

The experiment registers a distinct leaf, `eels-prague-call3m-test-v1`, reachable from the exact v3 implementation only in a separately registered disposable origin. The 3,000,000 call limit was chosen for this measured workload. It leaves 497,696 gas above the successful execution. It applies to all calls in that isolated profile. Execution uses the same isolated worker and storage bounds. The signed fee is based on the reserved limit. The new profile binds its routing files and the v3 specification. The source retains the original v3 files byte for byte. Earlier receipts remain tied to their activation interval.

The patch changes consensus routing inside the experimental clone. A normal lab governance quorum, reviewer proof and exact-state transition are required. All identities come from one operator. This is a test of the mechanics. No real Governor approval is implied.

## Reproduce the exact source

Use a trusted local clone containing commit `122573cdf3c5ae655adff2cdb4efba3cd9d3f681`. A shallow copy missing this object cannot supply the base. Set LAB to the absolute path of this directory. Set BASE to the absolute path of that local checkout. Run on Linux x86-64 with CPython 3.12, OpenSSL 3.5, libsodium, libseccomp, Node 24 and Foundry 1.3.1 Anvil. Use a dedicated Python environment. The only potential external reads below are dependency installation. Preload those pinned dependencies for offline use.

```bash
set -euo pipefail
work=$(mktemp -d)
bash "$LAB/prepare.sh" "$BASE" "$work/source"
cd "$work/source"
python3.12 -m venv "$work/python"
source "$work/python/bin/activate"
python -m pip install -r sovereign_compute/prague-requirements.txt
export PYTHONPATH="$PWD"
bash "$LAB/build.sh" > "$work/market-source.json"
python "$LAB/boundary_checks.py"
```

The local clone has no remote after preparation. The script checks both Git trees, applies `profile.patch`, and reconstructs the exact commit using the supplied Git metadata. It refuses an existing destination. Review the patch before running it.

| Identity | Value |
|---|---|
| Base tree | `064057d9e183672c1fe4b24e22ad22495459000e` |
| Patch SHA-256 | `464059f417680095eb4da58ddc9c58fe9f0e2ee4f3ff654f2e0eeb4e4d3c3fb8` |
| Candidate tree | `7d1c9ef3bcd5866d7025e4cba764fdf79311ccf1` |
| Candidate commit | `a697dce09cce5a0539d406af9fe4c4a29bc56248` |
| Anvil SHA-256 | `9c2a7370a788ea175e37f7958f164991c9eae612f6c965dd85d1b5392eef6ac2` |

## Existing trial · replay only

Authenticate the head pin independently. Set ROOT to the absolute path of the supplied public `native` evidence directory. The verifier needs no signing credentials. It reconstructs every seal and transaction and checks both signature families, nonce, payload, native fee debits, inclusion proofs, receipt profiles, unchanged supply, runtime, registry, LP ownership and terminal balances. The optional checkpoint command creates a local temporary TEST witness policy and restores the state at fixture time.

```bash
PIN=d0ab66055f8dfb0d5f18124151dda36fd19e7e885c7c4b447646e893443cc9dc
python "$LAB/run.py" "$ROOT" --pin "$PIN"
for mode in matched nonzero-beneficiary initial; do
    python "$LAB/reference.py" "$ROOT/report.json" --mode "$mode" > "$work/$mode.json"
done
python "$LAB/checkpoint.py" "$ROOT" "$PIN"
```

## New unrelated trial · local TEST only

Only `--fresh` requests new ephemeral fixture identities and a disposable history. The application artifacts were rebuilt from the integrity-locked sources except EntryPoint, which uses the package's pinned artifact. New identities produce different chain and receipt IDs. Store the new digest separately when the run succeeds.

```bash
python "$LAB/run.py" "$work/new" --fresh
sha256sum "$work/new/pin.json"
```

Use the preceding verification commands with ROOT and PIN replaced by the new directory and its separately retained digest. No command sends a native transaction outside the disposable fixture. Anvil is a distinct loopback reference.

## Exact findings and unresolved differences

| Result | Observation |
|---|---|
| v3 height 9 | Direct factory call reverted using 1,972,167 execution gas, charged 2,000,003 TEST atomic units and left the registry empty. |
| Height 10 | Fixture approvals admitted the distinct leaf. No contract source or caller change. |
| Height 11 | Same caller, address and calldata. Direct creation succeeded at 2,502,304 gas. The fee was 3,000,003. Native receipt ID `7ab3c77fbb27711ac68efedb8c6cb7300803c92ba16a4010b6991ea28d14c8f6`. |
| Height 16 | Pair `39afd8f530c8f733400b600762538035e944ddfd`. Minted 9,000 LP units. Swapped 1,000 for 906. Reserves 11,000 and 9,094. Twelve receipts including one revert. All 200,260,000 native units conserved. |
| Anvil comparison | Three runs match ordered logs, statuses, deployed code and final reads. Successful direct execution matches exactly after subtracting 21,800 intrinsic gas from 2,524,104 total. |
| Adverse gas observation | With equal execution budgets the failed v3 call costs 2,500 fewer execution gas on Anvil with zero beneficiary. Changing only Anvil's beneficiary to a nonzero address eliminates this difference. This is consistent with warm beneficiary pricing after unsuccessful creation returns address zero. The original approximate limits gave a 650-gas difference. All three cases remain explicit regression checks. |

The experiment has no support for archived activation records after the transition journal rolls over, migration to other fork branches, full Ethereum transaction semantics, distributed custody or a production fee policy. The larger budget requires its own validator latency and capacity review. Public-chain use remains unqualified.

## Portée en français

Essai facultatif dans une copie locale isolée. L’appel direct échoue sur v3, puis réussit sous un profil TEST distinct après une transition approuvée par les identités temporaires. Le contrat et l’appelant restent identiques. L’écart de 2 500 unités de gaz sur l’échec initial est conservé. La relecture vérifie les frais, les reçus et l’offre totale. Aucune mise en service ni autorisation réelle n’en découle.
