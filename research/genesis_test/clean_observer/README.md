# Recover an older receipt from an empty store

A working observer can have the right balance and still lack the block that
proves a particular payment. This offline TEST drill keeps that payment on
hold until the reader has the original history. It has no submission path.

## Reproduce

Use the independently reviewed Constitutional TEST wheel in a fresh Python
3.12 environment with the compute extra and OpenSSL 3.5. Set `PY` to that
environment's Python. Check the wheel and input commitments through your
trusted distribution channel before running the drill. Do not take the
expected SHA-256 from the copy being checked.

* For [authority recovery](../../../qualification/native_authority_recovery/README.md),
  use the public certification folder, the separately retained
  `retained-pins.json` and its original SHA-256. The incoming seat succeeds
  the outgoing validator at height 2 while 15 test units remain in escrow.
* For the [interrupted browser payment](../../../docs/WALLET-BROWSER.md),
  use the 15-round public evidence folder, the separately retained journey
  report and that report's original SHA-256. The browser recorded one
  submission. Its payment is at height 3, before the height 4 checkpoint.

Run the relevant command from the repository root. The following library
path is for Linux x86-64. Use the matching library on other systems.

```sh
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
check=research/genesis_test/clean_observer/recover.py
"$PY" -IB "$check" authority "$SEALED" "$PINS" "$PINS_SHA256"
"$PY" -IB "$check" browser "$PUBLIC" "$REPORT" "$REPORT_SHA256"
```

The parent verifies the complete certified history. Each phase starts a
new Python interpreter on the same host.

1. **Restore** starts with an empty directory, trust settings, a witnessed
   snapshot and successor certificates. It must match the full replay's
   state root, tip and supply. The prior receipt remains unavailable.
2. **Backfill** simulates a connection loss before the first block arrives
   in descending order. The partial history must roll back. A complete
   retrieval must prove one copy of the original transaction without
   changing the certified head.
3. **Reopen** uses the restored database and original trust settings after
   the portable inputs have been moved out of the reader's paths. It must
   return the same receipt and occurrence count.

The check uses historical witness times. The authority exercise uses the
signed issuance time. The browser exercise uses the original observation
times. Neither proves current availability, independent custody, elapsed
uptime or physical host replacement. A failed verification cannot authorize
another payment. Retain the original reference and resolve the discrepancy.

## Reprendre la vérification en français

Le premier lecteur retrouve l’état certifié à partir d’un dossier vide.
En l’absence du bloc initial, le paiement reste en attente. Le deuxième
lecteur vérifie l’annulation de la récupération partielle puis retrouve
une seule occurrence du paiement. Le troisième confirme le même reçu
après réouverture de la base locale. Aucun envoi ni aucune signature.
Les trois processus utilisent un seul hôte et des preuves historiques.
