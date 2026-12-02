# Replacing a validator seat on an opted-in chain

The genesis ceremony accepts the optional JSON field `"validator_replacement": true` in its operator specification. It commits the exact `fixed-cardinality-replacement-v1` membership rule in genesis and includes all initial roles and key policies in the network identity. An existing genesis that omitted this capability retains its original verification rules. A four-validator chain keeps four seats, and a seven-validator chain keeps seven.

The incoming operator generates a fresh wallet locally and shares only its public policy. Version 1 of that identity must enroll the same currently eligible algorithms and threshold as the departing seat. For a PQ-only chain these are ML-DSA-65 and SLH-DSA-SHA2-128f. Credential rotation within an existing role remains a separate operation. All account, recovery and current validator credentials must be disjoint from the entering public keys. The opted-in protocol also records retired validator identities and commitments to credentials removed during rotation or departure. It rejects their subsequent reuse. The public archive bounds apply to this accumulating ledger state.

## Detached governance

Prepare a payload containing `outgoing`, `incoming` and `policy`, with the exact new validator identity and the complete public policy. Use the normal governance tool with `--operation replace_validator`. All signing operators verify the archived chain and obtain its intended chain ID, tip and request commitment through independent channels.

* Each approving current validator signs the request with `--purpose approve` and enough eligible keys from its own registered policy. At least three current identities must approve on the four-seat chain or five on the seven-seat chain. The outgoing validator's individual approval is optional if an incumbent quorum can be reached.
* The entering operator signs the same request with `--purpose proof --validator INCOMING` once for every entering credential. These detached fragments bind the chain, governance nonce, epoch, exact identities, expiry and proposed public keys.
* The coordinator combines the approvals and proofs and submits the transaction as the only operation in its block. The pre-transition validator set certifies that block. Replay changes the membership only after that certificate validates.
* The following block uses the new set. The outgoing role can no longer supply votes or governance approvals. Prepare and securely distribute the updated network endpoints and give the incoming signer the original genesis and an independently pinned certified head. Replay and check its active role before first signing. Preserve incumbent signer databases and transfer no old private keys to the entrant.

The strict fixed-cardinality rule avoids weakening the seat's cryptographic policy during a personnel or host change. It does not establish that a replacement runs in a different physical or administrative failure domain. Honest signer locks must survive restarts, and each active set must satisfy its Byzantine bound. Operators also need trusted history anchors against later compromise of former credentials. An unresponsive new validator, missing endpoint configuration, or incompatible locks may prevent progress.

## Reproduce

```sh
python -m cryptogenesis.membership_qualification --directory runs/validator-handover
python -m unittest tests.test_validator_membership -v
```

The two PQ-only runs fund an account, certify a transfer, replace one seat and certify another transfer with the incoming validator. Each authenticates its own archive and reopens an independent persistent observer. The report includes both certificate signer sets, accepted and refused authority boundaries, and unchanged account identities and balances at handover.

## Exploitation en français

Pour un nouveau réseau, ajouter `"validator_replacement": true` à la spécification de la cérémonie. L’opérateur entrant crée ses propres clés et transmet sa politique publique. Le quorum des validateurs en fonction autorise le remplacement, puis certifie le bloc de transition. L’entrant prouve la possession de chaque nouvelle clé. Son vote compte à partir du bloc suivant. Le seuil et les algorithmes admissibles du siège restent les mêmes. Les autres identités et les soldes sont conservés. Avant de signer, l’entrant vérifie l’historique depuis la genèse et confirme l’engagement du dernier bloc par un canal indépendant.
