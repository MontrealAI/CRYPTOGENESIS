# BROWSER GENESIS TEST transport and passive mirror

This private, single-host loopback experiment measures one exact public archive
export from a disposable BROWSER GENESIS chain. It never exposes a public port.
There are no account, transaction admission, wallet-secret, signer or validator
interfaces in this module. Do not use against an installed network, and give it
only the public archive bytes that the separate native audit has qualified.
A raw IPFS CID authenticates those bytes against an independently supplied CID;
it does **not** authenticate the ledger, certify finality or pick a chain.
A signed GossipSub message is only an availability hint from a transport peer.

## Use the matching source and pinned runtimes

Tested with Node.js 24.24.0 and the existing CRYPTOGENESIS JOIN lock, including
Helia 7.2.1, blockstore-fs 4.0.1, datastore-fs 12.0.1, libp2p 3.5.6, bootstrap
12.0.41, Circuit Relay v2 4.2.20 and multiformats 14.0.8. Preserve the repo
lockfile and verify exact runtime identities; do not substitute semver ranges
for the lock. Materialize the same verified dependency directory either as a
local node_modules or via an existing qualified installation.

The adjacent sources.json pins the same GossipSub and Denque upstream files as
the #239 mesh preparation. Use an authenticated offline copy of the pinned
upstream source tree under upstream/, or --retrieve-pinned during preparation
to fetch those exact commit URLs and verify the SHA-256 digest of each file
before loading it. Neither trial nor readback requires Internet access. Build
cache .vendor and test output directories should not be committed. The
original repository's mesh GOSSIPSUB-LICENSE and DENQUE-LICENSE accompany their
respective upstream dependencies if redistributed, together with the
applicable notices. This module does not add any protocol compatibility claim.

```sh
node --no-warnings prepare.mjs
node --no-warnings trial.mjs /absolute/path/to/key-free-history.json /tmp/fresh-private-dir CHAIN_ID
# Check retrieved.bin with the separately pinned native/audit entry point.
node --no-warnings readback.mjs /tmp/fresh-private-dir/replica EXPECTED_RAW_CID
```

The trial requires a fresh output directory; it does not overwrite a store.
It verifies an actual libp2p bootstrap discovery event from the known test
entrance, accepts a signed GossipSub availability hint from that peer, checks
an out-of-scope CID refusal and retrieves the supplied raw CID directly. The
recipient pins and closes its own store. The original reader and mirror stop
before the replacement is opened. The replacement supplies the same bytes
through a local Circuit Relay v2; the trial verifies the actual connection
multiaddress. It closes all peers and reopens the pin once more. It writes the
exact retrieved bytes to retrieved.bin and a scoped report to report.json.
The standalone readback process opens only the local Helia pin and recalculates
the CID without making any peers.

In the scoped run, the provider may serve only one explicit CID, bounded to
32 MiB. No external discovery, Internet/NAT behavior, iPhone, browser-to-peer
transport or approval to serve is established. This transport-only probe is
not a validator handoff, an authenticated NODE release or a public production
mirror. Call the native verifier before serving and after retrieval.
