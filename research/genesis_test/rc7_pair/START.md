# SOVEREIGN Ω · TEST · NODE ∞ + WALLET ∞

**Offline software only · Logiciels hors ligne uniquement**

Use an ordinary Linux x86-64 account with Bash, CPython 3.12 with venv, OpenSSL 3.5 or later and libsodium. Both Python and the system openssl command must use OpenSSL 3.5 or later. Check the ZIP against the separately obtained SHA-256 before extracting it into a new private directory. From the extracted folder choose a fresh absolute destination outside the kit and any checkout. Avoid colons in the path. The first command verifies the files. The second also installs both environments and checks recovery.

Utilisez un compte Linux x86-64 sans privilèges avec Bash, CPython 3.12 et venv, OpenSSL 3.5 ou ultérieur et libsodium. Vérifiez la version d’OpenSSL dans Python et dans la commande système openssl. Avant l’extraction dans un dossier privé neuf, comparez le ZIP à son empreinte SHA-256 obtenue séparément. Depuis le dossier extrait, choisissez une nouvelle destination absolue hors de la trousse et de toute copie du dépôt Git. Évitez les deux-points dans le chemin. La première commande vérifie les fichiers. La seconde installe les deux environnements et contrôle la reprise.

```bash
umask 077
DEST="$HOME/omega-test-pair"
python3 -IB install.py
python3 -IB install.py "$DEST"
```

A successful installation ends with no service running. Require installation.json, a successful exit and no INCOMPLETE marker. Preserve any failed directory for review. NODE v3.3.3 replays a separate historical six-block TEST sample. WALLET 8.8.8rc7 checks a disposable interrupted operation with a local test double. Keep wallet.html and relay.html in the extracted kit. They have no pinned network. Never import live wallets, recovery secrets, validator data or real SOV. Neither sample settles the original LIGHT 25 TEST request. Preserve that request without retry.

À la fin d’une installation réussie, aucun service n’est actif. Exigez le fichier installation.json, une sortie réussie et l’absence du marqueur INCOMPLETE. Conservez tout dossier incomplet pour examen. NODE v3.3.3 relit un exemple historique distinct de six blocs TEST. WALLET 8.8.8rc7 vérifie une interruption simulée. Conservez wallet.html et relay.html dans la trousse extraite. Ces pages ne sont liées à aucun réseau. N’importez aucun portefeuille en service, secret de récupération, dossier de validateur ou SOV réel. Conservez la demande LIGHT de 25 TEST sans la renouveler.

## Optional local checks / Vérifications locales facultatives

In the same shell, verify the archived sample or open a new empty TEST wallet using only its private loopback URL. Stop with Ctrl+C. No public connection or authority is supplied. Keep the data directory on restart.

Dans le même terminal, vérifiez l’exemple archivé ou ouvrez un portefeuille TEST vide avec son adresse locale privée. Arrêtez-le par Ctrl+C. Aucune connexion publique ni autorisation n’est fournie. Conservez le dossier de données au redémarrage.

```bash
OMEGA_HOME="$DEST/sample" bash "$DEST/node/node" verify
"$DEST/wallet/bin/sovereign-wallet" --data-dir "$DEST/empty-profile"
```
