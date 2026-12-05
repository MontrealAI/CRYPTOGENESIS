# Exact native unit conversion · Conversion exacte des unités natives

## English

The read-only Prague JSON-RPC method `sov_convertUnits` converts between native atomic units and an 18-decimal display quantity for the **same asset**. It reads the asset symbol and native decimals from the genesis authenticated by the selected checkpoint. A SOV genesis with nine decimals uses the integer scale `10^9`. One native atomic unit equals `0x3b9aca00` display units. One whole SOV equals `10^9` native atomic units or `10^18` display units. The response labels the display quantity as SOV. This interface confers no ETH balance, conversion price or right to spend the amount.

Use two positional parameters, the direction and an unsigned hexadecimal quantity of at most 256 bits.

| Direction | Input | Calculation |
|---|---|---|
| `native_to_display` | Native atomic units | Multiply by `10^(18 - native_decimals)`. Refuse a display result above `2^256 - 1`. |
| `display_to_native` | 18-decimal display units | Divide by the same factor. Refuse every nonzero remainder. |

```json
{"jsonrpc":"2.0","id":1,"method":"sov_convertUnits","params":["native_to_display","0x1"]}
```

```json
{"jsonrpc":"2.0","id":1,"result":{"asset_symbol":"SOV","native_decimals":9,"display_decimals":18,"display_unit":"SOV (18 decimal places)","native_atomic_amount":"0x1","display_amount":"0x3b9aca00"}}
```

The reverse request uses `["display_to_native","0x3b9aca00"]` and returns the same two quantities. The reverse request for `0x1` fails with `-32602` on the nine-decimal profile. Invalid quantities, direction and output overflow use `-32602`. A genesis without certified asset metadata returns `-32000`. The method adds a display calculation. Existing `eth_*` methods retain their current semantics. Native ledger limits and post-quantum authorization still govern transactions.

To reproduce against a retained valueless checkpoint, use explicitly trusted genesis and head files and the certified seals.

```sh
python -m sovereign_compute.prague_rpc request --genesis genesis.json --seals seals --head head.json <<'JSON'
{"jsonrpc":"2.0","id":1,"method":"sov_convertUnits","params":["native_to_display","0x1"]}
JSON
```

## Français

La méthode JSON-RPC en lecture seule `sov_convertUnits` convertit les unités atomiques natives en unités d’affichage à 18 décimales pour le **même actif**, et inversement. Le symbole et la précision native proviennent de la genèse authentifiée par le point de contrôle sélectionné. Avec neuf décimales natives, une unité atomique SOV égale `10^9` unités d’affichage. Un SOV entier vaut `10^9` unités atomiques ou `10^18` unités d’affichage. Il s’agit d’un affichage SOV. Aucun solde ETH, cours de change ou droit de dépense n’est créé.

Chaque requête précise le sens et une quantité hexadécimale non signée d’au plus 256 bits. La conversion de retour exige un multiple exact du facteur `10^(18 - native_decimals)`. Tout reste ou dépassement est refusé par `-32602`. Sans métadonnées d’actif dans la genèse certifiée, la méthode retourne `-32000`. Les règles du registre et l’autorisation postquantique des transactions continuent de s’appliquer, ainsi que les conventions existantes des méthodes `eth_*`. La commande ci-dessus reproduit la conversion depuis les fichiers certifiés.
