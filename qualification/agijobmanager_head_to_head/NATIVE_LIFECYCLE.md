# Native V5 AGIJobManager matched lifecycle

This qualifier replays the application deployment from public genesis and certificates, binds the exact authorized adapted runtime and maps the eight workload roles to native accounts. It checks the 28 calls against the frozen Geth inputs and compares ordered events, application state, liabilities, exact one-micro-unit refunds and native fee conservation. It distinguishes native message gas from Geth transaction gas.

## Prepare and verify with public inputs

Run from the repository with its pinned dependencies installed. The authority must retain the opening checkpoint and runtime binding, and the terminal checkpoint for verification. Obtain their SHA-256 commitments through the qualification evidence. Use a private, empty output directory.

```bash
python -m qualification.agijobmanager_head_to_head.native_lifecycle prepare \
  --history "$PUBLIC" --opening "$OPENING" --opening-sha256 "$OPENING_SHA" \
  --binding "$BINDING" --binding-sha256 "$BINDING_SHA" --output "$UNSIGNED"

python -m qualification.agijobmanager_head_to_head.native_lifecycle verify \
  --history "$PUBLIC" --opening "$OPENING" --opening-sha256 "$OPENING_SHA" \
  --binding "$BINDING" --binding-sha256 "$BINDING_SHA" \
  --terminal "$TERMINAL" --terminal-sha256 "$TERMINAL_SHA" --output "$REPLAY"
```

The public history contains `genesis.json` and `seals/NNNNNNNN.json`. The opening and terminal checkpoint objects contain `chain_id`, `height`, `block_id` and `state_root`. The binding contains the `manager` and `token` addresses, the two raw-runtime commitments under `code_sha256` and the eight `roles` as native account names. The opening checkpoint follows authorized Manager deployment and has zero mock token supply and no outstanding Jobs.

## Execute in authorized disposable custody

Use the exact lab marked isolated and valueless, with existing private role wallets in its operator-controlled `/tmp` directory. Provide the authority's approved unsigned plan SHA-256. Use new journal, terminal and output paths. Execution shares the constructor lock, durably records intent before signing and appends certificates without replacing existing files.

```bash
python -m qualification.agijobmanager_head_to_head.native_lifecycle execute \
  --history "$PUBLIC" --opening "$OPENING" --opening-sha256 "$OPENING_SHA" \
  --binding "$BINDING" --binding-sha256 "$BINDING_SHA" --approved-plan-sha256 "$UNSIGNED_SHA" \
  --custody "$CUSTODY" --journal "$JOURNAL" --terminal "$TERMINAL" --output "$EXECUTION"
```

After interruption, reconcile journal and certified outcomes before any additional authorization. Export public certificates, authorization identifiers and receipts through the qualification record. Keep role wallets in authorized custody. The workload uses explicit employer acceptance and contains an early autonomous-finalization refusal. The elapsed-day operational result and independent administration each require their own evidence.

## Reproduction en français

La commande `prepare` reconstitue le point de contrôle public après le déploiement et produit 28 appels non signés. Le dossier public doit contenir le bloc de genèse et tous les certificats. Les empreintes SHA-256 du point de contrôle, de la liaison des rôles et, lors de la vérification, du point de contrôle terminal doivent provenir du dossier de qualification.

La commande `execute` s'adresse uniquement à l'opérateur autorisé du réseau jetable sans valeur. Elle exige l'empreinte approuvée du plan, prend le verrou exclusif et consigne chaque intention avant la signature. Après une interruption, rapprochez le journal et les certificats avant d'autoriser une autre opération. Les clés restent dans leur environnement de garde.

Exécutez `verify` dans un nouveau processus sans clés. La vérification rapproche les événements avec Geth, les frais natifs, les soldes et les obligations. Elle vérifie les trois votes, les refus, le remboursement d'une micro-unité et la conservation monétaire. L'acceptation explicite par l'employeur et le règlement après une journée réelle correspondent à deux qualifications distinctes.
