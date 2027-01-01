# SOVEREIGN Ω NODE v8.8.8 ∞ • Internet TEST

**English** · Authenticate the unsigned ZIP using the digest obtained independently, then extract it into a fresh folder. Open NODE.html. Choose Verify online to retrieve missing public records or Open offline copy for the original signed TEST-Y checkpoint. The H15 browser and Node.js 24 tools are keyless. They do not track later blocks. Your public record cache can be cleared. Never submit a second payment because a receipt is missing.

To follow a changing, controller-approved native TEST profile, install the included Linux client. Use Python 3.12, OpenSSL 3.5 or later, libsodium, SQLite and cryptography 42 or later. Obtain SETTINGS and the independent PIN separately. INSTALL must be new. DATA is a private directory you control. Preserve it between restarts. The graphical console controls only this read-only follower. Launch it again with the same arguments to return. Close it with Ctrl+C. Pause the process before backing up DATA. Rehearse in a separate directory before an upgrade. Do not move a signing identity.

**Français** · Avant d’extraire ce ZIP non signé dans un nouveau dossier, vérifiez son empreinte obtenue séparément. Ouvrez NODE.html. Choisissez Vérifier en ligne pour récupérer les pièces publiques manquantes ou Ouvrir la copie hors ligne pour vérifier le point de contrôle signé de TEST-Y. Le lecteur H15 et l’outil Node.js 24 n’utilisent aucune clé privée et ne suivent pas les blocs ultérieurs. Vous pouvez vider le cache public. Ne renvoyez jamais un paiement parce qu’un reçu manque.

Pour suivre l’évolution d’un réseau TEST natif autorisé, installez le client Linux inclus. Il faut Python 3.12, OpenSSL 3.5 ou une version ultérieure, libsodium, SQLite et cryptography 42 ou une version ultérieure. Obtenez le profil SETTINGS et son empreinte PIN séparément. Utilisez un nouveau dossier INSTALL et un répertoire DATA privé. Conservez DATA. La console locale commande uniquement ce client en lecture seule. Pour revenir, reprenez la même commande. Pour quitter, appuyez sur Ctrl+C. Arrêtez le processus avant de sauvegarder DATA. Essayez la mise à jour dans un dossier distinct. Ne déplacez aucune identité de signature.

~~~sh
python3 -IB Install.py INSTALL
python3 -IB INSTALL/launch.py doctor
python3 -IB Control.py INSTALL SETTINGS PIN DATA
~~~

Disposable local exercise / Essai local temporaire

~~~sh
python3 -IB INSTALL/launch.py demo
~~~

Node.js 24 · Public TEST-Y H15 / Archives publiques

~~~sh
node Internet.cjs --home CACHE --receipt 352e91686ddb0ad244e843b8bdd6f6845e6d88862f69e4b0cd750287987f31a0
node Internet.cjs --home CACHE --only --export NEW_DIRECTORY
node Internet.cjs --home RESTORED --restore TEST-Y-H15.zip
~~~

Use --mirror https://YOUR-HOST/records/ for a personally approved static HTTPS copy of NEW_DIRECTORY. Use --ipfs with a trusted HTTPS gateway ending in /ipfs/ for raw CIDv1 records. Publish and retain the raw blocks separately before relying on them. --only excludes the two default GitHub paths. --watch retries with backoff and revisits the same fixed checkpoint. Public records only. Exit 0 verifies a prefix or finds a transfer, 2 holds, 3 indicates setup failure and 4 is unresolved. The optional container recipe requires a pinned compatible Node base and a private /state volume owned by uid 1000. No image qualification.

Ajoutez --mirror https://VOTRE-HOTE/records/ pour une copie HTTPS approuvée du dossier exporté. L’option --ipfs utilise une passerelle HTTPS de confiance dont le chemin se termine par /ipfs/ et des blocs bruts CIDv1. Il faut publier et conserver ces blocs séparément. L’option --only exclut les deux voies GitHub par défaut. L’option --watch réessaie après un délai croissant et revérifie le même historique. Données publiques seulement. Le code 0 confirme une vérification ou un virement retrouvé, 2 une mise en attente, 3 une erreur de configuration et 4 une recherche sans résultat. La recette facultative de conteneur exige une image Node compatible dont l’empreinte est fixée et un volume /state privé appartenant à l’UID 1000. Image non qualifiée.

### Unattended operation / Suivi sans surveillance

~~~sh
python3 -IB Watch.py INSTALL SETTINGS PIN DATA --receipt ORIGINAL_ID
~~~

Run this instead of the graphical console on a host you control. The follower retries network interruptions. The parent restarts it after an abnormal signal, with increasing delays up to five minutes. A normal stop, interruption, termination or configuration refusal ends the session. Restart the parent after a host reboot with the same settings and state. Never share the state directory between running copies. The observer has no validator duties.

Sur une machine que vous contrôlez, utilisez cette commande à la place de la console graphique. Le client réessaie après une panne réseau. Le processus parent le relance après un signal anormal, avec des délais croissants jusqu’à cinq minutes. Un arrêt normal, une interruption, une demande d’arrêt ou un refus de configuration met fin à la session. Après le redémarrage de la machine, relancez le parent avec les mêmes paramètres et le même dossier. Un seul client à la fois par dossier. Aucune tâche de validation.
