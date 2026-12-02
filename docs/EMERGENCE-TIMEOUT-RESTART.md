# Governed timeout recovery

The round marker and the authenticated timeout quorum that advanced it now commit in the same SQLite transaction. A returning peer rechecks the exact saved packets against its parent, roster, epoch and prepared routes. The peer relays those packets for independent verification. The producer stays within the packet count and byte limit checked by the [quorum and wire review](EMERGENCE-GOVERNED-QUORUM.md).

A journal written by earlier code can reopen at its saved round. It can backfill a missing earlier proof after receiving the full distinct, authenticated quorum. The journal keeps its saved position if those votes remain unavailable. Publication of a later seal requires the preceding timeout evidence.

The offline test used real ML-DSA-65 and SLH-DSA-SHA2-128f credentials for the ordinary route and SQIsign with SLH-DSA for the prepared route after modeling ML-DSA key unavailability. The four- and seven-validator fixtures recovered and relayed three and five signed packets, respectively. Each legacy control started with zero saved packets and reopened a second time with the complete proof after receiving the relay. The measured relay payloads were 77,756 and 132,346 bytes. This exercise tests journal and signed-evidence recovery, with phase signing and membership held fixed. [Raw result](../evidence/emergence-governed-timeout-retention.json)

The repaired peer source was `22bb4651d18ea6ab4a74df66468a9edcb76fa363`, based on `94ff2ec31a16cc9af5d733616aac167d6a5d1f5b`. The retained report SHA-256 is `95b77da8a32d953b32291a3c5f91258140f2ca79c1f5107486a8b310b96b380f`.

```sh
python -m unittest tests.test_peer_timeout_retention tests.test_unified_round_policy -v
python -m qualification.governed_timeout_gate --sqisign-archive "$SQISIGN_ARCHIVE" \
  --output runs/emergence-governed-timeout-retention.json
```

Use the [pinned SQIsign source and toolchain](SOVEREIGN-SQISIGN.md). Pass `--cmake-root` to select a trusted standalone CMake installation. The unit controls additionally check transaction interruption, incomplete quorums, and distinct epoch rejection.
