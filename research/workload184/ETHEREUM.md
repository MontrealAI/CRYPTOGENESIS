# Private Ethereum L1 comparator

The diagnostic uses actual Geth execution, Lighthouse consensus and a Lighthouse validator client. One host, one operator, one EL/CL/VC stack, 64 equal-weight TEST BLS validator identities, zero external peers. Signing inputs are fresh for each genesis. All balances are valueless. The validator client uses local encrypted EIP-2335 keystores and slashing protection. Geth uses authenticated Engine API over loopback, with IPC, discovery and external peers disabled. The beacon client binds to loopback with empty bootnodes and no target peers. In a fresh isolated namespace, the only interface should be loopback. There is no public-chain RPC dependency.

The custom Fulu/Osaka genesis uses the mainnet preset with **2 second slots** and 32 slots per epoch. The accelerator changes timing and reduces the processing budget per slot. Its results apply only to this private configuration. The chain and network IDs are 184184. Initial base fee is 1 gwei with a 60,000,000 gas target block limit. Prefunding is 1,000 valueless ETH per participant. The fee and withdrawal destination is separate. This setup exercises no staking deposit, external relay, public mempool, rollup or bridge. The fixture installs the repository's EIP-2935/4788/7002/7251 system contracts. Validator participation comes from the generated genesis. The deposit address is metadata and has no live contract in this fixture.

## Reproduce on Linux x86-64

Use a new directory for each run. Keep the stack and driver in the **same** network namespace. The setup is designed for local data only. Set D to this directory and B to a private scratch directory. Acquire public packages before starting the isolated network. Use Python 3.12 with py-ecc 8.0.0 and cryptography 50.0.0. The gate uses only the standard library.

| Input | SHA-256 of download |
|---|---|
| [Geth 1.17.11](https://gethstore.blob.core.windows.net/builds/geth-linux-amd64-1.17.11-8f1cb155.tar.gz) | 47e139a3c1f5920fe334edc1b0001d373918ab65dbb8a019adc349c6072025ab |
| [Lighthouse 8.3.3](https://github.com/sigp/lighthouse/releases/download/v8.3.3/lighthouse-v8.3.3-x86_64-unknown-linux-gnu.tar.gz) | 951eec412c675e71193541270d15e470f4bd55e6b5d0e8f9f23a4d264b906d6b |
| [eth-beacon-genesis 0.0.10](https://github.com/ethpandaops/eth-beacon-genesis/releases/download/v0.0.10/eth-beacon-genesis_0.0.10_linux_amd64.tar.gz) | ac8a93f090352b3e66190de3ce5d8c67950872cc686ba8be9f75666b700a7b46 |
| [Consensus configuration v1.6.1](https://raw.githubusercontent.com/ethereum/consensus-specs/v1.6.1/configs/mainnet.yaml) | 5b19524c7ce889478f682f77cc15778f3ec6b1f61dbbff404574336495993c95 |

Check the hashes before extraction. Verify the [detached Geth signature](https://gethstore.blob.core.windows.net/builds/geth-linux-amd64-1.17.11-8f1cb155.tar.gz.asc) against the Linux builder fingerprint FDE5A1A044FA13D2F7ADA019A61A13569BA28146 in the repository's qualification/osaka_candidate/geth-linux-builder.asc. Lighthouse and the genesis generator releases were checked against the SHA-256 digests in their official GitHub release metadata. Place the three executables named geth, lighthouse, eth-genesis-state-generator and the file mainnet.yaml in B. Make the binaries executable for the current user. The launcher rechecks every uncompressed binary and both configuration inputs. Upstream metadata is at [Geth](https://github.com/ethereum/go-ethereum/releases/tag/v1.17.11), [Lighthouse](https://github.com/sigp/lighthouse/releases/tag/v8.3.3) and [eth-beacon-genesis](https://github.com/ethpandaops/eth-beacon-genesis/releases/tag/v0.0.10).

Use the driver's public address allocation file as FUND. It maps each 0x-prefixed 20-byte address to a JSON object whose only entry is "balance" with string value "1000000000000000000000". Set RUN to a nonexistent path outside the repository and choose the same four CPUs for both systems. For example, after setting those variables in a private shell, run

```bash
umask 077
export NO_PROXY=localhost,127.0.0.1
taskset -c 4-7 python3 "$D/eth_net.py" "$B" "$FUND" "$RUN" &
launcher=$!
trap 'touch "$RUN/STOP" && wait "$launcher"' EXIT
until test -f "$RUN/pins.json" && curl -fsS http://127.0.0.1:15052/eth/v1/node/syncing >/dev/null
do
    kill -0 "$launcher" || exit 1
    sleep 1
done
taskset -c 4-7 python3 "$D/eth_gate.py" "$RUN" --out "$RUN/gate.json" --timeout 420 || exit 1
```

Continue the driver in that shell before exiting. Do not upload the run directory, secret files, keystores, pending transaction files or raw service logs. Export the public hashes, gate record and post-run readback only after checking the contents. Run measurements after the gate passes. A failed, stale, mismatched or nonfinalizing setup gets no ranking.

## What the gate proves

The reader checks the chain, both client versions, both genesis anchors, consensus parameters, pinned public inputs, entire active public validator roster, peer counts, freshness, head progress and non-optimistic sync. It follows the finalized beacon checkpoint root to its Fulu payload and checks that the block is finalized, with nonzero epoch and height. The EL finalized block and canonical lookup by height must match the payload hash. Receipt root and state root must also agree. Recheck through the measurement window and require checkpoint progression covering each transaction. A verified checkpoint alone gives no credit for a payment or job.

The reader is a separate process querying the same local stack. It does not independently implement Casper FFG, verify a light-client proof, or establish administrative independence. BLS consensus and ECDSA user transactions carry different assumptions from SOVEREIGN's two post-quantum signature families. No claim about equivalent security follows from this experiment.

## Recheck and warm restart

After the driver successfully writes its results, with the stack still running, use the driver's Python environment to capture the independent public readback. Set OUT to the result directory before running these commands.

```bash
python3 "$D/repro_eth.py" "$OUT" --capture "$OUT/readback.json" > "$OUT/verified.json"
python3 "$D/eth_chain.py" "$OUT/eth.json" "$OUT/readback.json" > "$OUT/chain.json"
python3 "$D/repro_eth.py" "$OUT" --offline "$OUT/readback.json" > "$OUT/recheck.json"
cmp "$OUT/verified.json" "$OUT/recheck.json"
```

The standalone chain reader reconstructs every signed EIP-1559 transaction in memory, recovers its sender, recomputes transaction and receipt trie roots, reconciles effective fees and checks the hash-linked Osaka headers between observed checkpoints. It rejects unrelated transactions within this dedicated interval. Observed public signatures for this private TEST chain are included in the capture. An offline transcript verifies consistency relative to the supplied checkpoint anchors. It cannot independently attest to a clock or to Casper finalization. The validator, beacon and driver are under common control.

A separate post-window diagnostic measures a graceful restart on the same host. In the launcher shell, run the following using the launcher's Python environment. This is a single-use procedure. Start a new fixture for another campaign.

```bash
taskset -c 4-7 python3 "$D/eth_recovery.py" "$RUN" "$B" "$OUT/eth.json" "$OUT/recovery.json" &
recovery=$!
until test -s "$OUT/recovery.json"
do
    kill -0 "$recovery" || exit 1
    sleep 1
done
# DRIVER_PY is the Python executable with the transaction and trie packages.
taskset -c 4-7 "$DRIVER_PY" "$D/eth_post.py" "$RUN" "$OUT" || exit 1
touch "$RUN/END-RESTART"
wait "$recovery"
```

The recovery clock begins immediately before the clean stop request, including launcher polling and shutdown. The check requires the same genesis, roster, databases, slashing protection and old finalized hash. It compares the finalized nonces, balances, storage roots and code hashes of the participants and deployed contracts. It reports time to a higher verified head and then a higher finalized checkpoint, with 250 ms polling. The higher checkpoint may cover a block proposed before the stop. This is a continuity check after a clean restart with local state available. It gives no credit for a cold rebuild, abrupt crash, partition, recovery of a new transaction or independently operated sites.

The post-restart observer separately waits until the first observed resumed head is itself finalized. It requires a new proposal timestamp, non-optimistic Fulu status and an uninterrupted, rehashed sequence of empty execution blocks between the pre-stop and later finalized checkpoints. It also compares participant account commitments again. For this last observation only, elapsed wall time runs from the STOP file modification timestamp to the verified finality RPC response. The 250 ms sampling interval, timestamp accuracy and wall clock adjustments limit its precision. The command then rechecks execution ancestry and participant state. Do not submit more transactions during this check.

Run the focused checks from this directory with the driver's Python environment.

```bash
python3 -m unittest eth_gate_test eth_chain_test
```
