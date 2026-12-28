# RC9 TEST · Linux wheel replay / Relecture sous Linux

Use a clean reviewed checkout and the [pinned TEST build](../../research/genesis_test/constitutional_testnet/INSTALLED.md). Follow section 1 through wheel hash verification. Set WHEEL to the absolute path of the new RC9 TEST wheel. The following lab uses a fresh private directory. Do not point it at a service, retained credentials or operational state.

Utiliser un dépôt propre et la compilation TEST indiquée à la section 1 du guide. Vérifier l’empreinte et définir WHEEL comme chemin absolu du paquet RC9 TEST. Le laboratoire crée un environnement privé. Ne jamais utiliser les clés, les services ou les données d’exploitation.

```bash
set -eu
umask 077
work=$(mktemp -d)
kit=$PWD/scripts/test_forks
bash "$kit/install402.sh" "$WHEEL" 4e011b1d3fb3ac2762f7893d18d838850de55a5e2c8958ac8ed3c884b1d61ea5 "$work/test"
"$work/test/bin/python" -I "$kit/fresh.py" "$work/chain"
cp "$work/chain/pin.json" "$work/anchor.json"
"$work/test/bin/python" -I "$kit/fresh.py" "$work/chain" --pin "$work/anchor.json"
```

The installed ledger loads only the lab harness from the checkout. Installing the older Ethereum package beside the ledger masks the successor package. The installer places historical requirements on a dedicated path. The isolated worker skips that path and checks its own tree. With the extracted four-history #402 evidence directory in EVIDENCE, run `bash "$kit/replay402.sh" "$work/test" "$EVIDENCE"`. Authenticate each checkpoint separately for independent trust.

Le registre provient du paquet installé et le banc d’essai du dépôt. Les dépendances historiques disposent d’un chemin distinct pour éviter de masquer le nouveau moteur. Le contrôle local confirme la cohérence des données. Authentifier séparément chaque point de contrôle. Aucun déploiement sur le réseau réel.
