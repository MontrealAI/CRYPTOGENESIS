# Valueless RC.9 publication / Publication sans valeur de la RC.9

RC.9 is reserved for the reviewed canonical release source. The publisher requires the exact `main` push, all enrolled jobs, and the authenticated artifact inventory. Check project review and commissioning decisions before setting `release/sovereign-testnet-v0.1.0-rc.9` to that source. Retain any draft's numeric ID before retrying the exact release. The RC.8 release and the historical verifier instructions remain available at their original tag.

La RC.9 est réservée à la révision canonique examinée. Le flux exige la poussée exacte sur `main`, les travaux inscrits et l’inventaire authentifié des artefacts. Vérifiez l’examen et les décisions de mise en service du projet avant de créer `release/sovereign-testnet-v0.1.0-rc.9` à cette révision. Conservez l’identifiant numérique de toute ébauche avant une reprise de cette publication. La RC.8 et les instructions historiques restent disponibles à leur étiquette d’origine.

## Verify the installed release / Vérifier la version installée

Obtain an independently approved source SHA and manifest SHA-256 in `operator-release-pins.json`. Run the selector from the reviewed checkout against the published, immutable release. Keep the original verification receipts. Then run **Verify published valueless RC on clean machines** at `verification/sovereign-testnet-v0.1.0-rc.9` with that exact source commit. Require the Linux, macOS and Windows jobs to succeed, including their installed-wallet and history checks.

Obtenez séparément la révision approuvée et l’empreinte SHA-256 du manifeste dans `operator-release-pins.json`. Exécutez le sélecteur depuis la révision examinée sur la version publiée et immuable. Conservez les reçus d’origine. Lancez ensuite **Verify published valueless RC on clean machines** sur `verification/sovereign-testnet-v0.1.0-rc.9` avec cette révision exacte. Exigez la réussite sous Linux, macOS et Windows, y compris les vérifications du portefeuille installé et de l’historique.

```sh
python3 scripts/verify_operator_release.py \
  --tag sovereign-testnet-v0.1.0-rc.9 \
  --pins operator-release-pins.json \
  --output operator-rc9-verification
```

[English wallet guide](WALLET-EN.md) · [Guide français](WALLET-FR.md) · [Current commissioning decisions / Décisions de mise en service](OMEGA-ASCENSION.md)
