# GENESIS qualification

**English** · [Français](RELEASE.fr.md)

The release candidate is a valueless, four-validator loopback testnet. The formal safety argument assumes a pinned genesis, preserved validator locks, at most one Byzantine validator identity and an authorization threshold that remains unforgeable under the modeled family loss. The testnet exercises the protocol under those assumptions.

| Capability | Verdict | Scope and outstanding qualification |
|---|---|---|
| Independent testnet | VERIFIED | Four independent processes use separate SQLite stores and real network messages on one host. Three validators finalize with one follower offline. Quorum loss stops progress, and a restarted follower verifies history from quorum certificates. |
| Role and ownership signatures | VERIFIED | Known-answer vectors and runtime tests for Ed25519, ML-DSA-44 and SLH-DSA-SHA2-128s. Account and validator checks use the active family threshold. |
| Single-family survival | VERIFIED | Each isolated scenario uses one family of disposable test credentials to represent the signing capability. Owner, council and validator controls remain under the specified combined fault assumptions. |
| Policy migration and prepared recovery | VERIFIED | Both surviving council and validator families support retirement. Recovery replaces owner keys without changing account ID or balance. The remaining two families can finalize new transactions. |
| Defense restoration and admission | NOT VERIFIED | No fourth sufficiently independent family was qualified. The policy maintains two-of-two, and further retirement fails closed. Runtime replacement admission is pending. |
| Consensus and history | PARTIALLY VERIFIED | Quorum argument, bounded model, checked certificate replay, restart tests and explicit assumptions. View changes, dynamic validator sets, independent checkpoints and long-range protection remain open. |
| Research cycle | PARTIALLY VERIFIED | One bounded, resumable cycle reads curated standards, checks a finite model, issues a reviewable proposal and retains its evidence. Live monitoring, model-agent execution and FRONTIER Ω integrations remain open. |
| Interoperability | VERIFIED | An offline Git approval consumer reads actual commit objects and enforces the reusable policy through retirement. Integration with live chains or custodians remains open. |
| User experience | VERIFIED | The local dashboard supports wallet registration, faucet, transfer, prepared recovery, explorer, network status and separate experimental evidence. English and French share the same services. |
| Mainnet or operation with assets | BLOCKED | Independent external review, fault-domain isolation, hardened custody, mature consensus liveness, transport, history/bootstrap rules, and a qualified redundancy restoration process remain pending. |

Reproduce the live results with `make catastrophe` and verify the public certificates and state transitions with `make verify`. The report records isolated test genesis documents, signed certificates, validation outcomes, reconciliation, and durations. `make benchmark` records signature sizes, signing and verification times, and serial four-validator finalization. Treat reported times as observations on the measured host. Consult [the protocol](PROTOCOL.md) for unsupported threat cases and [the dependency inventory](DEPENDENCIES.md) for runtime assumptions.

## Operator recovery

If the proposer lacks quorum, keep the same validator identity and database and restore the unavailable members. Retry the same pending body. Do not reset a signer database to skip the pending proposal. Confirm node heights and heads before proceeding. If the chain cannot regain its signed state, stop and preserve its original records for review.

At the account layer, prepare a distinct recovery set before losing owner keys. Protect both surviving credentials independently for each required role. A usable recovery set authorizes replacement keys and is consumed upon successful recovery. When fewer than two recovery families survive, the recovery operation halts.

If an individual signature family is deprecated under this model, identify the two surviving families and verify that both are available to the council, proposer and quorum. Rehearse user and validator readiness on a separate disposable network. Retirement is irreversible in GENESIS. The command `python3 -m cryptogenesis.wallet retire ALGORITHM` applies to the local testnet using its local demo council keys. Real-asset policy and custody operations require independent qualification.
