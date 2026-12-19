# SOVEREIGN Ω • TEST 36 • UNSIGNED / NON SIGNÉ

**Private engineering exercise only.** Never install on the existing guest, NODE, workstation or production network. No operational signing authority, guest upgrade, public URL or real value. Verify the exact ZIP through a separately authenticated review channel before running it. The inventory detects changes. It does not authenticate a publisher.

**Essai privé d’ingénierie uniquement.** Ne jamais installer sur la machine virtuelle existante, le NODE, le poste de travail ou un réseau de production. Aucune autorisation de signature, mise à niveau, URL publique ou valeur réelle. Authentifier le fichier ZIP exact par un canal de révision indépendant avant exécution. L’inventaire détecte les modifications sans authentifier l’éditeur.

## Disposable Debian 13 amd64 • Environnement jetable

Use a fresh non-root account in an isolated lab with loopback only. Keep 8873, 8875, 8891 and 8892 free. Supply the approved tools below and an offline npm cache populated for both lockfiles. No package download or installation of system services by the script.

Utiliser un compte sans privilèges dans un laboratoire isolé avec uniquement l’interface de bouclage. Libérer les ports 8873, 8875, 8891 et 8892. Prévoir les outils approuvés ci-dessous et le cache npm hors ligne des deux fichiers de verrouillage. Le script ne télécharge aucun paquet et n’installe aucun service système.

- Python 3.12.16, aiohttp 3.14.5, cryptography 50.0.0, wasmtime 51.0.0, Playwright 1.62.0
- Node.js 24.24.0, npm, OpenSSL 3.5.10, Chromium 158.0.8127.0

After extracting into an empty directory, set CHROMIUM to the absolute path of the verified executable. Après extraction dans un répertoire vide, définir CHROMIUM avec le chemin absolu de l’exécutable vérifié.

~~~bash
cd TEST-UNSIGNED
sha256sum --quiet -c SHA256SUMS
bash rehearse.sh
~~~

Expect 36 distinct transactions, two wallets at 60 and 88 TEST, and a final independent browser verification of receipt 32 with only the local proof mirror. The four temporary seats and two local proof databases are destroyed on exit. The export in live/ contains synthetic public history only. Never import it onto a standing chain. On failure preserve the log privately, stop and inspect. Use a new lab for any new run.

Attendre 36 transactions distinctes, deux soldes de 60 et 88 TEST et la vérification du reçu 32 dans un nouveau navigateur avec le seul miroir local. Les quatre sièges temporaires et les deux bases de preuves locales disparaissent à la sortie. Le dossier live/ contient l’historique synthétique exporté. Ne jamais l’importer dans la chaîne existante. En cas d’échec, conserver le journal en privé, arrêter et examiner. Recommencer uniquement dans un nouveau laboratoire.
