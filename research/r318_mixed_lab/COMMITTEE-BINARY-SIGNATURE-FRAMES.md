# COMMITTEE Ω — lossless signature transport component

Existing native dual-signature wire fields contain canonical base64 text of
3,309 and 17,088 raw bytes respectively. The existing native seal and all
signed messages remain unchanged. This research-only carrier extracts only
exact measured dual-family signature bundles, places their raw bytes in
deterministically bounded binary parts, and binds the original canonical
seal by length and SHA-256. The ordered skeleton, marker sequence, byte
lengths, canonical base64 round-trip and digest must all agree. Reconstruction
must still pass the original native codec and unchanged verify_seal verifier.

Three genuine native peer round-zero seals independently reproduced exactly:

| Actual local committee | Original native seal | Carrier manifest + binary | Reduction |
|---:|---:|---:|---:|
| 20 (H37) | 1,201,320 B | 901,919 B | 24.92% |
| 20 (H38) | 1,201,305 B | 901,904 B | 24.92% |
| 32 (H49) | 1,855,124 B | 1,392,278 B | 24.95% |

All three reconstructed seals independently passed existing native semantic
and cryptographic verification with exact original states. Forty-two malformed
or fully rehashed malicious mutations (manifest structure, size, digest,
sequence, native parent/phase/subquorum/signature) were refused. No signature
is omitted or aggregated cryptographically; the reduction removes transport
text expansion only.

The component has **not** admitted an oversized native canonical seal, changed
the deployed wire protocol, or qualified larger view changes. Actual transport
adapters must enforce read bounds before accepting raw parts. The existing
native codec, native certificate thresholds, and all 163 HOLD dispositions
remain intact. C$0.
