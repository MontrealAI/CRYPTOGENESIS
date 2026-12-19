# Native receiver check · Engineering TEST only

The static preview and this separate check have different capabilities. This check requires the exact [unsigned u1 engineering ZIP](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/join1-node-offline-test-u1) and its documented isolated runtime. Its digest pins bytes for this experiment. It provides no publisher authentication. Use a dedicated unprivileged account on a disposable machine with networking disabled after provisioning. No credentials or existing installation are needed.

Run from the repository root, with `U1` pointing to the ZIP and `RUN` pointing to a new directory in private scratch.

```sh
python -I -B research/node-app/transport/source_off.py "$RUN"
python -I -B research/node-app/native/replay.py "$U1" \
  "$RUN/direct/history.json.xz" "$RUN/relay-a/history.json.xz" "$RUN/relay-b/history.json.xz"
```

Only reader code and dependencies are extracted from u1. Each receiver supplies its own #215 bytes. The test reconstructs 46 CID objects under independent digest pins, tests both witness signature families against deliberate corruption, and starts a new signer-free native verifier for each pass. The first pass populates a private Helia store. After the process exits, the test removes staging, restarts from that store alone, forbids source reads and looks up the original block 7 receipt through its historical manifest. Both passes require native certification and settlement replay, a complete audit, stale advance refusal and refusal of a damaged object.

Only successful runs emit one JSON record per input. The 7,249,097 bytes count unique public proof payloads, excluding filesystem overhead. This validates the **received copies** after loopback transfer. The serving harness itself checks a frozen digest before serving. It has no native admission service, peer discovery or remotely accessible transport. The check establishes neither a field delivery nor live consensus.

## Round trip through both cold mirrors

Run `python -I -B research/node-app/native/roundtrip.py "$U1" "$RUN"` using a **new** trial directory and the pinned runtime. The publisher closes before the first serving replay. For each serving role the test builds a new verified Helia store, discards its staging and both temporary archive files, and reopens the store with no read fallback. It follows verified CIDs to reconstruct the public profile and all 11 rows. With the independent pins and target it must reproduce the exact original compressed digest. Only that reconstructed archive is eligible for loopback delivery. The receipt is checked again on all six received histories, including the direct receiver before the role swap. Forwarders transfer bytes, never authority. The repository fixture remains on disk as a reproducible input. This lab tests code paths on one machine and does not simulate physical isolation.
