# Linux TEST inventory qualification

These offline engineering tools never install the package. Retain the release
artifacts in a separate, immutable directory with only the Debian package,
`SHA256SUMS`, `FILES.sha256` and `mirror.cdx.json`. The tools need a trusted
copy of this source, Python 3.12 and dpkg-deb. Use a disposable ordinary user
account. The signature checker also needs the pinned `cryptography==50.0.0`.

## Package inspection

Run from this directory. The structural inspector has no signer or trust root.
A pass establishes internal consistency with the expected package and pins.
Keep unsigned assets private.

```sh
python -I -B audit.py "$CANDIDATE"
python -I -B audit.py --version '0.2.0~test2' "$PREVIOUS"
python -I -B test_verify.py -v
```

The first two commands inspect control metadata, architecture, dependencies,
payload ownership and modes. They reject extra maintainer scripts, unlisted
files, path changes, links, missing and duplicate entries, and disagreement
between embedded and external inventories. They hash each regular file from the
Debian archive stream without unpacking it. The digest of the bin, lib and
licenses inventory (1,256 lines), the npm inventory (8,531 lines) and the
canonical component list (282 entries) must match separate pins from the
[hosted test2 build](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/50113723011),
package SHA-256 `0bd1329b050d20ff842241bdb90f734b5a23204bac093b9c9a9372c21bd2d2f9`.
The two line digests cover exactly the selected UTF-8 FILES.sha256 lines in
builder order, including newlines. The component digest covers sorted-key
compact ASCII JSON for the components array. Dependency updates require review
of changed pins. These pins detect runtime drift. They do not authenticate the
original publisher, upstream providers or unlisted static dependencies.

Tests build tiny synthetic Debian fixtures, replace the pinned dependency
digests only inside the test process and generate disposable keys in memory.
No test signs the candidate package or its real checksum file.

## Checking an externally authorized inventory

Obtain the SHA-256 of the complete first root envelope through an independent
trusted channel. Use a trusted clock and a separate, persistent private state
directory (mode 0700) owned by this user. Supply the complete root chain.

```sh
python -I -B verify.py --pin "$ROOT_ONE_SHA256" \
  --root "$METADATA/1.json" --root "$METADATA/2.json" \
  --manifest "$METADATA/inventory.json" --state "$STATE" "$PACKAGES"
```

Each canonical envelope contains `signed` and `signatures`. Ed25519 signatures
cover the canonical bytes of `signed`. The signature map uses raw public keys
and signatures in lowercase hex. Both envelope and payload use sorted compact
ASCII JSON without a trailing newline. Versions are positive integers and
expiry uses Unix seconds. See the synthetic tests for the exact schema.

The root and release roles have separate keys and each requires at least two
signatures. Rotation requires both old and new root quorums. Removing a release
key takes effect when the client accepts the new root, even if subsequent files
fail. The final root and its inventory must be current. Inventory schema 2
binds root version, metadata version, packageVersion and checksum file digest.

Only the `0.2.0~testN` series with a positive decimal N is supported. The
signed checker starts at test3. It independently remembers the highest
accepted package revision and its inventory digest after the full package
audit. Even higher signed metadata cannot revert that revision or replace
bytes under the same package version. A release with a later expiry can
reauthorize unchanged bytes by increasing the metadata version. The clock,
pin, authenticated roots and metadata are retained before payload inspection.
Preserve state on failure. Deleting state defeats rollback detection. The
historical inspection option in audit.py never participates in authorization.

No production keys, trust anchors, signatures, freshness service, installer
integration, publisher authentication claim or TUF certification are provided.
A fresh client cannot detect a withheld newer root before expiry. This check
does not prevent someone from bypassing the tool and invoking the OS installer
directly. Public distribution needs platform enforcement and authorized trust.
