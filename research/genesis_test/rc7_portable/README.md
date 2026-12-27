# Portable recovery for RC7 · Reprise du portefeuille TEST

**Unsigned Linux TEST companion. For disposable wallets and local 127.0.0.1 research profiles only.**
The [Linux recovery workflow](../../../.github/workflows/rc7-portable-transfer.yml) rebuilds the original RC7 TEST wallet and packages both wheels together. Close the original wallet before exporting. The ordinary key-only backup cannot carry unresolved payments. An exported snapshot covers one vault and all retained reservations on the selected network through export time. It cannot coordinate two writable devices or cover later submissions. No signed transaction is exported.

**Complément Linux TEST non signé. Utilisez uniquement des portefeuilles jetables sur le réseau de recherche local.**
L’archive de reprise contient les deux fichiers wheel, dont le portefeuille RC7 reconstruit à partir de sa révision d’origine. Fermez le portefeuille d’origine. Une ancienne sauvegarde de clés ne contient pas les paiements en attente. Chaque exportation comprend un coffre et les réservations de tout le réseau sélectionné à cet instant. Elle ne couvre ni les envois ultérieurs ni deux appareils actifs en même temps. Aucune transaction signée n’est exportée.

## Install / Installation

Use Linux x86-64, CPython 3.12 with venv, OpenSSL 3.5+ and libsodium. Extract the rc7-linux-portable-unsigned-TEST download into a new private directory. Check both wheel hashes against this guide at the exact reviewed GitHub revision. Use the commands below from that directory.
Extrayez l’archive dans un nouveau dossier privé. Vérifiez les deux empreintes indiquées dans ce guide à la révision GitHub examinée. Exécutez les commandes depuis ce dossier.

```sh
set -eu
umask 077
unset PYTHONPATH
base=cryptogenesis_omega_constitutional_test-8.8.8rc7-py3-none-any.whl
printf '%s  %s\n' 7e0c2d9f436876d6e5035138d6d1923edeaf324caf235c09a81cf601cca0643b "$base" | sha256sum -c -
extra=sovereign_rc7_recovery_test-8.8.8rc7.post3-py3-none-any.whl
printf '%s  %s\n' 7fb23e6214c843f09ccff00ab867ec090da06764ac3d20e859ca00535c03f29f "$extra" | sha256sum -c -
sha256sum -c SHA256SUMS
python3.12 -m venv trial
trial/bin/python -Im pip install --no-index --no-deps --no-compile "$base" "$extra"
trial/bin/sovereign-rc7-recovery --check
```

## Move one stopped local TEST vault / Transférer un coffre TEST fermé

Set OLD to the absolute path of the stopped native RC7 disposable wallet and NAME to the vault name. Use a fresh private destination outside OLD. Enter its passphrase only at the private prompt. If the local checkpoint is stale, preserve the source and wait for authenticated history. Never retry an unresolved payment.
OLD désigne le dossier absolu du portefeuille RC7 d’essai fermé et NAME le nom du coffre. Utilisez un nouveau dossier privé distinct. Saisissez la phrase secrète uniquement à l’invite privée. Si le point de contrôle a expiré, conservez la source et attendez un historique authentifié. Ne renvoyez aucun paiement en attente.

```sh
trial/bin/sovereign-rc7-recovery --export-from "$OLD" --vault "$NAME" --output "$PWD/transfer.json"
trial/bin/sovereign-rc7-recovery --data-dir "$PWD/replacement" --launch
```

Connect to the same pinned network, sync history and restore transfer.json under **Vault**. Compare IDs in **Activity** before proceeding. Only a locally certified receipt and a current checkpoint allow explicit removal. Later backups are available directly under **Vault**. Keep using the dedicated command and directory. The original RC7 application cannot read imported reservations. Never import operational material or use this for the outstanding LIGHT grant.

Connectez le même réseau vérifié, synchronisez l’historique puis restaurez transfer.json dans **Coffre**. Comparez les identifiants dans **Activité**. Le retrait manuel exige un reçu certifié localement et un point de contrôle à jour. Pour les prochaines sauvegardes, utilisez **Coffre**. Gardez la commande et le dossier dédiés. L’application d’origine ne lit pas ces réservations. Ne transférez aucun secret opérationnel et ne touchez pas à la demande LIGHT en attente.

## Keep the directory intact / Conserver le dossier complet

**EN** · This version accepts earlier encrypted portable exports. It refuses older companion directories because they have no independent list of expected reservation files. Keep the original installation and all backups. Transfer a complete, verified export into a fresh directory. If any earlier reservations are uncertain, stop and reconcile the original payment IDs before sending.

If the same ID is already in the native outbox, the imported reservation is kept independently. Verified removal clears the native copy first and then the restored hold. If you used post2, reimport the original complete encrypted export to restore any omitted overlaps. Check the original IDs before sending.

After an import, the directory marker records a digest for each network’s restored reservations. If either file disappears, the copy is stale or an import stops between updates, keep all files. Sending stays on hold for that network. Never delete or edit the marker to clear a hold. This local check cannot detect a rollback of the whole directory or recover omitted native payments.

**FR** · Cette version accepte les anciennes exportations portables chiffrées. Elle refuse les anciens dossiers du complément qui ne contiennent pas de liste indépendante des fichiers attendus. Conservez l’installation et les sauvegardes d’origine. Importez une exportation complète et vérifiée dans un nouveau dossier. En cas de doute, vérifiez les identifiants des paiements d’origine avant tout envoi.

Même si la boîte d’envoi contient déjà le même identifiant, la réservation importée est conservée séparément. Après vérification, le retrait supprime d’abord la copie native, puis la réservation importée. Si vous utilisiez post2, réimportez l’exportation chiffrée complète d’origine pour rétablir les éventuelles réservations omises. Vérifiez les identifiants d’origine avant tout envoi.

Après une importation, le marqueur du dossier conserve une empreinte des réservations restaurées pour chaque réseau. Si un fichier disparaît, si la copie est périmée ou si une mise à jour est interrompue, conservez tous les fichiers. Les envois restent bloqués pour ce réseau. Ne supprimez et ne modifiez jamais le marqueur pour lever un blocage. Ce contrôle local ne détecte pas le retour à une ancienne copie du dossier complet et ne récupère pas les paiements natifs omis.
