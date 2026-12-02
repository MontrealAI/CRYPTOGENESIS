# Replay a hosted ceremony offline

Download the public artifact for the desired four- or seven-validator cohort from the recorded GitHub Actions run. In a fresh directory, extract the public `exchange/` messages and `runner-private/{ledger.jsonl,policy.json,summary.json}`. The latter directory name is part of the artifact layout. It contains only public records in this release. No wallet, private key, runner token or network connection is needed for replay.

Obtain the expected native chain ID and witness policy digest through an independently trusted channel. Supply both explicitly. The verifier ignores the artifact's included `pins.json`.

```sh
python -m qualification.hosted_replay extracted-ceremony \
  --chain-id "$TRUSTED_CHAIN_ID" --policy-digest "$TRUSTED_WITNESS_POLICY"
```

The default checks the signed checkpoint against the current clock. For audit of an expired ceremony, pass `--at-unix "$TRUSTED_HISTORICAL_UNIX_TIME"`. Choose a time supported by the historical record and within the witness statement's validity window. The result labels this as a historical check. An archive beside its own pins permits reproducibility only. For the ephemeral CI demonstration one may compare the pins independently against the previously recorded returning-validator job log, while recognizing the common GitHub administrative domain.

A successful verification independently reconstructs the registered genesis and witness policy, authenticates three witness approvals and the full native archive, and matches the three recorded block certificates to the relay votes. It verifies all separately signed participant results, the detached governance fragments, balances, retired family, installation records and reported architectures against the summary. Guest IDs, architecture and installation progress are signed role reports; they cannot establish physical location or operator independence.

## Relecture hors ligne

Télécharger l’archive publique du groupe de quatre ou sept validateurs. Extraire `exchange/` et les trois fichiers publics `ledger.jsonl`, `policy.json` et `summary.json` sous `runner-private/`. Obtenir séparément l’identifiant de la chaîne et l’empreinte de la politique des témoins, puis lancer la commande ci-dessus. Aucune clé privée n’est requise.

Par défaut, le vérificateur contrôle la validité du point de contrôle à l’heure actuelle. Pour un audit rétrospectif, ajouter `--at-unix "$TRUSTED_HISTORICAL_UNIX_TIME"` avec un instant historique établi indépendamment. Le résultat authentifie les trois témoins, les certificats de blocs, les reçus signés de chaque participant et les soldes. Une relecture historique ne rend pas l’ancien point de contrôle valable pour un nouveau client aujourd’hui.

## Hosted scheduling

The hosted registration relay allows up to 15 minutes for the x86 and Arm guests to publish their registration archives. Under the 25-minute job limit, the remaining ten minutes form the intended budget for the signed rounds and evidence collection. Setup also consumes job time. Subsequent relay phases retain their ten-minute individual deadlines. Every required role and the exact attempt still have to match. If a cohort expires, preserve its failed attempt and repeat the full workflow when authorized.

Le relais hébergé accorde jusqu’à quinze minutes pour recevoir les inscriptions des machines x86 et Arm. La limite du travail reste de vingt-cinq minutes, démarrage compris. Chaque rôle requis doit fournir son message pour la même tentative. Un essai local du délai ne qualifie pas la cérémonie hébergée.
