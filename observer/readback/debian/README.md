# SOVEREIGN Ω NODE · TEST-Y H15 · Debian

## English

This unsigned local supplement opens the public historical reader through your default browser. The reader is byte-identical to NODE.html from the portable ZIP. It checks TEST history through block 15. No signing key, service, live synchronization or payment authority. The wrapper version identifies only this packaging experiment. Its required maintainer field uses a reserved placeholder.

1. Obtain the package SHA-256 independently and compare it with omega-h15.deb before installing. A checksum delivered alongside a package cannot establish the publisher.
2. On a trusted Debian desktop, open the file in your package manager. Installation normally requires administrator approval. You need xdg-utils and a graphical browser supporting local JavaScript, Web Crypto and Web Workers. If unavailable, use the portable reader directly where supported. Keep browser protections enabled.
3. Open **SOVEREIGN Ω NODE · TEST-Y H15** as a regular desktop user. Wait for 180 signatures and check the example at block 13. For a direct launch open the HTML path below.
4. Keep a verified backup and the original receipt. Compare the Genesis, height and receipt after changing editions. Remove **omega-test-y-h15** using the package manager. Keep any files you exported separately.

## Français

Ce complément local non signé ouvre le lecteur historique dans votre navigateur par défaut. Son contenu est identique, octet pour octet, à celui de NODE.html dans l’archive portative. Le lecteur vérifie l’historique TEST jusqu’au bloc 15. Aucune clé de signature, aucun service, aucune synchronisation en direct ni autorisation de paiement. Le numéro de version désigne uniquement cet essai d’empaquetage. Le champ obligatoire du responsable contient une adresse fictive réservée.

1. Obtenez l’empreinte SHA-256 du paquet par une voie indépendante. Comparez-la à celle du fichier omega-h15.deb avant l’installation. Une empreinte jointe au paquet ne permet pas d’authentifier l’éditeur.
2. Sur un poste Debian de confiance, ouvrez le fichier avec le gestionnaire de paquets. Il faut généralement l’autorisation de l’administrateur. Il vous faut xdg-utils et un navigateur graphique qui accepte JavaScript, Web Crypto et les tâches d’arrière-plan locales (Web Workers). Au besoin, ouvrez le lecteur portatif dans un navigateur compatible. Gardez les protections du navigateur activées.
3. Ouvrez **SOVEREIGN Ω NODE · TEST-Y H15** avec votre compte habituel. Choisissez Français, attendez la vérification des 180 signatures et essayez le bloc 13. Vous pouvez aussi ouvrir directement le fichier HTML indiqué ci-dessous.
4. Conservez une sauvegarde vérifiée et le reçu d’origine. Comparez la Genèse, la hauteur et le reçu après tout changement d’édition. Pour désinstaller le lecteur, supprimez le paquet **omega-test-y-h15** avec le gestionnaire de paquets. Gardez vos fichiers exportés à part.

## Reproduce / Reproduire

Installed reader / Lecteur installé  
`/usr/share/omega-test-y-h15/NODE.html`

Set PUBLIC to the original directory containing Sovereign-Node-H15.zip and Node-Offline.html. Use Python 3, dpkg, dpkg-deb and desktop-file-utils as a regular user.  
Définissez PUBLIC pour désigner le dossier d’origine qui contient ces deux fichiers. Utilisez Python 3, dpkg, dpkg-deb et desktop-file-utils avec un compte ordinaire.

```sh
python3 -IB build.py "$PUBLIC" new.deb
cmp new.deb omega-h15.deb
python3 -IB test.py "$PUBLIC" omega-h15.deb
```

Debian 13 AMD64, private dpkg root. An unprivileged ownership change failed, so the disposable database maps root ownership to the current user. The original host excluded documentation except copyright. The final package keeps the SBOM beside the HTML. Clean install, reinstall, metadata-only upgrade and rollback, removal and purge passed. Both revisions use the same history. Desktop entry validated. The test script does not launch a desktop or browser, exercise a privileged installation or test other architectures.

Debian 13 AMD64, racine dpkg privée. Le changement de propriétaire a échoué sans privilèges. La base temporaire associe donc les fichiers de root au compte courant. Le système omettait la documentation, sauf les avis de droits d’auteur. Le paquet final place l’inventaire des composants à côté du fichier HTML. Installation, réinstallation, mise à jour des métadonnées, retour à la révision précédente, suppression et purge réussis. Même historique pour les deux révisions. Le script valide le lanceur sans ouvrir de session graphique ni de navigateur. Il ne vérifie ni l’installation avec privilèges ni d’autres architectures.
