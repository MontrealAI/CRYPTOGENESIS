# SOVEREIGN Ω ∞ · Proof mirror

Use a separate Debian 13 amd64 machine with Python 3.13 and OpenSSL 3.5. The archive includes a pinned Debian amd64 libsodium.so.23 and public proofs for the original 13-block TEST run. Never place wallet backups, signing profiles, checkpoints from the private disk or TLS keys on a mirror.

1. Check the downloaded tarball against the published checksum. Extract it. In the mirror directory run `sha256sum -c --quiet CONTENTS.sha256` and `python3 -B mirror.py`. Confirm 13 blocks and 53 objects.
2. Copy **only ipfs/** to a second static provider under its web root. Serve the raw bytes without redirects or transformations. For a local exercise run `python3 -m http.server 8091 --bind 127.0.0.1 --directory .` on the second machine. From the verifier machine use `ssh -NT -L 8091:127.0.0.1:8091 user@second-provider` or use the second provider's existing HTTPS origin.
3. Stop the first provider. On the verifier machine run `python3 -B mirror.py http://127.0.0.1:8091 cold-01` from the extracted mirror. Use a new directory each time. No local object cache is consulted. Missing, altered or unexpected objects fail verification. A local simulation can use two terminals on one host.
4. Compare the final CID with `bafkreidg6iftomnpdtn2lguvplo7opvsg463j7ttblguhwryglhiscrniy`. Each output line identifies the height, transaction and receipt CID. The index also gives each block hash, signer set and prefix root. The verifier checks all raw hashes, anchor and certificates and replays state using the pinned native core. It has no operational validator, relay or key material.

For a new demo use Save proof in each receipt before taking the relay down. Retain those files and a separately recorded room digest. This kit's index covers the published sample only. A raw provider demonstrates retrieval by CID. It does not establish public IPFS replication.
