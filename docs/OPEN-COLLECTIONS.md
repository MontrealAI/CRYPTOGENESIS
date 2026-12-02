# Open collections / Collections ouvertes

Use a valueless native Compute network with the wallet and its approved runtime. Each collection is identified by the native chain, contract number, certified code and epoch. Items have persistent numeric IDs inside that collection. An item can be a divisible lot of integer units, a unique transferable item or an issuer-revocable credential bound to its recipient. Exact quantities and network fees retain their separate units. This standard uses the SOVEREIGN native ABI.

## Prepare a collection

Install the Compute extra from the intended source revision, then open the CLI.

```sh
python -m pip install -e '.[compute]'
python -m sovereign_compute.collection_cli --help
```

Choose an unused contract number and an item ID from 1 to 1024. Prepare the metadata and the text describing the granted rights. Keep the exact bytes available to recipients. Calculate a commitment to each file locally.

```sh
python -m sovereign_compute.collection_cli pin-document metadata.json
python -m sovereign_compute.collection_cli pin-document rights.txt
```

Save a catalogue like the following as `catalogue.json`. Replace the two placeholders with those command outputs. The document convention used here joins the lowercase SHA-384 and SHA3-384 digests of the original bytes with a colon. Binary and UTF-8 documents use the same procedure. Include every item that the signing participant should recognize. A hash proves integrity under this convention. The issuer must establish the actual content, permissions and legal rights separately.

```json
{
  "schema": "sovereign.open-collection.v2",
  "collection": "workshop",
  "items": {
    "1": {"metadata": "<metadata commitment>", "rights": "<rights commitment>"}
  }
}
```

Select a history directory containing `genesis.json` and the `seals/` directory. Supply `pins.json` from a trusted source. It contains the expected `chain_id`, `height`, `tip` and state `root`. A pin copied from the same untrusted archive only tests reproducibility. Use a private inbox owned by the wallet user. The following Bash example prepares an installation under contract 1 with the already enrolled test account `issuer`. Replace all example accounts and paths with those in your test network.

```sh
COLLECTION_ARGS=(--history ./history --pins ./pins.json --catalogue ./catalogue.json --contract 1)
python -m sovereign_compute.collection_cli deploy "${COLLECTION_ARGS[@]}" --actor issuer --inbox ./wallet-inbox
sovereign-wallet --proposal-inbox ./wallet-inbox --launch
```

Select the same network and account in the configured wallet. Open **Send → Compute applications → Companion proposals**. Inspect the exact module or operation, asset terms and native fee before signing. The wallet replays the preview against its own head. Sign and submit through the normal wallet, wait for certified inclusion, refresh the trusted history and pins, then prepare the next operation. These commands create individual unsigned proposals. If you use `--output proposal.json` instead of `--inbox`, the file can be delivered later with `sovereign-handoff --inbox ./wallet-inbox proposal.json` while the pinned head remains current.

```sh
python -m sovereign_compute.collection_cli define "${COLLECTION_ARGS[@]}" --actor issuer --asset 1 --kind lot --amount 100 --inbox ./wallet-inbox
# Refresh the history and pins after each separately approved operation.
python -m sovereign_compute.collection_cli mint "${COLLECTION_ARGS[@]}" --actor issuer --asset 1 --to buyer --amount 20 --inbox ./wallet-inbox
python -m sovereign_compute.collection_cli inspect "${COLLECTION_ARGS[@]}" --asset 1 --holder buyer --delegate operator --output balance.json
```

| Command | Account and quantity |
| --- | --- |
| `define` | Issuer chooses `--kind lot`, `unique` or `credential`. `--amount` is a lifetime mint ceiling. The last two kinds use 1. |
| `mint` | Issuer issues to `--to` within remaining lifetime issuance. Burning keeps the lifetime counter intact. |
| `transfer` | Holder is the actor. Specify `--to` and `--amount` for a lot or unique item. |
| `increase`, `decrease`, `clear` | Holder specifies `--delegate`. Lots use amount deltas. Clear takes no amount. Unique items take one approved delegate, which the holder can clear. |
| `transfer-from` | Delegate is the actor. Supply `--holder`, `--to`, and `--amount` under the current allowance. Unique-item transfer clears its delegation. |
| `burn` | Holder retires its own lot quantity or unique item. |
| `revoke` | Issuer revokes the bound credential at `--holder`. |
| `inspect` | Supply `--holder` and optionally `--delegate`. Read the certified balance, lifetime cap and issuance, live supply, catalogue commitment and document references. |

The exported position includes proofs of the contract record and the account-to-numeric-ID mappings for the named holder and any selected delegate. A recipient can reconstruct the exact balance and allowance offline with an independently trusted head, the original catalogue and the intended asset identity. The verifier recalculates these values from certified pages.

```sh
python -m sovereign_compute.collection_cli verify --proof balance.json --pins ./trusted/pins.json --catalogue ./catalogue.json --contract 1 --asset 1 --holder buyer --delegate operator
```

Record the issuer’s upgrade authority in the application terms. The standard recognizer checks the original template and epoch 1. A later native module upgrade requires reassessing rights, code and client support. The catalogue binds document commitments. The certified storage records each declared form, its cap, minting and ownership. Verify the full arrangement before granting or acquiring rights.

## Créer et vérifier une collection

Installez l’option `compute` de la version choisie. Préparez les fichiers de métadonnées et de droits, calculez leur empreinte avec `pin-document`, puis inscrivez les deux résultats dans le catalogue. L’identifiant d’un actif comprend la chaîne, le contrat et l’identifiant de l’élément. Une même appellation peut désigner plusieurs actifs. Les droits juridiques et la disponibilité des documents exigent leurs propres justificatifs.

Obtenez les engagements de chaîne, de bloc, de hauteur et d’état auprès d’une source fiable. Préparez le déploiement avec `deploy` et la boîte privée `--inbox`. Dans le portefeuille, sélectionnez le même compte et le même réseau, puis **Envoyer → Applications Compute → Propositions du compagnon**. Relisez l’opération, les engagements et les frais natifs. Signez et soumettez dans le portefeuille. Attendez la certification, actualisez l’historique et les engagements avant l’opération suivante.

Déclarez chaque ID avec `define` et son plafond d’émission. Choisissez `lot` pour des unités fongibles, `unique` pour un exemplaire transférable ou `credential` pour une attestation liée à son titulaire. L’émetteur utilise `mint` pour émettre. Le titulaire utilise `transfer` pour transférer, `increase` pour autoriser un délégué, `decrease` pour réduire une limite fongible et `clear` pour la révoquer. Le délégué utilise `transfer-from` en indiquant le titulaire et le destinataire. Le transfert d’un exemplaire unique annule sa délégation. `burn` retire des unités détenues par le signataire. `revoke` permet à l’émetteur de retirer une attestation. Le plafond d’émission initial demeure en vigueur.

Pour vérifier un solde nominatif, utilisez `inspect` avec l’historique et les engagements fiables. Le rapport exporte les preuves de la page du contrat et des identités numériques du titulaire et du délégué sélectionné. Un destinataire peut exécuter `verify` hors ligne avec ses propres engagements fiables pour recalculer le solde et l’autorisation. La reconnaissance de la version 2 exige le modèle initial à l’époque 1. Consignez les pouvoirs de mise à niveau de l’émetteur et réexaminez toute nouvelle version. Le rapport distingue l’offre cumulée, l’offre encore en circulation pour cet élément, le solde et la délégation éventuelle. Les quantités d’actifs et les frais de réseau utilisent des unités distinctes.
