# Independent signature interoperability

The qualification probe pairs the chain's OpenSSL default-provider backend with Cloudflare CIRCL v1.6.3. It exercises the pure ML-DSA-65 and SLH-DSA-SHA2-128f profiles using canonical DER `SubjectPublicKeyInfo`, the ledger's transaction transcript, and the `CRYPTOGENESIS-v1` signature context. Each implementation generated disposable keys and signed independently. Both implementations accepted the other's signatures and rejected an altered message, an altered signature, and a different signature context for each profile.

The archive probe uses the ordinary native verifier to replay an archive against an expected chain ID and terminal digest. CIRCL also verifies each applicable validator signature using the pre-block public key and the actual finality transcript. The four-validator archive verified 12 signatures per profile over three blocks. The seven-validator archive verified 21 signatures per profile over three blocks. The expected values in these experiments came from the respective run's separate admission and qualification reports. For an independent archive obtained over an untrusted channel, obtain these expected values from your trusted source.

Use the pinned Go compiler from the Comet toolchain build. OpenSSL 3.5 or later and the ordinary native backend dependencies are required. The probe builds against the existing `qualification/comet-orderer/go.mod` and `go.sum` with read-only resolution. It checks the build's CIRCL version and module checksum.

```sh
sh qualification/build_comet_orderer.sh dist/comet-orderer
python -m qualification.crypto_interop --go dist/comet-orderer/go/bin/go
```

Use the archive mode to add actual finality signatures to the test.

```sh
python -m qualification.crypto_interop \
  --go dist/comet-orderer/go/bin/go \
  --archive "$ARCHIVE" --expected-chain-id "$CHAIN_ID" --expected-tip "$TIP"
```

The probe emits a public JSON report. It retains neither private keys nor new signatures. It qualifies signed-message interoperability for these two profiles. It does not exercise private-key import, validate side-channel resistance, qualify CIRCL for native authorization, or establish FIPS 140 module validation.
