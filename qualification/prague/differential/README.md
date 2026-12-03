# Reproduce the public execution comparisons

The campaign has 17 Prague messages. Six official EIP-2537 cases exercise BLS12-381 G1 addition through CALLCODE, DELEGATECALL and STATICCALL with two different inputs. Eleven cases exercise Solidity escrow and a Vyper variance recorder, including contract creation, two rejected calls, balance movement, logs and state after rejection. Every message runs in the native isolated Prague provider and a separately implemented EthereumJS VM. The runner checks complete returned contract records, changed native balances, gas, logs, address, status and return bytes. The BLS cases also check the published contract storage.

The native protocol supplies its own account aliases, outer signatures, fees and finality. Comparing bare message execution covers the inputs above. A separate command checks the original Ethereum transaction envelopes and Ethereum state roots. The suite covers a narrow set of public cases and makes no finding about general Ethereum RPC, wire, wallet or full fork compatibility.

## Run the comparisons

Use a checkout with its reviewed Prague extra on CPython 3.12/Linux and Node.js 24. The packaged projections allow offline execution once dependencies have been installed. From the project root run:

```sh
ref=qualification/prague/differential
npm ci --ignore-scripts --no-fund --prefix "$ref"
python -m qualification.prague.differential.run "$ref" > prague-comparison.json
python -m unittest -v tests.test_public_execution
```

The native test authorizes independent Wasm and EVM implementation descriptors, then deploys a compiled C/Wasm calculator and Vyper/EVM recorder under distinct code commitments. Both evaluate the same bounded example with book count 5, observed count 9 and scale 4, producing 16. A signed transaction records the variance and deposits seven valueless fixture units into the Wasm contract. A second transaction stages a further deposit, starts the Wasm leg first, then fails the Vyper predicate. The ledger reverts both applications' state, preserves the first deposit and charges the signed fee. This test uses small nonnegative integers whose subtraction and multiplication fit both contracts' arithmetic.

The universal campaign has a second comparison that replays its signed history to a separately retained checkpoint. Every distinct non-static Prague message in that history goes through EthereumJS. The report commits the inputs and both outputs and records all matched and unmatched effects before the command reports its exit status.

```sh
python -m qualification.prague.differential.certified runs/universal-compute \
  --head /path/to/retained-head.json --npm-installation qualification/prague/differential \
  > certified-prague-comparison.json
```

## Check the official fixtures

The projection is derived from the **v4.5.0 release**, asset `fixtures_develop.tar.gz`, member `fixtures/state_tests/prague/eip2537_bls_12_381_precompiles/bls12_g1add/call_types.json`. The original is distributed by the Ethereum Community under the [MIT licence](LICENSE-EEST.txt). The archive and member SHA-256 digests are pinned in the reproduction script. Only the fields needed for the selected execution comparisons appear in the projection.

```sh
curl -fL -o fixtures_develop.tar.gz \
  https://github.com/ethereum/execution-spec-tests/releases/download/v4.5.0/fixtures_develop.tar.gz
python -m qualification.prague.differential.verify_published fixtures_develop.tar.gz
```

To verify the six original full Ethereum post-state roots, supply an independent EELS `ethereum-spec-evm` installation with its `statetest` command. That tool receives the exact fixture bytes from the checked archive. The command fails if any vector fails or any root or case identity differs.

```sh
python -m qualification.prague.differential.verify_published fixtures_develop.tar.gz \
  --state-test /path/to/ethereum-spec-evm
```

[Official release](https://github.com/ethereum/execution-spec-tests/releases/tag/v4.5.0) · [Upstream test source](https://github.com/ethereum/execution-spec-tests/blob/v4.5.0/tests/prague/eip2537_bls_12_381_precompiles/test_bls12_g1add.py) · [EIP-2537](https://eips.ethereum.org/EIPS/eip-2537)

### Verify the sparse Prague profile

Use the same fixture archive, pinned Python dependencies and npm installation. The successor campaign pins nine member digests and verifies 45 original state roots, covering the call variants for all seven EIP-2537 precompiles. It compares 56 message outcomes with the legacy adapter and EthereumJS, including projected storage, gas, logs, return bytes and balance changes. The report lists each comparison and retains any disagreement. Original state roots exercise Ethereum's standalone envelope rules. Native execution uses the projected message scope and native authorization.

```sh
python -m qualification.prague.differential.sparse fixtures_develop.tar.gz \
  qualification/prague/differential --state-test "$(command -v ethereum-spec-evm)" \
  > prague-sparse.json
```

## Rebuild application artifacts

The samples ship with compiled bytes, ABI or native entry points and compiler recipes. Vyper 0.4.3, Solidity 0.8.30 and Zig 0.15.2 are build tools only. Each compiler command can be run separately.

```sh
python -m sovereign_compute.wasm_tool --compiler /path/to/zig qualification/prague/variance.c /tmp/variance.wasm
cmp /tmp/variance.wasm qualification/prague/variance.wasm
python -m qualification.prague.build_vyper /path/to/vyper /tmp/variance-vyper.json
cmp /tmp/variance-vyper.json qualification/prague/variance-vyper.json
node qualification/prague/build.cjs /path/to/solc-0.8.30/node_modules
git diff --exit-code -- qualification/prague/contracts.json
```
