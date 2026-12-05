# Sovereign Contract continuity after account recovery

This valueless RC.9 qualification enrolls an issuer recovery policy using separate ML-DSA-65 and SLH-DSA-SHA2-128f keys. A scoped delegate commissions a 10 TEST stock-count Job. The issuer revokes that procurement grant. The supplier submits and the named reviewer approves the evidence, leaving the full 10 TEST in escrow. A second unused grant remains available before recovery.

The enrolled recovery keys and proof of possession of both replacement keys authorize a successor spending policy through the pinned offline custody request. Resuming from the public certificates, the replacement holder revokes the remaining stale grant, accepts the approved evidence and settles the original Job. The verifier checks the same issuer and compute identity, monotonic nonces, preserved escrow and terms, and both native revocation records. A historical proof still verifies at its original root and fails at the new root.

The controls exercise missing authorization and possession families, previously valid signed intent after the policy changes, old spending keys on a current request, replay of the consumed recovery envelope, and duplicate settlement. The previously valid unused mandate refuses further use after its issuer's credential change. Final reconciliation accounts for every actor, fee, custody balance and unit of supply. Local disposable signing roles share administrative custody. The campaign uses native scoped economic mandates and approved Job settlement on a fresh isolated chain.

## Reproduce

Run from the repository root with RC.9's native runtime dependencies. Retain the two-family chain, height, tip and state pins separately from the signed archive.

```sh
campaign=$(mktemp -d)
python -m qualification.sovereign_contract_recovery run \
  --history "$campaign/history" --pins "$campaign/pins.json"
python -m qualification.sovereign_contract_recovery verify \
  --history "$campaign/history" --pins "$campaign/pins.json" --output "$campaign/verified.json"
python -m qualification.sovereign_contract_recovery restore \
  --history "$campaign/history" --pins "$campaign/pins.json" --output "$campaign/observer"
```

The `history` archive contains only public genesis, signatures, certificates, custody requests and authenticated record proofs. The restore command creates and reopens a clean keyless observer store, then returns a receipt for its exact checkpoint.

## Français

Ce test RC.9 sans valeur vérifie la continuité d'un contrat après la récupération du compte émetteur. Les deux familles de clés approuvent le remplacement de la politique. Le financement, la preuve déjà approuvée, les révocations et l'identité de l'émetteur sont conservés. Le titulaire remplaçant règle la mission d'origine. La restauration depuis les certificats publics confirme le paiement et la conservation de l'offre dans un observateur sans clé de signature.
