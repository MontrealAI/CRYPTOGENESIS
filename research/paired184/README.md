# One funded TEST Job on three layouts

These are development controls on the same Debian host with nine logical CPUs, one administrator and one site. Each used fresh keys, a fresh chain, the same 25 identities by role, a 17-vote threshold, both signature families, 64 s idle, a single 20 TEST Job due at zero, 64 s of offers and the same 300 s maximum drain. The order was one stack, original integrated peers, then five stacks. Each reached h5 with one settlement, no escrow, 25 verified performers, 380 duties and 260 inclusions. [Exact clocks, components, tips and digests](results.json).

| Stacks × roles | Signer processes | Due to final (s) | Backlog at cutoff → after drain | Producer CPU (s) | Process block output (bytes) |
|---|---:|---:|---:|---:|---:|
|1 × 25|1|13.514|0 → 0|11.703|44,728,320|
|25 × 1|25 integrated|121.415|1 → 0|870.693|3,302,834,176|
|5 × 5|25|5.167|0 → 0|29.664|45,293,568|

One run per layout cannot establish a performance ranking. These CPU and block I/O deltas cover the driver and waited children from setup through local tape capture, including idle, service and drain. They exclude the separate verifier. Counters use Linux getrusage, converting block units at 512 bytes. They do not measure SSD wear. All timestamps and resource counters rely on the local operator. The full peer uses live admission and peer polling. The split stacks project a fixed intent schedule at setup and use local IPC. Signs of lower CPU use include these changes along with the number of replicas. No matching Ethereum, whole-host peak RAM, network, repeat-order or physical resilience claim follows. [The Ubuntu procedure](../ubuntu184/u4/MEASURED.md) meters those comparisons independently.

## Verify the keyless tapes

Use this checkout with the pinned engine, provider and isolated Python from the Ubuntu procedure. No worker, wallet or private journal is needed. The ZIP includes the original and augmented control outboxes. The reader compares the two and validates every additional signed duty against its parent.

```bash
"$PYTHON" -IB readback.py /path/to/Measured184-Jobs-TEST.zip
```

The 34,964,384-byte ZIP SHA-256 is `2c1a272b75c0bd31dafcb5d969d153eb7fc438e917c1535d427900d784789324`. Expect canonical replay SHA-256 `3caf767392506f33d46c1e26393dfd7887fe8da80f83ecbdf748edcb963fb362`.

The development-only controls.py records the producer sequence for review. Keep its work directories and logs private. Do not run this on the physical benchmark host. Dotty uses the single measured launch. The installed application, physical source manifest and schedules remain pinned at 14a49594a2b3d42625e7db0cdfe250c9bc48009c.

## Quorum supplement · separate adapter check

The [supplemental launch](../ubuntu184/u4/MEASURED.md#supplement-for-the-original-ubuntu-series-already-underway) was exercised through its split adapter at `e7b44cf148120de5757f3244db35119e2cc94fa3` on Debian. The host controller and private Ubuntu credentials were excluded. The reader uses the same adapter, engine and provider. Use the checked environment above with the original public archive.

```sh
"$PYTHON" -IB research/paired184/verify_quorum.py Measured184-Quorum-TEST.zip
```

Compare with [quorum.json](quorum.json). A fresh chain with five stacks and 25 signer processes lost two stacks before h3. The verifier checks the exact refusal, process replacements, reconnection and subsequent certificates. All 25 performed duties. Observed 608 actions including 416 in certificates. The chain held at h2 and recovered in 1.180496633 s. It reached h8 with a payment, one Job settled, one refund and zero terminal escrow. No Ubuntu, throughput or independent-site credit. The first local print helper requested the one-node field after successful replay. It raised a KeyError. The published verifier checks the two-node available set and reproduced the same archive without rerunning the arm. Old drills still require their own build.
