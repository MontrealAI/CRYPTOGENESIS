# Synchronous native Prague calls · Appels synchrones avec Prague

## English

The opt-in calibration application uses native signed transactions and reproducibly compiled Solidity source to exercise nested signals between execution frames. At each depth it adds the depth to a private calculation in progress. Every level after the first is a synchronous external EVM call to the same reviewed contract. One native transaction commits the complete sum and the ordered entry and return events atomically.

The caller authorizes both the message gas and a frame budget. The application caps each transaction at 12 frames. The campaign exercises 9, 10, and 12 frames. The 12-frame case emits 12 entries followed by their 12 returns in reverse order. It also exercises a caller budget of eight, a wrong result at the outermost frame, an excessive count, an unauthorized native operator, direct calls to the internal entry and insufficient gas. Each rejected call must preserve every byte of the pre-call application state and emit zero surviving events. The verifier reconciles the signed native fee against payer, collector, every other account and total native supply at each height.

Install the repository’s exact Linux Prague dependencies, retain the reported genesis and checkpoint through a separate trusted channel, and run the verifier against the downloaded genesis and seals. The operator, governor, reviewer and validator signing policies are controlled locally in this campaign. The output records observed gas, complete native fees, per-message signing and certification times and verifier elapsed time. The existing Wasm call-depth limit of eight and the separately staged read workflow keep their respective semantics.

```sh
python -m qualification.prague_frames run /tmp/prague-frames
python -m qualification.prague_frames verify /tmp/prague-frames --pins /trusted/prague-checkpoint.json
node qualification/prague/build.cjs /path/to/pinned/node_modules frames
git diff --exit-code -- qualification/prague/frame-calibration.json
```

## Français

L’application de qualification additionne les profondeurs successives d’un calcul en une seule transaction native signée. Chaque niveau après le premier correspond à un appel EVM externe synchrone vers le même contrat. Les événements d’entrée et de retour permettent de vérifier l’ordre des appels à partir des certificats. Pour douze niveaux, le vérificateur doit observer les douze entrées, puis les douze retours en ordre inverse.

Le signataire fixe une limite de gaz et un budget de profondeur. L’application autorise au maximum douze niveaux par transaction. La campagne exerce neuf, dix et douze niveaux et vérifie le refus d’un budget de huit, d’un résultat erroné, d’un nombre excessif de niveaux, d’un opérateur sans autorisation, d’un appel direct au point d’entrée interne et d’un message dépourvu du gaz requis. En cas de refus, aucun changement d’état ni événement de l’application ne doit subsister. À chaque hauteur, le vérificateur rapproche les frais, les comptes et l’offre native. Les limites du moteur Wasm et du parcours séquencé restent applicables dans leurs profils respectifs.

Les commandes ci-dessus utilisent Solidity 0.8.30 et le moteur Prague épinglé. Conservez les références de confiance séparément. La vérification de l’historique certifié n’exige aucune clé de signature. Les durées et les frais publiés concernent cet exercice sans valeur, réalisé par un seul exploitant.
