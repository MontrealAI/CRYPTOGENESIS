# Certified balance units · Unités de solde certifiées

The Prague checkpoint RPC offers three additional read-only methods. Each uses the selected certified native history, returns the full native chain ID and block commitment, and expresses the amounts in an explicit asset denomination. Conversion affects display only. Existing `eth_getBalance` continues returning native atomic amounts.

| Method | Positional arguments | Result |
| --- | --- | --- |
| `sov_getBalanceUnits` | `address`, `block` | Native asset symbol, native atomic balance and exact 18-decimal display balance |
| `sov_getTokenBalanceUnits` | `caller`, `token`, `holder`, `block` | The token contract's `balanceOf(holder)` and exact 18-decimal display balance |
| `sov_convertTokenUnits` | `caller`, `token`, `direction`, `quantity`, `block` | Exact conversion for the given token, with `atomic_to_display` or `display_to_atomic` |

For a token, the certified contract must report a single 32-byte ABI `decimals()` result in the supported range of 0 through 18. `balanceOf` must also return one 32-byte ABI word. `caller` is an enrolled native account address used only as static call context. These static queries authenticate the exact state and executed token address. They establish what the specific contract reports. Bridge backing, issuer legitimacy and real-asset identity require separate verification. Callers should select the token by its authenticated contract address and chain.

One six-decimal token atomic unit equals `10^12` display units. One nine-decimal native SOV atomic unit equals `10^9` display units. Conversion refuses a nonzero remainder or output outside uint256. Unsupported token precision, unavailable token metadata and stale checkpoint selectors return errors. Native transfer and fee authorization continue through the owner’s native signing path.

Run the focused tests with Python 3.12+, OpenSSL 3.5+ and the pinned provider from `sovereign_compute/prague-requirements.txt`.

```sh
python -m unittest -v tests.test_prague_rpc_units
```

## Français

Les trois méthodes en lecture seule distinguent l’actif natif du contrat de jeton sélectionné. Chaque réponse indique l’identité complète de la chaîne et le bloc certifié. Un SOV natif à neuf décimales et un jeton à six décimales conservent chacun leur unité atomique et leur calcul d’affichage. Une unité du jeton correspond à `10^12` unités d’affichage. Toute conversion non entière ou hors de la plage uint256 est refusée. Les lectures du jeton appellent `decimals()` et `balanceOf` de manière statique. La sélection d’un jeton exige l’adresse authentifiée de son contrat sur la chaîne prévue. La conversion sert à l’affichage et ne déclenche aucun transfert. La commande ci-dessus reproduit les contrôles.
