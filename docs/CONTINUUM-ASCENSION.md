# CONTINUUM · Ascension

ASCENSION adds pinned mutual TLS to the unified valueless peers, a separately configured operator process for ordinary signed transfers, and guarded checkpoint restoration. The original unified replay format and its trust anchors remain valid. The ordinary live peer reuses proposal validation, round certificates and native finality. It receives signed transfers after startup and assembles its own candidate from a bounded local queue. The local mailbox only accepts already signed envelopes. The peer TLS HTTP channel serves reads, including certified history, and holds no authority to create a ledger authorization.

Each connection verifies a trusted CA, the expected server DNS subject alternative name and the exact enrolled server leaf. The server requires an enrolled client leaf before serving a request. The source rejects plaintext, TLS versions below 1.3, same-CA clients outside the pin set, and incorrect server names and leaf pins. Local transport credentials and the independently agreed topology have a separate lifecycle from ledger signing policies. Classical transport fixtures and a shared certificate authority form a failure domain. Ledger authorization and finality still verify their proposal-bound post-quantum signatures.

The live peer originates ordinary transfers. The controlled migration campaign exercises governance ceremonies, reserve enrollment, and family retirement over the same mTLS channel. The two modes expose different operational boundaries. Certificate recovery, hardware-backed signing, cross-provider validation and an unscripted governance ingress require additional qualification.

## Reproduce on a disposable machine

Use the pinned sources and toolchain listed in the reserve instructions. Run against fresh output directories. The ordinary qualification offers signed envelopes to an already running peer and independently replays its certified history. [SQIsign](SOVEREIGN-SQISIGN.md) · [FAEST](SOVEREIGN-FAEST.md)

```sh
python -m qualification.live_admission_campaign --tls --validators 4 --heights 8 \
  --sqisign-archive runs/pq-submissions/sqisign.zip --faest-archive runs/pq-submissions/faest.zip \
  --output runs/ascension-live
python -m qualification.unified_campaign --mtls --validators 4 --first lattice --second hash-based \
  --sqisign-archive runs/pq-submissions/sqisign.zip --faest-archive runs/pq-submissions/faest.zip \
  --output runs/ascension-migration
```

## Operator boundary

For a peer started independently from the exact source distribution, obtain the valueless genesis, its possession bundle and commitment from the authorized ceremony. Pin the transport topology through a distinct trusted channel. The topology is exact canonical JSON with this contract.

| Field | Required value |
| --- | --- |
| `format` | `cryptogenesis.peer-topology.v1` |
| `chain_id` | The independently trusted genesis commitment. |
| `peers` | An object keyed by approved role. Each value contains the numeric IPv4 or IPv6 `address`, `port`, `name`, and the lowercase SHA-256 `pin` of the leaf certificate in DER. The `name` is its DNS subject alternative name. Numeric endpoints keep DNS resolution outside the message exchange. Both endpoints and leaves are distinct across roles. |
| `observer_pins` | An explicit list of separate read-only client leaf pins. |

The role directory `$STATE/$IDENTITY` must be owned by its operator and mode 0700. It contains the already enrolled research wallet in `wallet-1.json`, or the separately prepared wallet at the certified version. Each algorithm record has its certified `public` value and `private` key bytes in base64. Give the process its own mode-0600 TLS leaf key. Share public trust material and preserve the separate operator policy for every role. The single-slot mailbox requires the same local privilege as the private role directory.

```sh
python -m qualification.live_peer run --identity "$ROLE" --state "$STATE" \
  --listen "$LOCAL_ADDRESS" --chain-id "$GENESIS_PIN" \
  --topology "$TOPOLOGY" --topology-sha256 "$TOPOLOGY_PIN" \
  --ca "$CA" --certificate "$ROLE_CERT" --tls-key "$ROLE_TLS_KEY" \
  --genesis "$GENESIS" --genesis-possession "$GENESIS_POSSESSION" \
  --sqisign-archive "$SQISIGN_ARCHIVE" --faest-archive "$FAEST_ARCHIVE"
python -m qualification.live_peer submit --role-directory "$STATE/$ROLE" owner-signed-envelope.json
```

The submission receipt reports admission. Finality is the independently verified quorum certificate for the relevant height. Preserve the journal, topology and protected chain anchor across restarts. Use the protected history recovery operation before publishing a restored checkpoint. [Guarded restore](SOVEREIGN-PIN-FLOOR.md)

| Independent requirement | Evidence needed for deployment |
| --- | --- |
| Validator availability | At least three of four or five of seven reachable, independently administered signing roles under the same trusted genesis. Provide the actual peer paths, routing, firewalls and time sources. |
| Witnesses and custodians | Separate operators, keys, storage and publication paths. Demonstrate fresh independent exact-head quorum recovery and joint policy renewal on live workloads. |
| Signing and certificate custody | Hardware-backed key control with independent recovery credentials, named operators and audited issuance and pin changes. Valueless fixtures use software custody. |
| Cross-provider continuity | Run sustained consensus and the authenticated migration campaign across actual separate providers. Remove an exercised provider and measure quorum, witness and independent checkpoint availability. |
| External authorization | Independent cryptographic, consensus and custody review against an exact revision and recorded operator authorization before any financial activation. |

[Declared failure-domain preflight](SOVEREIGN-DEPLOYMENT-PREFLIGHT.md) · [Proof replay capacity](CONTINUUM-KERNEL-REPLAY.md)

## Français

ASCENSION ajoute des connexions TLS authentifiées par les deux pairs, l’admission de transferts déjà signés et la restauration de points de contrôle sous quorum de gardiens indépendants. Les essais utilisent des clés et des actifs d’essai. La mise en service permanente exige des opérateurs, des hôtes, des témoins et des dispositifs de garde distincts. Le reçu d’admission indique la prise en charge du transfert. La finalité exige le certificat de quorum.
