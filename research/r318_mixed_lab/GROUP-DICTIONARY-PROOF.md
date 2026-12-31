# COMMITTEE Ω — exact shared-sibling dictionary proof optimization

The existing native counted verifier and commitments are unchanged. Repeated path siblings are dictionary-coded once per complete proof envelope, using the full count and both exact digests (no truncation). A sorted unique dictionary, deterministic fixed-width indices, original path bits, canonical Base64 and full original records reconstruct each previously authenticated proof. The first single-string design was refused by the existing codec string-size bound. The corrected canonical chunk size is derived directly from that bound; no limit is weakened. Unused, reordered/duplicate or malformed dictionary data, alternate chunking, mutated rank, stale epoch, invalid index and omitted/reordered group are refused.

Actual registry roots at 10k, 100k and one million synthetic identity slots match their previous independently reconstructed roots. Each 20/64/128 selection round-trips every original global/group/inner rank path and passes the original native counted verification. A separate parser, using independent struct decoding and independent rank reconstruction, verifies the exact earlier proofs; 636 selected records, 1,908 paths in total, and 90 adverse envelope tests.

| Synthetic records | Seats | Earlier packed bytes | Shared dictionary bytes | Savings |
|---:|---:|---:|---:|---:|
|10,000|20|102,695|86,103|16.16%|
|10,000|64|334,035|250,923|24.88%|
|10,000|128|660,600|462,603|29.97%|
|100,000|20|121,509|105,413|13.25%|
|100,000|64|389,388|309,544|20.50%|
|100,000|128|781,400|580,427|25.72%|
|1,000,000|20|138,511|123,987|10.49%|
|1,000,000|64|445,436|362,496|18.62%|
|1,000,000|128|899,248|703,007|21.82%|

The one-million-record 128-seat proof falls from 899,248 to 703,007 bytes (21.82% less) without changing the selected ranks, underlying membership evidence or native cryptographic commitments. The improvement is not a guaranteed lower bound for every population or selection. This is an independently checked lossless transport component and does not itself establish a complete native block/certificate fit, deployed throughput, actual independent operators or production consent. The actual separate signed 20-seat native experiment uses the earlier admitted research codec and is not conflated with this component.

Reproduce for each original fixture via `python packed_group_multiproof.py 1000000 100000` and the independent verifier `python verify_packed_group_multiproof.py 1000000 100000` (use the corresponding previous bulk root JSON and save the first result to DICTIONARY-GROUP-1000000.json). The failed initial source remains preserved for traceability. W28 5 PASS/6 HOLD, all 163 operational cases HOLD, no protected history changed, C$0.
