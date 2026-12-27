# Portable recovery for RC7 · Reprise du portefeuille TEST

**Unsigned Linux TEST companion. For disposable wallets and local 127.0.0.1 research profiles only.**
This separate command accepts the exact RC7 wallet wheel distributed with the [offline kit](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-omega-8.8.8rc7-offline-test). Extract the wheel from its software directory. Keep the original wallet closed. The ordinary key-only backup cannot carry unresolved payments. An exported snapshot covers one vault and all retained reservations on the selected network through export time. It cannot coordinate two writable devices or cover later submissions. No signed transaction is exported.

**Complément Linux TEST non signé. Utilisez uniquement des portefeuilles jetables sur le réseau de recherche local.**
Prenez le fichier wheel RC7 dans le dossier software de la trousse hors ligne. Fermez le portefeuille d’origine. Une ancienne sauvegarde de clés ne contient pas les paiements en attente. Chaque exportation comprend un coffre et les réservations de tout le réseau sélectionné à cet instant. Elle ne couvre ni les envois ultérieurs ni deux appareils actifs en même temps. Aucune transaction signée n’est exportée.

## Install / Installation

Use Linux x86-64, CPython 3.12 with venv, OpenSSL 3.5+ and libsodium. Put both wheels and the companion's SHA256SUMS in a private directory. Check the digest against the hosted build log.
Vérifiez les empreintes avec le journal de compilation. Placez les deux fichiers wheel et le manifeste du complément dans un dossier privé.

```sh
set -eu
umask 077
unset PYTHONPATH
base=cryptogenesis_omega_constitutional_test-8.8.8rc7-py3-none-any.whl
printf '%s  %s\n' 7e0c2d9f436876d6e5035138d6d1923edeaf324caf235c09a81cf601cca0643b "$base" | sha256sum -c -
sha256sum -c SHA256SUMS
python3.12 -m venv trial
trial/bin/python -Im pip install --no-index --no-deps --no-compile "$base" sovereign_rc7_recovery_test-8.8.8rc7.post1-py3-none-any.whl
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
