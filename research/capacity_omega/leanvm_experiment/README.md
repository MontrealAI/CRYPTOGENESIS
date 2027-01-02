# leanVM — independent upstream functionality trial

**Experimental upstream signature-aggregation functionality PASS; native SOV proof binding and production quantum soundness HOLD.** Exact official [leanVM bindings v0.28.0](https://github.com/leanEthereum/leanVM/tree/6f978eeb398c1d540ea2c36b9c1f3140469c1efb), protocol 26. The exact Linux CPython 3.12 x86-64 wheel, 6,485,725 bytes, SHA-256 757a9d988439471162b01d4a1c73f72286335ff3938d4ceae858556aa3452d7e, was independently matched to PyPI. Install in a disposable directory from the authenticated wheel only, no dependencies, in an isolated environment. Sources [probe.py](probe.py) and [scaling.py](scaling.py) use public deterministic TEST seeds; each key signs only its unique test message once for its leaf. No real custody keys, transactions or production action.

| Upstream leanXMSS + leanSPHINCS pairs | Raw upstream signatures (B) | Proof only (B) | Proof + explicit key/message claims (B) |
|----:|----:|----:|----:|
| 1 | 9,036 | 275,152 | 275,312 |
| 8 | 72,288 | 274,880 | 276,160 |
| 32 | 289,152 | 296,392 | 301,512 |
| 128 | 1,156,608 | 315,200 | 335,680 |

The first small experiment rejected eight invalid proof/signature/claim controls. Each larger cohort independently verified in a fresh process without private keys and refused two missing-claim cases. At 128, proof only is approximately 72.75% smaller, and proof plus claims 70.98% smaller than the **same upstream raw signature input**. Single elapsed measurements, warm-path and local hardware only, not p95 or guaranteed throughput. See full [aggregate results](result.json). The rate was log-inverse-rate 1; no security-level equivalence is inferred per-rate.

Native SOVEREIGN still uses FIPS ML-DSA-65 + SLH-DSA-SHA2-128f raw signatures (20,397 bytes/seat; q3 validators + q2 witnesses 101,985 B before overhead), and already qualified separate binary/paged certificate transport in [#49](https://github.com/MontrealAI/CRYPTOGENESIS/pull/49). **Do not compare unlike schemes as equivalent security.** Upstream leanSPHINCS and leanXMSS are not these native FIPS algorithms. [Official formal limitations](https://github.com/leanEthereum/leanVM/blob/6f978eeb398c1d540ea2c36b9c1f3140469c1efb/formal/LIMITATIONS.md) describe classical query-dependent soundness, assumed recursive composition, unproved equality of Rust and formal code, and exclusions for signature security and aggregation wrappers. [Open leaf-index claim issue](https://github.com/leanEthereum/leanVM/issues/787) remains material for binding exact native signatory duty and avoiding unsafe key-state assumptions; claim (key,message) is not a general duty/leaf-index statement. Native signatures and verifier remain mandatory. No proof-only acceptance, adoption or launch requirement introduced.
