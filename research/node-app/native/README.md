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
