# COMMITTEE Ω — one-million-record counted registry qualification

This is an actual synthetic-data computation, **not one million enrolled or live validators**. The reference fixture uses one million distinct native record slots, representing 100,000 synthetic operator labels, including deliberate concentrated ownership labels. The eligibility population and sampled committee are separate.

The bulk builder uses canonical sorted key splits to reproduce the existing native counted Patricia tree. At 10,000 and 100,000 records both roots exactly match the prior independently built incremental roots. At one million, no incremental run is claimed: a separate iterative hashing reconstruction verifies the global root, every inner group root and the outer group root, without using the persistent-tree branch constructor. Three actual compact proof selections and native rank verifications then succeeded, each with exactly one synthetic operator label per seat.

| Registry records | Operator labels | Build seconds | Total verification seconds |
|---:|---:|---:|---:|
|10,000|1,000|3.068|6.101|
|100,000|10,000|23.676|42.546|
|1,000,000|100,000|207.285|386.999|

Timings are single measured local runs, not a latency benchmark or field performance guarantee. At one million records:

| Seats | Ordinary identity proof bytes | Compact group proof bytes | Raw group proof bytes | Unique selected operator labels |
|---:|---:|---:|---:|---:|
|20|106,429|138,511|235,100|20|
|64|339,041|445,436|755,698|64|
|128|676,664|899,248|1,523,650|128|

The native codec rejects the raw 128-seat group proof's structure. The compact encoding round-tripped through the existing codec and retained native rank verification. It did not alter protocol limits. This is a proof component, **not a full block or certificate qualification**; native dual-PQ certificates and wire size remain separate. It does not establish independent operator ownership, resistance to fraudulent labels, unbiased selection, throughput, or a live population. This scale experiment is distinct from the existing native 29-block common-administration signed history.

Reproduction: from the matching source checkout, run the bulk script alongside the group-counted committee module using the existing native registry and codec. The 10k/100k incremental result JSONs are required for those two exact comparisons. The third argument is not needed; use `python bulk_group_registry.py 1000000 100000` for the largest fixture.

No real SOV issuance, financial activation, frozen R3.18 modification, or changes to any prior certified chain. All 163 operational cases HOLD, W28 5 PASS/6 HOLD. C$0 actual incremental spending.
