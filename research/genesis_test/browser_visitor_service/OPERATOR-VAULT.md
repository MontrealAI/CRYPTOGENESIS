# Disposable sponsor vault binding

This fixture executes only the reviewed `unlock` function from the prior local
Ubuntu ceremony helper, using an ephemeral newly generated GPG vault containing
a disposable sponsor. It does **not** run the ceremony helper’s main or inspect
any existing vault, backup, encrypted file, key or passphrase. The fixture uses
a local pseudoterminal to exercise the actual non-echoing prompt. Its randomly
generated fixture passphrase is neither an argument nor printed.

Obtain the trusted **source-only** copy of `ubuntu-witness.py` from the approved
private ceremony code bundle. The exact `unlock` source segment SHA-256 is
`6cd14550894e3428e6e89ec718f7bfe1171feb3e8dd4fdf607d1537e2471d0bd`.
Do not copy any operating artifacts. Authenticate #295 via #296 and stage the
local adapter, scoped sponsor handoff, binding and regression sources. Use
Linux x86-64, OpenSSL 3.5+, GnuPG and the pinned release interpreter:

```sh
umask 077
LD_LIBRARY_PATH="$STOCK/candidate/lib" PYTHONDONTWRITEBYTECODE=1 \
  PYTHONPATH="$STOCK/candidate/baseline:$PWD" \
  "$STOCK/python/bin/python3.12" test_operator_sponsor_disposable_vault.py "$CEREMONY_SOURCE"
```

The signer validates the unlocked sponsor wallet’s public policy against the
independently pinned witnessed sponsor policy before it returns an in-process
native callback. It does not give the gateway a signing callback, key, passphrase,
or unlocked document. The local sponsor executes only after the scoped handoff
checks the exact signed possession body and current sponsor state. Two separate
witness roles produce the later checkpoint; the four validators retain their
own signing roles. The browser visitor owns its payment key; existing Alice
receives and need not unlock or sign.

A reviewed field package can use the existing authenticated file handoff for
public request body and proof plus the native signed sponsor envelope, with
reviewed schema/size/run/transaction checks and no new remote listener. Route
the signed operation internally to the existing standard native intake and give
the browser only exact-ID status and independently verifiable proofs. The old
one-use transfer tool does not parse a grant; do not use it as-is or replay its
payment. Any missing authenticated direction, site/profile approval, or local
custody check remains an operational blocker. Keep the vault locked until the
package and the narrowly scoped live run are approved. Use one hidden local
unlock after approval, then release the disposable/operational signing process
when the authorized run completes. Never create a separate gateway vault.
