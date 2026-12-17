# Engineering inventory check · Linux TEST only

This offline tool verifies the three files and exact `SHA256SUMS` emitted by
`../packaging/build.py` for `0.2.0~test2`. It checks the inventory bytes without
opening or installing the package. It supplies no production keys, trust pin,
release signature, provenance attestation or platform approval.

Run the synthetic suite from this directory with Python 3.12 and
`cryptography==50.0.0` from the isolated packaging environment.

```sh
python -I -B test_verify.py -v
```

For an authorized engineering run, obtain the SHA-256 of the complete first
root envelope through an independent trusted channel. Use a trusted clock,
an immutable package directory and a separate, persistent private directory
(mode 0700) for local state. Supply the entire root chain in order.

```sh
python -I -B verify.py --pin "$ROOT_ONE_SHA256" \
  --root "$METADATA/1.json" --root "$METADATA/2.json" \
  --manifest "$METADATA/inventory.json" --state "$STATE" "$PACKAGES"
```

Each envelope contains `signed` and `signatures`. Ed25519 signatures cover the
canonical bytes of `signed`. The signature map uses raw public keys and
signatures encoded as lowercase hex. Both envelope and payload use sorted
compact ASCII JSON without a trailing newline. See the synthetic test for
the exact schema. Versions are positive integers and expiry uses Unix seconds.

Root and release roles have separate keys and require at least two signatures
each. Rotation requires both old and new root quorums. Removing a release key
takes effect when the client accepts the new root, even if subsequent files
fail. The last root and its inventory must be current. The signed inventory
binds the root version and SHA-256 of the checksum file. Its version must
increase for any change, including a new root binding.

The checker remembers the pin, clock and authenticated metadata before
checking package contents. Rechecking identical metadata is safe. Preserve
the state after failure and retry with matching bytes or newer authorized
metadata. Deleting or restoring older state defeats rollback detection.
A fresh client cannot detect a withheld, newer root or inventory before
expiry. There is no online freshness service, TUF compliance claim, updater
or authority to promote the unsigned package.
