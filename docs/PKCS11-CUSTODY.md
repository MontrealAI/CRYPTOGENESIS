# External PKCS#11 signer for reserve custody

The detached custody workflow accepts RSA-PSS signatures from a token without exporting the private key. The adapter uses the standard PKCS#11 2.40 function list and RSA-PSS signature operation with SHA-384, MGF1 using SHA-384, and a 48-byte salt. Its public key must have a 3,072-bit modulus and exponent 65,537. OpenSSL verifies the exact CRYPTOGENESIS profile before a signature leaves the adapter's workflow. The ledger also checks the signature when assembling the ordinary detached custody transaction.

The adapter checks the selected token object's local generation, sensitivity, nonextractability, and signing permissions. It rejects a key that permits decryption, unwrapping, derivation, or sign-recovery. The trusted provider and token must implement those attributes. Choose a reviewed, locally installed, absolute module path. Inspect the installed module and its configuration before entering a PIN.

## Enroll and sign

Prepare the signing object through your approved token ceremony with a stable binary object ID, a nonextractable persistent key, and signing enabled. Look up its current numeric slot. This adapter accepts the RFC 7512 subset `pkcs11:slot-id=N;id=%01;type=private`. Supply only the numeric slot, percent-encoded binary object ID, and private object type. Recheck the slot after changing token readers or provider configuration. The adapter verifies the actual token public key against the reviewed transaction policy before calling the token's signing operation.

```sh
python -m cryptogenesis.pkcs11 public-key --module "$PROVIDER" \
  --uri "$TOKEN_OBJECT_URI" --output rsa-public.json
```

Use the exported public key in the intended account policy. Obtain and check the network's authoritative head as described in the [offline custody guide](CUSTODY.md). The RSA reserve is eligible only on a chain that has admitted its classical research profile. Use the same process for a safe proof of possession during enrollment by passing `--purpose proof`.

```sh
python -m cryptogenesis.pkcs11 sign --module "$PROVIDER" --uri "$TOKEN_OBJECT_URI" \
  --archive ledger.jsonl --expected-chain-id "$CHAIN" --expected-tip "$TIP" \
  --request request.json --approved-request "$APPROVED_REQUEST" --output token-fragment.json
```

The terminal prompt hides PIN entry and refuses a fallback that would echo it. For an offline worker, pass `--pin-fd 3` with descriptor 3 already open to a private anonymous pipe or a local mode-0600 file owned by the operator. The adapter rejects URI query attributes. Keep the PIN out of the URI, arguments, environment, transcript and shared automation logs. The token emits the account authorization signature and the request receipt together. Combine the output with the required independently held eligible family signatures using `python -m cryptogenesis.custody combine`. The existing ledger threshold always applies.

## Reproduce the qualification

Install Debian trixie's `libsofthsm2` package or pass an absolute path to an approved SoftHSM v2 library in `CRYPTOGENESIS_SOFTHSM_MODULE`.

```sh
python -m unittest tests.test_pkcs11 -v
```

The test creates and discards a private SoftHSM key store. It generates token-only RSA keys, checks that the token denies access to the private exponent, rejects extractable and mismatched keys, and loads the PIN through a pipe. It certifies a token proof of possession on an actual reserve-enabled reference chain. It then independently combines a token-backed RSA-PSS detached transfer signature with an ML-DSA-65 signature, verifies both through OpenSSL, and finalizes the 7-unit transfer in the certified ledger. RSA alone fails the same authorization.

The observed provider was Debian `libsofthsm2` 2.6.1-3 on x86-64 Linux. The SoftHSM result covers software token integration and attributes enforced by that provider. Physical device protections, module attestation, cross-host custody, token policy restrictions for raw PKCS#11 callers, HSM backup and failover, and ML-DSA or SLH-DSA signing on physical devices remain separate qualification gates. An RSA token supplies only the classical reserve family. The Python interpreter and module receive the PIN in memory, and the adapter makes a best-effort buffer wipe.

[PKCS#11 mechanism specification](https://docs.oasis-open.org/pkcs11/pkcs11-spec/v3.2/pkcs11-spec-v3.2.pdf) · [RFC 7512 selector syntax](https://www.rfc-editor.org/rfc/rfc7512) · [Debian SoftHSM package](https://packages.debian.org/trixie/libsofthsm2)
