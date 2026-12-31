# COMMITTEE Ω — bounded native seal framing (research component)

The authenticated 20-seat H37 round-zero seal from the previously verified local
TEST campaign contains 1,201,320 canonical bytes. The current codec limits a
single encoded object to 2,097,152 bytes (2 MiB). The native signature text
lengths are 4,412 (ML-DSA-65) and 22,784 (SLH-DSA-SHA2-128f).

An encoding-only projection held the genuine H37 block body, proof structure,
signature value lengths and canonical representation constant while substituting
synthetic validator identifiers and quorum sizes. These are **not signed larger
certificates or a security proof**. The complete round-zero shape for 32 seats
(q=22) is 1,855,104 bytes; adding one prior-prevote proof gives 2,454,666 bytes,
even before timeout packets. For 36 seats (q=25), the round-zero shape alone is
2,100,282 bytes, rejected by the unchanged codec. For 49 seats (q=33) it is
2,754,090 bytes. Actual payloads and identifiers vary; this is a concrete
transport constraint, not a cap on eligible population or an optimal committee
size.

The proposed *research-only* frame carrier separates a native seal into seven
named canonical components plus each timeout proof. A strictly ordered
content-addressed manifest fixes each component's byte length and SHA-256.
Each component uses the unchanged native codec; timeout count uses the inherited
round bound. The manifest is deliberately untrusted: signature and state
authority remain with the unchanged native `verify_seal` function. A transport
adapter is responsible for enforcing the declared read bound before calling the
receiver.

Two distinct previously certified 20-peer local TEST histories (H37 and H38 in
each) independently reproduced all four complete seal bytes and native states.
Sixty-six malformed, missing/reordered/duplicate/oversized, digest, length, and
fully rehashed semantic mutations were refused, including wrong parent anchor,
wrong phase, native subquorum, altered signature, unreferenced prior proof and
cross-height substitution. No key, quorum, native block or constitutional
constraint was changed.

This demonstrates a lossless bounded **component** and does not demonstrate an
authenticated oversized seal, a segmented live wire protocol, larger
view-change liveness, or independent field operation. In particular, native
block size and per-component codec bounds still apply. Future work needs
actual authenticated large-round fragments, a read-bounded network transport,
atomic durable installation/recovery, independent administration and adversarial
multi-round qualification before integration. R3.18 remains frozen; all 163
full operational cases HOLD. C$0 incremental expenditure.

Reproduction (from the existing private signed TEST fixture directories, not
synthetic generated certificates):

```sh
python committee_envelope_projection.py <actual-20-peer-H37-seal.json>
python verify_committee_seal_frames.py <actual-20-peer-v4-history> <actual-20-peer-threshold-history>
```
