# Scoped Sovereign Contract closeout

Two narrowly authorized delegates use separate signed spending grants to commission stock-count and recount work. Each grant binds the supplier, specification, named reviewer and arbiter, per-use and aggregate spending limits, and the exact certified predecessor. The buyer revokes one procurement grant after funding. The supplier then delegates evidence submission for that funded Job. A separate reviewer approves the evidence, the buyer accepts it, and the supplier settles. The supplier cancels the second Job and returns its escrow to the buyer.

The existing mission tree reaches `complete` at native height four because both purchase mandates have been exercised. At that checkpoint, eligible supplier commitments still hold 21 TEST in escrow. The closeout verifier requires both actual terminal outcomes. At height eleven it verifies payment of 10 TEST, a refund of 11 TEST, zero escrow, 39 TEST in actor-paid fees and exact conservation of 260,544 TEST. It verifies both a signature from the wrong signer and a correctly signed review from an actor without the reviewer role are refused without changing the certified checkpoint.

The ledger implementation is the RC.9 source `055de3aea48d240a2f9cda152abfc3b7a31acbed`. The fixture uses separately generated ML-DSA and SLH-DSA keys for the registered roles and actual quorum certificates. All roles are administered within one local experiment. The verifier reads public seals and the separately retained checkpoint, and restoration installs the exact history in an empty keyless observer store. The service data are deterministic and valueless. Independent organizational assurance and commercial revenue have separate evidence requirements.

## Run, verify and restore

Run from the repository root with the published RC.9 Python requirements installed. Keep the producer's pins available to the verifier through a separate trusted path for independent reproduction.

```sh
campaign=$(mktemp -d)
python -m qualification.sovereign_contract_closeout run \
  --history "$campaign/history" --pins "$campaign/pins.json"
python -m qualification.sovereign_contract_closeout verify \
  --history "$campaign/history" --pins "$campaign/pins.json" --output "$campaign/verified.json"
python -m qualification.sovereign_contract_closeout restore \
  --history "$campaign/history" --pins "$campaign/pins.json" --output "$campaign/observer"
```

The history contains the frozen plan, public genesis, signed mission charter, rejected public envelopes and all eleven certificates. The verifier's receipt records exact checkpoint identities, terminal dispositions, role separation and per-actor fees. The observer store can be rebuilt from those public files.

## Français

Deux délégués passent des commandes sous des mandats distincts et plafonnés. Les commandes sont lancées à la hauteur quatre, où 21 TEST demeurent sous séquestre. Un mandat est révoqué et la mission déjà financée demeure exécutable. Les signatures du fournisseur, de l'évaluateur et du commanditaire permettent de verser 10 TEST. L'annulation de l'autre mission rembourse 11 TEST. La vérification à la hauteur onze confirme le séquestre nul, les frais exacts et la conservation de l'offre. Les commandes ci-dessus permettent de restaurer les certificats dans un observateur sans clé de signature.
