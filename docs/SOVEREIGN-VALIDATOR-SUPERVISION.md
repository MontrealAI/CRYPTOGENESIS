# SOVEREIGN Ω native validator supervision

## English

Use this profile for a new controlled TEST installation with an authenticated operator kit and wheel that both support supervisor notifications. Follow the [Ubuntu commissioning procedure](UBUNTU-TESTNET-SERVICES.md) for the public enrollment files, signing custody, service installation and independent observer.

During staging, pass `--watchdog-seconds` to the installer. Choose an interval above the slowest qualified poll on the target hardware, allowing for notification and scheduling time. The startup timeout is twice that interval with a three-minute minimum. The main service reports readiness after its first completed poll and refreshes the timer after each later successful poll. If a poll stalls, systemd can restart the same local role using its existing signer store. Systemd allows five starts within six watchdog intervals plus one minute. Investigate the original journal and signer if the rate limit is reached.

Exercise a stall and a process restart in the site's controlled TEST rehearsal. Use the independent observer to compare the last certified point before the interruption with the first progressing point after recovery. Use the scheduled backup procedure to preserve the certified history and verify its keyless restoration. The local readiness receipt establishes operation of the validator loop. The observer's separate receipts establish certified progression and recovery.

## Français

Utilisez ce profil pour une nouvelle installation TEST contrôlée avec une trousse d’exploitation et un paquet wheel authentifiés qui prennent tous deux en charge les notifications au superviseur. Suivez la [procédure de mise en service sous Ubuntu](UBUNTU-TESTNET-SERVICES-FR.md) pour les fichiers publics d’inscription, la garde des clés de signature, l’installation des services et l’observateur indépendant.

Lors de la préparation, transmettez `--watchdog-seconds` à l’installateur. Choisissez un intervalle supérieur à l’itération la plus lente mesurée sur le matériel cible, en tenant compte du délai de notification et d’ordonnancement. Le délai de démarrage vaut deux fois cet intervalle, avec un minimum de trois minutes. Le processus principal se déclare prêt après sa première itération complète, puis réarme le chien de garde après chaque itération réussie. Si la boucle se bloque, systemd peut redémarrer le même rôle local avec son journal de signature existant. Systemd permet cinq démarrages sur une fenêtre de six intervalles plus une minute. Si cette limite est atteinte, examinez le journal et le signataire d’origine.

Lors de l’essai TEST contrôlé du site, provoquez un blocage et un redémarrage du processus. Demandez à l’observateur indépendant de comparer le dernier point certifié avant l’interruption au premier point obtenu après la reprise. Utilisez la procédure de sauvegarde planifiée pour préserver l’historique certifié et vérifiez sa restauration sans clés. Le reçu local atteste le fonctionnement de la boucle du validateur. Les reçus distincts de l’observateur attestent la progression certifiée et la reprise.
