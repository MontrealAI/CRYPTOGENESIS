# Find an original payment · Retrouver un paiement

**Private, isolated R3.18 TEST only.** A missing response is never a reason to resubmit. This offline reader needs no signing key. It cannot authorize a payment, establish the latest live head, adjudicate authority, or confer acceptance. It does not accept LIGHT, TEST-Y H15, the separate #439 research profile, or real SOV.

**Essai privé R3.18 isolé uniquement.** Si la confirmation manque, ne renvoyez pas le paiement. Cette vérification hors ligne n’exige aucune clé de signature. Elle ne peut autoriser de paiement, confirmer le dernier bloc du réseau actif, trancher une question de compétence ou valoir acceptation. Elle ne s’applique ni à LIGHT, ni à TEST-Y H15, ni au profil de recherche distinct de la demande nº 439, ni aux SOV réels.

## Before you start

1. Follow the [offline installation guide](README.md). Use the exact experimental wheel rebuilt from either authenticated RC9 kit, a trusted Python 3.12 installation with pip, Node 24, OpenSSL 3.5 and the corresponding libraries. Keep the original kits, private review and history unchanged. A standard RC9 installation does not include these rules.
2. Obtain the original 64-character lowercase transaction ID from the saved submission. This is the wallet’s SHA-256 of the **canonical signed envelope**, including every signature. A claim, installment label, amount, recipient, block digest or newly signed envelope is not the original ID.
3. Authenticate the checkpoint digest through an independent trusted channel. A file distributed alongside its own digest cannot establish that trust. Use the original paired `checkpoint.json` with the correct profile or a JSON object containing exactly `origin`, `edition`, `profile`, `height` and `tip`. Choose the corresponding single history folder containing `origin`, `opening-prior` and numbered blocks. The optional repeated `--compare FILE SHA256` checks earlier observations up to the selected height. Never decide between conflicting histories by length.

## Avant de commencer

1. Suivez le [guide d’installation hors ligne](README.md). Utilisez le paquet expérimental exact reconstruit à partir de l’une ou l’autre des trousses RC9 authentifiées, Python 3.12 avec pip, Node 24, OpenSSL 3.5 et les bibliothèques correspondantes. Conservez les trousses, le dossier privé et l’historique intacts. La version RC9 d’origine n’inclut pas ces règles.
2. Retrouvez l’identifiant original de 64 caractères hexadécimaux minuscules dans la demande conservée. Le portefeuille calcule l’empreinte SHA-256 de **l’enveloppe signée dans sa forme canonique**, toutes signatures comprises. Ni la créance, ni le numéro du versement, ni le montant, ni le destinataire, ni l’empreinte d’un bloc, ni une nouvelle signature ne suffisent.
3. Authentifiez l’empreinte du point de contrôle par un canal de confiance indépendant. Une empreinte fournie avec le fichier ne suffit pas. Utilisez le fichier `checkpoint.json` des deux profils et choisissez le bon profil, ou utilisez un objet JSON contenant exactement `origin`, `edition`, `profile`, `height` et `tip`. Sélectionnez son dossier d’historique contenant `origin`, `opening-prior` et les blocs numérotés. Chaque paire facultative `--compare FICHIER SHA256` ajoute un point de contrôle antérieur ou de même hauteur. Ne tranchez jamais un conflit selon la longueur des historiques.

## Run locally · Vérifier localement

From the repository root, use the variables from the installation guide. Set TXID to the saved ID and PIN to the independently trusted checkpoint digest. Choose `inert-comparison-test` only with its own records.

À la racine du dépôt, reprenez les variables du guide d’installation. Utilisez l’identifiant conservé pour TXID et l’empreinte authentifiée séparément pour PIN. Réservez `inert-comparison-test` à ses propres données.

```sh
I=research/operational_sovereignty/installation
PROFILE=constitutional-test
python3 -IBS "$I/test_payment_recovery.py" -v
python3 -IBS "$I/payment_recovery.py" \
  --wheel "$BOX"/build/*.whl --profile "$PROFILE" \
  --history "$RUN/$PROFILE" --checkpoint "$RUN/checkpoint.json" \
  --pin "$PIN" --id "$TXID"
```

The reader verifies the exact wheel and the full installed runtime in a fresh temporary directory. It checks the frozen R3.18 register of 210 clauses, 34 schedules and 163 cases. It replays every block through the checkpoint using the installed native ledger, matches each state and receipt and locates IDs with the wallet SDK. It compares each payment with the ledger’s stored effect or personal payment. Repeating `--id` for different IDs shares one replay. No partial result is released on a failed history check.

L’outil vérifie le paquet exact et tous les fichiers d’exécution dans un nouveau dossier temporaire. Il contrôle le registre figé de 210 clauses, 34 annexes et 163 cas. Le registre natif installé rejoue chaque bloc jusqu’au point de contrôle. L’outil compare les états et les reçus, repère les identifiants à l’aide du module du portefeuille et rapproche chaque paiement du versement ou du paiement personnel inscrit au registre. Plusieurs options `--id` distinctes permettent une seule relecture. Si l’historique ne passe pas la vérification, aucun résultat partiel n’est communiqué.

| Result · Résultat | English | Français |
|---|---|---|
| VERIFIED_AT_PIN | Save the original receipt and compare its terms. Amounts are in atoms. Any outstanding principal and fee allowance are measured at the chosen checkpoint. | Conservez le reçu original et comparez les modalités. Les montants sont en atomes. Le capital restant dû et la marge de frais sont ceux du point de contrôle choisi. |
| UNRESOLVED | No matching signed envelope was found through that height. Check a later authenticated checkpoint. A failed payment has not been established. | Aucune enveloppe correspondante jusqu’à cette hauteur. Vérifiez un point de contrôle ultérieur authentifié. L’échec du paiement n’est pas établi. |
| NOT_A_PAYMENT | The ID corresponds to another certified action. Check the original submission. | L’identifiant correspond à un autre acte certifié. Vérifiez la demande d’origine. |
| HOLD | Keep all evidence intact. Resolve conflicting or unverifiable inputs before drawing a conclusion. | Conservez toutes les preuves intactes. Résolvez les divergences ou les problèmes de vérification avant de conclure. |

Only a complete set of verified payments returns exit code 0. Every other result above returns 3. The field `permission` always remains false. Neither a successful local check nor the register counts prove independent custody, complete clause enforcement, public enrollment or a financial release.

Seul un ensemble de paiements entièrement vérifiés donne le code de sortie 0. Les autres résultats ci-dessus donnent le code 3. Le champ `permission` reste toujours à faux. La réussite locale et le décompte des clauses ne prouvent ni l’indépendance de la garde, ni l’application complète de chaque clause, ni l’inscription publique, ni la mise en service financière.
