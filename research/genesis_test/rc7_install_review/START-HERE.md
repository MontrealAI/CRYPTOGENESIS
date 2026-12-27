# SOVEREIGN Ω NODE ∞ · 8.8.8rc7 · unsigned TEST

**GO for a disposable native validator rehearsal on the tested platform. NO-GO for public commissioning.** No operational keys, original network stores, financial authority, public registration, live URL or automatic cloud actions. Keep this kit separate from LIGHT 00001.

## Start here

Authenticate the outer ZIP digest independently, then extract to a new private directory. Keep the directory unchanged and write results elsewhere. Use an ordinary user on Debian 13 x86-64, CPython 3.12.16, OpenSSL 3.5 with the required native signature providers, libsodium23, SQLite file locking, Unix sockets with peer credentials and IPv4 loopback. Both system libraries must be available under /usr/lib/x86_64-linux-gnu. The upgrade exercise also uses Python venv and ensurepip. Kubo and the pinned Wasmtime wheel are bundled. No downloads are needed.

From the extracted directory run this command once on a clean host.

```bash
python3.12 -ISB START.py rehearse
```

It checks the inventory, installs into a fresh $HOME/omega-rc7-validator, starts the disposable native fleet with external software brokers, exercises automatic restart and replacement, checks private IPFS recovery, stops the peers and exports only public proofs to $HOME/omega-rc7-public. A second disposable network checks the desktop wallet API through its full payment cycle. Keep the reported anchor digest separately. Existing destinations are never overwritten. Use --dest and --output with fresh absolute paths to change the locations. If a failure occurs preserve the files and review it before starting a new exercise. Never lift a STOP or remove journals to get a pass.

**Expected results.** The first JSON report describes the local providers. The fleet reaches height 4 with a replacement validator and one automatic restart. The desktop API test ends at height 3 with duplicate_held true. The command exits after the checks. For long-running role commands and bounds see [the operator guide](README.md). The service commands require an enrolled disposable profile, brokers, continuity data and a separate trust pin. The test fleet creates its own temporary profiles and destroys them on exit. The separate wallet command starts an empty profile. No unattended public operating configuration is authorized or supplied.

| Additional operation | Command |
|---|---|
| Verify the packaged files | `python3.12 -ISB START.py check` |
| Rebuild the inner application offline from the pinned pair and packaged Kubo | `python3.12 -ISB START.py rebuild` |
| Install only, on a new path | `python3.12 -ISB START.py install` |
| Recover the published four-block proof with no signing keys | `python3.12 -ISB START.py recover` |
| Exercise the HTTP wallet API and restart all four peers | `python3.12 -ISB START.py wallet-test` |
| Check signer rotation, competing processes, vote continuity and 240 rule cases | `python3.12 -ISB START.py signers` |
| Test a two-against-two split and a returning peer | `python3.12 -ISB START.py partition` |
| Refuse five damaged or untrusted history inputs | `python3.12 -ISB START.py negative` |
| Rehearse complete fixture shutdown, encrypted backup, fresh install and pending recovery | `python3.12 -ISB START.py cold-restart` |
| Replay both governance histories and interrupt five SQLite commits | `python3.12 -ISB START.py upgrades` |
| Also generate and recheck a new strict Compute-enabled TEST lineage | `python3.12 -ISB START.py fresh-upgrades` |

The checks after installation use the default installation unless given --dest. Cold restart installs two transient copies from the verified application. Its test controller retains a volatile recovery secret and digest list. All generated material stays local to the test host. It can only recreate this disposable fixture. No re-enrollment or migration path for a real signer is implied.

## Français · Installation et vérification

**Feu vert pour une répétition locale avec de vrais processus de validation TEST. Mise en service publique refusée.** Ne jamais importer le bloc 5 de LIGHT, une clé réelle ou un portefeuille financé. Ne pas renvoyer la demande de 25 TEST.

Vérifier séparément l’empreinte du ZIP et extraire les fichiers dans un nouveau dossier privé. Utiliser Debian 13 x86-64, un compte sans privilèges, CPython 3.12.16, OpenSSL 3.5, libsodium23, SQLite, les sockets Unix et la boucle locale IPv4. Kubo est inclus. Les exercices de mise à niveau exigent aussi venv et ensurepip. Aucun téléchargement à l’installation.

Lancer `python3.12 -ISB START.py rehearse` une seule fois depuis le dossier extrait. Le programme vérifie les fichiers et installe le logiciel dans $HOME/omega-rc7-validator. Il démarre quatre validateurs, rétablit un processus, renouvelle les attestations, remplace un validateur, vérifie les reçus et arrête le réseau. Il conserve les preuves publiques dans $HOME/omega-rc7-public. Conserver séparément l’empreinte du point de confiance. La première chaîne atteint la hauteur 4 et la répétition du portefeuille atteint la hauteur 3. Le programme se termine après les contrôles.

Utiliser les modes du tableau ci-dessus. Le mode install installe seulement. Le mode recover restaure une copie sans clés de signature. Le mode cold-restart réinstalle un environnement temporaire et retrouve une opération en attente sans la renvoyer. Le mode upgrades vérifie les deux historiques de gouvernance. Le mode partition vérifie la reprise après une coupure. Les options --dest et --output désignent des chemins absolus distincts. Ne jamais effacer les journaux ou le marqueur STOP pour obtenir un succès.

La documentation [README.md](README.md) détaille les profils. La [matrice](READINESS.md) précise les limites de la démonstration. La garde indépendante et les 72 heures réelles restent à établir. Les clés et les autorisations requises pour la mise en service ne font pas partie de cette livraison.
