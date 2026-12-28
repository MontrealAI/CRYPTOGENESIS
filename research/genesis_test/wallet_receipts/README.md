# Reconcile an original native payment · Rapprocher le paiement initial

Use this offline reader after an uncertain TEST response or a machine change. It cannot submit, release a reservation, authorize a network or declare a constitutional case accepted. Keep the original journal and transaction ID. Unknown, absent, stale and conflicting results all require HOLD. Preserve conflicting records for confidential review. Never retry the unresolved LIGHT request.

## Inputs

Use a clean authenticated installation and a private, read-only copy of public TEST evidence. No wallet, decryption password, private keys or gateway credentials are inputs. Obtain the review commitment separately from the history provider. Check its authority, release provenance, time source, TEST identity and original user approval before relying on any output. Do not take a new pin from the mirror being checked.

The evidence directory has genesis.json, witness-policy.json, checkpoint.json and the native seals/ store starting at height 1. The separately reviewed JSON has these exact fields.

| Field | Value |
| --- | --- |
| chain_id | Native chain commitment |
| genesis | SHA-256 of canonical Genesis JSON |
| policy | Native witness policy digest |
| height, tip, root | Ending height, native block ID and native state commitment from the independently retained head |
| payment | Object with id, height, block_id, sender, recipient, amount, fee and nonce. Bind the original transaction ID and terms to the first certified inclusion. |

Use native integers in the input. The external pin is lowercase SHA-256 of the canonical review JSON without a trailing newline. The report formats balances in decimal strings. In a private working directory run the installed Python interpreter with the absolute path to this script.

```sh
python -IB "$READER/reconcile.py" "$PUBLIC_HISTORY" "$REVIEW" "$INDEPENDENT_PIN"
```

The default path requires a current authenticated checkpoint at the exact terminal head, with freshness checked again after replay. The explicit --historical mode only checks a historical checkpoint at its original issuance time and the approved native prefix through the retained terminal head. It makes no assertion about current witness coverage. Neither mode proves exclusivity of key custody, absence of a competing fork, service availability, authority to migrate or uniqueness of user intent under different transaction IDs.

The reader checks a plain native transfer in a transfer-only inclusion block. Concurrent transfers in the block are accounted for together. The sender, recipient and collector must differ. Other fee schemes, mixed inclusion blocks and contracts require their own reconciliation. A transfer receipt cannot establish execution success, a refund, ownership of an underlying right or authority to spend again. Compare the same transaction, original block and pre-payment policy across independently authenticated snapshots. Reconcile later policy changes against separately accepted records.

Exercise the checker from the repository root in the native TEST environment. The local test creates one temporary in-process chain using the existing wallet fixture.

```sh
python -B -m unittest discover -s research/genesis_test/wallet_receipts -v
```

## Français

Utilisez une copie privée des seules preuves publiques et une installation authentifiée. Vérifiez séparément la provenance du logiciel, le réseau TEST, la politique des témoins, les conditions autorisées et l’empreinte du dossier. Ne communiquez aucune clé ni phrase secrète. Conservez le journal et la référence initiale. En cas de doute, de conflit ou d’absence de preuve, suspendez l’action et préservez toutes les observations. Ne renvoyez jamais la demande LIGHT en attente.

La commande normale exige un point de contrôle actuel et authentifié au bloc final. L’option --historical vérifie une archive à la date d’émission du point de contrôle, sans présumer de sa validité actuelle. Ce lecteur rapproche un transfert simple, les soldes, les frais et les numéros de séquence. Les contrats, le parrainage et les blocs mixtes nécessitent une analyse distincte. Comparez le reçu original et le bloc d’inclusion après la reprise. Aucune commande ne signe une opération, ne l’envoie ou n’autorise l’ouverture du réseau.
