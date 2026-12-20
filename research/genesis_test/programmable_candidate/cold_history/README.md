# Cold programmable TEST history
`verify_cold_history.py` is an offline read-only acceptance tool for a bounded
Community TEST rehearsal. It assumes a verified, intact v3.3.3 native runtime
with pinned Wasmtime already configured, and a verified archive of public proofs.
It has no endpoints, service controls, key generation, or store opening.
Run it from a pristine isolated environment, using the installed runtime's
original-module import path. Do not copy validator stores or wallets.

Archive schema `sovereign-test-cold-history/1` consists of the source revision,
valueless Genesis, chain ID, witness policy and digest, and arrays of full native
seals, witness checkpoints and original certified receipts. Use one object per
collection, with the same number of entries from height one to the rehearsal exit
height. The tools accept at most 128 blocks and 32 MiB. This is not history rollover.

Keep the final checkpoint digest, chain ID, witness policy digest, native tip,
native state root, certified height and expected fresh payment ID independently of
the export; also record the expected source revision. Do not derive these
commissioning inputs from the copy being verified. Exit with the same root and
payment at the last archived block. Witness timestamps are checked at historical
issuance, not asserted to be fresh today. Genesis, quorum, witnesses, state
execution and retained receipts are verified using the native implementation.
A matching archive recovers historical evidence, not signing custody, live
network reachability, browser verification, or the capacity to settle anew.

The optional `qualify_fixture.py` tests the expected shape and seven scenarios
with known disposable signed TEST data supplied locally. It does not create
Genesis, open services, or accept signer material. The repository does not ship
the private qualification fixture.
