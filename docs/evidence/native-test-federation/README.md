# SOVEREIGN Ω native TEST monetary federation

Candidate source `23c2c67f46b194d37a485714a98477c45ab13d12` and tree `3264026c67224027ac291e868ecc0b0c323835a6`. [PR #140](https://github.com/MontrealAI/CRYPTOGENESIS/pull/140).

Each completed campaign uses one pinned allocation tree and its own valueless 1,000,000 TEST fixture. Read `qualification/receipt.json` for exact pins, outcomes, timings, test conditions and limitations. `SHA256SUMS` covers every other member. The files in `evidence/` are public geneses, checkpoint pins and full certified proof components. The archive excludes signer keys, peer stores, wallets and transport credentials.

Use Python 3.12 and OpenSSL 3.5+ with the pinned Wasmtime dependency specified in the candidate's reproduction document. Use a clean checkout of the source reported for each campaign. Extract the archive and check its manifest with `sha256sum -c SHA256SUMS`. Take the campaign's `public_pin` from the independently published receipt and verify the full histories.

```sh
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/absolute/path/to/libcrypto.so.3
python -B -m qualification.native_federation_campaign replay /absolute/extracted/campaigns/final-12-adaptive/evidence \
  --pin '<pin from the published receipt>' --libcrypto "$CRYPTOGENESIS_BUNDLED_LIBCRYPTO"
```

Reproduction, safety assumptions, and the original phase definitions are in [the exact implementation guide](https://github.com/MontrealAI/CRYPTOGENESIS/blob/23c2c67f46b194d37a485714a98477c45ab13d12/docs/SOVEREIGN-TEST-FEDERATION.md). The archive preserves failure prefixes along with successful readback. The completed campaigns are on one host and have a fixed topology.
