# SOVEREIGN Ω native TEST receipt relay qualification

The exact candidate is `b4d1f58d529b16e9def7a7bcf0b363169e2239d8` with tree `807b9479b44012aa46b9eab2d9eb721d8723d689`. [PR #143](https://github.com/MontrealAI/CRYPTOGENESIS/pull/143).

The package contains successful native TEST histories, failed pilot prefixes, process-tree samples, public pins and keyless readbacks. All trials share an allocation tree within the particular run and use their own valueless TEST fixtures. The archive contains public proof material. It omits operator key files and signing journals.

Check the package with `sha256sum -c SHA256SUMS` after extraction. Install the pinned Wasmtime dependency and OpenSSL 3.5 or later from the exact source guide. For example, use `python -B -m qualification.native_federation_campaign replay campaigns/exact-6-continuous/evidence --pin '<pin from the public receipt>' --libcrypto /absolute/libcrypto.so.3`. Each case has an independently retainable pin and can be replayed without native signer credentials.

The two polling arms use a fixed three-committee workload. The six-committee trial is a measured capacity point with a longer workload. See the receipt for actual timing and limits.
