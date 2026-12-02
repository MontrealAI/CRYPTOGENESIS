# Native protocol continuity

The optional valueless evolution registry binds a proposed implementation to the exact previous descriptor, governing constitution, native parent, state root and activation height. The current governors and a separately enrolled reviewer for the affected component authorize that change. The outgoing signature rules certify the transition. The incoming rules start at its successor.

Supported transitions include a new dual-signature finality transcript, a rotating-proposer quorum protocol, and compressed, checksummed seal storage. The direct quorum protocol requires the scheduled proposer's signature and has no view change. A missing proposer can stall its height. Peers can separately enroll length-prefixed read messages over their authenticated TLS channel. Each protocol has a fixed implementation identifier and specification commitment.

The optional segmented transition archive folds each completed window into an ordered digest. A recent window stays in the authenticated native state. A verifier still needs the original seals or an independently retained witness checkpoint to establish a history. The exact read adapters for the old and new seal formats live in the same release.

## Payment forwarding after disconnection

An owner signs a native transfer and its origin checkpoint. The packet can travel over any transport. Offline packaging gives the recipient a verifiable proposal. On reconnection, the verifier checks the chain identity, height, block ID and state root, the sender's nonce and expiry, and any certified inclusion. Another transfer may consume the same nonce first.

```sh
python -m cryptogenesis.delayed_settlement --history history --pins trusted-head.json pack --packet transfer.json --wallet owner-wallet.json --output parcel.json
python -m cryptogenesis.delayed_settlement --history history --pins trusted-head.json reconcile --bundle parcel.json
```

The independent pins object contains `chain_id`, `height`, `tip` and `root`. Use the checkpoint for the signing origin when packing and the later checkpoint when reconciling. Archive evidence renewal replays the original native certificates, then verifies separately pinned witness generations on the same ordered prefix. The additional research witnesses use Ed25519 and Ed448. Native authorization continues to rely on the certified block signatures.

## Authentication and storage checks

Active contribution orders occupy separate authenticated pages of 16 rows. The initial reservation is specified at genesis. Increasing the reservation needs a signed governor quorum and a matching certified parent. Each open record leaves space for the later acceptance record. Application and order pages each have their own physical limits. Reserving a page grants no spending authority. A verifier can retrieve one order with its page and native manifest and verify it against a retained state root using `python -m cryptogenesis.active_commissions`.

Run the following checks offline from a checkout with the repository's qualification dependencies installed.

```sh
python -m unittest -v tests.test_public_protocol_continuity
```

These tests generate fresh keys and valueless inputs, cross a transition-archive boundary, re-open the mixed-format history, check conflicting deferred payments, renew archived evidence and authorize a storage increase with 129 simultaneously funded native Jobs.

The [Universal Evolution operator guide](UNIVERSAL-EVOLUTION.md) includes an eight-block native campaign, public-source observation with independent replay, and a bilingual command-center check.

The [monetary arithmetic qualification](MONETARY-ARITHMETIC.md) runs the two pinned SMT-LIB models and cold-verifies their complete result vectors, including deliberately weakened controls.
