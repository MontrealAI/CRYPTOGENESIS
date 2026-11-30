# Correlated quantum capability and secure degradation

Ed25519 relies on a discrete logarithm problem over an elliptic curve. RSA-PSS relies on a factoring-based RSA key. For this model, a cryptographically relevant quantum capability covers both classical families. ML-DSA-65 and SLH-DSA-SHA2-128f remain trusted while that single capability is active. NIST identifies RSA and EdDSA as quantum-vulnerable signature schemes and ML-DSA and SLH-DSA as post-quantum alternatives. [NIST IR 8547](https://csrc.nist.gov/pubs/ir/8547/final) · [FIPS 204](https://csrc.nist.gov/pubs/fips/204/final) · [FIPS 205](https://csrc.nist.gov/pubs/fips/205/final)

| Portfolio | Quantum capability's eligible families | Intact families the owner or validator can use | Outcome |
|---|---|---|---|
| GENESIS two of three | Ed25519 | ML-DSA and SLH-DSA | Affected family alone cannot authorize. Both PQ families can certify retirement. |
| Classical reserve two of three | RSA-PSS | ML-DSA and SLH-DSA | Same threshold defense. Both PQ families can certify RSA retirement. |
| Both classical families eligible | Ed25519 and RSA-PSS | ML-DSA and SLH-DSA | Quantum capability meets a two-family threshold. REGENESIS forbids this configuration. |
| Two of two after a PQ family becomes unavailable and RSA stays eligible | RSA-PSS | One PQ family | The affected capability remains below threshold. Treatment of RSA as untrusted leaves too few trusted signers to continue. |
| Two of two after classical retirement and one PQ family becomes unavailable | None | One PQ family | Observers can verify history. An affected quorate signing operation stops. |
| RSA eligible and a PQ family also cryptographically compromised | RSA-PSS and the compromised PQ family | At most one | The combined capability can meet a two-family threshold. |

## Reproduce the qualification

Run these commands in a workspace where OpenSSL supports all four signature suites and libsodium is available.

```sh
python -m cryptogenesis.sovereign_portfolio --output runs/sovereign-portfolio.json
python -m cryptogenesis.quantum_catastrophe --directory runs/quantum-catastrophe
python -m cryptogenesis.quantum_catastrophe --verify-only --directory runs/quantum-catastrophe
```

The model enumerates affected and unavailable family combinations, 3-of-4 and 5-of-7 quorum intersections, and a hypothetical independent third post-quantum family. The hypothetical row shows the availability target for future qualification. It supplies no cryptographic implementation.

The executable experiment uses two disposable, independent, valueless genesis configurations. Each starts four validator processes and tests account, governance and certificate thresholds with real signatures from authorized fixture keys. The first stage represents the quantum capability using only the currently eligible classical family. The second stage represents the same capability after the legacy curve family was retired and the RSA-PSS reserve was admitted and enrolled. During each stage, the live validating accounts reject a one-family certificate even when it contains the required number of validator identities. The reserve retirement and subsequent transfer finalize with both PQ families. Genuine signatures derive exclusively from generated private test keys.

Each isolated sequence then withdraws either ML-DSA or SLH-DSA signing material from every current fixture wallet. The signing stores refuse to start with an insufficient registered threshold, even though retired RSA material is present. The operator explicitly reopens the four durable databases as read-only observers. A retained, previously authorized transfer still cannot obtain validator votes. The observers preserve the exact finalized history and balances. This rehearsal represents loss of availability or operational distrust of a signing method, distinct from compromise that confers additional signing capabilities. It shows an operational fail-closed response. It establishes no automatic detection of cryptographic breakthroughs.

The public artifacts contain the two finalized archives and per-case check reports. The separate `--verify-only` operation independently replays each archive against the terminal commitment recorded by the live rehearsal. Production history provenance and freshness require a separately authenticated checkpoint. The recorded local comparison alone cannot authenticate a replacement archive plus modified local report.

## Verification boundaries

The live run addresses forward authorization and operational availability under a specified capability set. Hash, entropy, implementation, transport, custody and validator isolation remain assumptions. Prior classical rehearsal may already have retired one PQ family while RSA remains eligible. A subsequent Shor-class event then leaves fewer than two trusted families, so a safe RSA retirement cannot be certified by the surviving portfolio. This adverse ordering is recorded in the finite model. Existing cryptographic evidence qualifies no additional independent post-quantum family or quantum-safe SSH deployment. A third independently qualified PQ signer, per-account and validator migration evidence, and separately authenticated historical anchors remain open requirements.
