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
extra=sovereign_rc7_recovery_test-8.8.8rc7.post4-py3-none-any.whl
printf '%s  %s\n' 4e3e90e0ceaebfeae309c1e29a61603ecf5055c5332f7b3dcc6fa7482eb1efff "$extra" | sha256sum -c -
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

**EN** · This version accepts earlier encrypted portable exports. It refuses older companion directories because the previous formats cannot prove that every overlap was preserved. Keep the original installation and all backups. Transfer a complete, verified export into a fresh directory. If any earlier reservations are uncertain, stop and reconcile the original payment IDs before sending.

If the same ID is already in the native outbox, the imported reservation is kept independently. Verified removal clears the native copy first and then the restored hold. If you used an earlier companion, reimport the original complete encrypted export to restore any omitted overlaps. Check the original IDs before sending.

After an import, the directory marker records a digest for each network’s restored reservations. If either file disappears, the copy is stale or an import stops between updates, keep all files. Sending stays on hold for that network. Never delete or edit the marker to clear a hold. This local check cannot detect a rollback of the whole directory or recover omitted native payments.

**FR** · Cette version accepte les anciennes exportations portables chiffrées. Elle refuse les anciens dossiers du complément car les anciens formats ne permettent pas de confirmer la conservation de toutes les réservations en double. Conservez l’installation et les sauvegardes d’origine. Importez une exportation complète et vérifiée dans un nouveau dossier. En cas de doute, vérifiez les identifiants des paiements d’origine avant tout envoi.

Même si la boîte d’envoi contient déjà le même identifiant, la réservation importée est conservée séparément. Après vérification, le retrait supprime d’abord la copie native, puis la réservation importée. Si vous utilisiez une version antérieure, réimportez l’exportation chiffrée complète d’origine pour rétablir les éventuelles réservations omises. Vérifiez les identifiants d’origine avant tout envoi.

Après une importation, le marqueur du dossier conserve une empreinte des réservations restaurées pour chaque réseau. Si un fichier disparaît, si la copie est périmée ou si une mise à jour est interrompue, conservez tous les fichiers. Les envois restent bloqués pour ce réseau. Ne supprimez et ne modifiez jamais le marqueur pour lever un blocage. Ce contrôle local ne détecte pas le retour à une ancienne copie du dossier complet et ne récupère pas les paiements natifs omis.

## After an interruption / Après une interruption

**Restore** — If the app closed while importing, open the same private directory and sync the same network. Select the **same encrypted export** and the **same destination name** in Vault. Restore it once. A newer export, a different name or an incomplete set cannot finish that interrupted step. Compare the pending IDs with your original records before doing anything else. Restoring a backup never sends a payment.

**Verified removal** — If the app closed while removing a verified local copy, sync history. The wallet can finish that earlier request only if the prior file is intact and the same receipt is locally verified again. It must retain every other reservation. If any warning remains, stop, preserve the directory and recover from independent records. Do not edit the files or resend a transaction.

**Restauration** — En cas d’interruption, rouvrez le même dossier privé et synchronisez le même réseau. Dans Coffre, choisissez le **même fichier chiffré** et le **même nom de destination**. Relancez uniquement la restauration. Une nouvelle exportation, un autre nom ou un dossier incomplet ne permettent pas de terminer cette étape. Comparez les identifiants en attente aux données d’origine. La restauration n’envoie aucun paiement.

**Retrait d’une copie vérifiée** — En cas d’interruption, synchronisez l’historique. Le portefeuille peut terminer le retrait déjà demandé si le fichier antérieur est intact et que le même reçu est de nouveau vérifié localement. Les autres réservations restent en place. Si un avertissement persiste, arrêtez et conservez le dossier pour le rapprochement. Ne modifiez aucun fichier et ne renvoyez aucune opération.
