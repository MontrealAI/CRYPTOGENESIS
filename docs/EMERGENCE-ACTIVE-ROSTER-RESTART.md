# Active native transport after a validator replacement

The valueless native launcher can reopen a certified chain using only its active validators as transport endpoints. The operator supplies an independently approved restart manifest, its exact SHA-256 digest, and the predecessor topology. Genesis and its possession proofs remain a separate prerequisite. Existing genesis-topology launches use the established default until the operator accepts an active-roster restart.

The manifest has format `cryptogenesis.native-roster-restart.v1`. It binds the chain ID, an exact certified `checkpoint` with `height` and `block_id`, the CA byte digest in `ca_sha256`, and both topology byte digests in `previous_topology_sha256` and `topology_sha256`. The `retired_leaves` object maps every certified retired validator identity to a sorted list of SHA-256 leaf fingerprints. The approved inventory includes the predecessor leaf for each removed role and any earlier leaves previously accepted for that role. Distribute the independently approved manifest digest and chain commitment through the operator's trusted history channel.

```bash
python -m qualification.live_peer run \
  --identity "$ROLE" --state "$STATE_ROOT" --listen "$LOCAL_BIND" \
  --chain-id "$CHAIN_ID" --genesis "$GENESIS" --genesis-possession "$POSSESSION" \
  --topology "$ACTIVE_TOPOLOGY" --topology-sha256 "$ACTIVE_TOPOLOGY_SHA256" \
  --roster-restart "$RESTART" --roster-restart-sha256 "$RESTART_SHA256" \
  --predecessor-topology "$PREDECESSOR_TOPOLOGY" \
  --ca "$CA_CERT" --certificate "$LEAF_CERT" --tls-key "$LEAF_KEY" \
  --sqisign-archive "$SQISIGN_ARCHIVE" --faest-archive "$FAEST_ARCHIVE" --cmake-root "$CMAKE_ROOT"
```

The launcher reopens the role's original private native SQLite store and its signer identity, then checks the exact block commitment before using any retained round seal to repair later interrupted writes. It verifies the contiguous two-family native and round certificates, checks the approved roster at the checkpoint and at the current tip, and only then opens the listener. That topology permits only the current validator endpoint set, plus separately pinned observer leaves. It rejects retired leaves even if reintroduced as an observer, assigned to a current role, or supplied in a transport renewal overlap.

Each role must already have both certified histories through the pinned checkpoint. A replacement validator first installs the certified prefix under the predecessor transport. A stale native backup stays below the restart floor even when accompanied by the correct Round certificate. A retained local marker also requires the restart manifest on later launches. A forward manifest must advance the certified floor, name the previously approved topology as predecessor, retain the pinned CA, and preserve the old retired-leaf inventory. A later certified roster change stops the running peer after recording the transition. Operators resume with a new independently approved topology and sufficiently current durable history.

The rehearsal uses classical mTLS, a single disposable CA and distinct local processes on one host. Deploying it across independently administered hosts requires independently retained history pins, protected state, and an authorized handover between administrators. Rebasing a previously retained transport-renewal journal to a different topology or changing the CA requires its own coordinated ceremony.

## Reproduce and verify

Use the pinned bridge inputs from the unified native qualification. The rehearsal creates four consecutive runtime blocks, including the certified replacement and two payments under the active-only topology. It retains public genesis, both topology files, the manifest, the CA and retired public leaf, both layers of native certificates and the final ledger archive.

```bash
python -m qualification.roster_restart_campaign \
  --sqisign-archive "$SQISIGN_ARCHIVE" --faest-archive "$FAEST_ARCHIVE" \
  --cmake-root "$CMAKE_ROOT" --validators 4 --output runs/restart-four

python -m qualification.roster_restart_campaign \
  --sqisign-archive "$SQISIGN_ARCHIVE" --faest-archive "$FAEST_ARCHIVE" \
  --cmake-root "$CMAKE_ROOT" --verify runs/restart-four \
  --chain-id "$CHAIN_ID" --tip "$TERMINAL_BLOCK_ID" --restart-sha256 "$RESTART_SHA256"
```

The replay takes the expected genesis, terminal commitment, and manifest digest from independent operator inputs. It verifies both certificate layers and checks that the newly enrolled seat contributed to the resumed quorum. Four- and seven-validator configurations use a fixed-size experimental roster and require quorums of three and five, respectively.
