# Cold restart · Redémarrage à froid

Run from the staged recovery directory on Linux with the prerequisites in [README.md](README.md).
This exercise creates a fresh temporary directory and takes no operator data.
Use a trusted disposable environment. Never supply real wallets, keys or journals.

```sh
python3 -B cold_restart.py
python3 -B -m unittest -v check_cold_restart
```

The provisioning process generates the synthetic credentials, reserves a
simulated interrupted request and creates an authenticated checkpoint. It exits.
The harness removes the temporary source. A new process opens the separate local
key store, verifies the authenticated guard, recovers the encrypted backup and
obtains two fresh dual-family approvals before the previous checkpoint expires.
The final generation must equal three, the simulated 25 TEST request must remain
unknown with retry disabled, and STOP must survive a fresh process. The harness
passes paths only. It never reads or forwards the wrapping key.

The wrapping key exists in a disposable file in cleartext under Linux permissions
0600 within a separate 0700 directory. This deliberately models loss of process
memory inside one trusted OS account. The guard, clock, OS, key directory and
backup must survive. Local locks exclude cooperating workers only. Whole-machine
rollback, adversarial access, loss of the local key store, independent host
replacement, cross-host fencing and operational custody remain untested. The
temporary directory is normally removed on exit. Use an isolated disposable
volume in case of interruption. No live signing, network access, grants or release.

## Français

Depuis le dossier recovery préparé, suivre les prérequis Linux de [README.md](README.md)
et les commandes ci-dessus dans un environnement jetable. Aucun portefeuille,
journal ou secret réel ne doit être fourni.

Le premier processus crée les identités fictives et une attestation, puis se
termine. Le programme supprime sa source temporaire. Un nouveau processus
rétablit la sauvegarde chiffrée et renouvelle les deux approbations avant
expiration. Le journal fictif reste à la génération trois, sans nouvelle demande
de 25 TEST. L’arrêt persiste au redémarrage.

La clé de chiffrement temporaire demeure en clair dans un fichier Linux en
mode 0600 dans un répertoire distinct en mode 0700. Le processus superviseur
ne la lit pas. Un même compte local possède les données. Cet essai suppose
que l’horloge, le verrou, la sauvegarde et la clé sont fiables et disponibles.
Il ne prouve ni l’indépendance des machines, ni la garde infonuagique, ni la
protection contre un retour simultané de tous les fichiers à un état antérieur.
Aucun accès réseau ni règlement réel.
