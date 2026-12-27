# SOVEREIGN Ω · TEST operator consoles / Consoles TEST

**Locked preview.** This package runs two local consoles. Each records its own STOP across container recreation. Neither console mounts a runner, holds signing keys, serves a wallet, creates a Genesis or changes a ledger. The web controls cannot launch or recover a network. No cloud hosts are provisioned or stopped.

**Aperçu verrouillé.** Les deux consoles locales conservent chacune leur consigne d’arrêt après la recréation des conteneurs. Aucune ne charge de moteur, ne garde de clés de signature, ne sert de portefeuille, ne crée de Genèse ni ne modifie de registre. Les commandes Web ne peuvent démarrer ni rétablir un réseau. Aucun hôte infonuagique n’est créé ou arrêté.

## Install from signed source / Installer depuis la source signée

Use a trusted Linux amd64 host with Git, GnuPG, Python 3.12+, Docker Engine and Compose v2. Ports 8781 and 8782 must be available on loopback. Keep them private. The Dockerfile pins the Python base by digest. Use a trusted bootstrap copy of `bundle.py`, the full independently approved commit and OpenPGP signing fingerprint, and a local keyring with the verified public key. Run at repository root. Omit `--start` for an offline build. Add `--fr` for French links.

Utiliser un hôte Linux amd64 de confiance avec Git, GnuPG, Python 3.12 ou plus récent, Docker Engine et Compose v2. Réserver les ports locaux 8781 et 8782 et ne jamais les exposer. Le fichier Dockerfile fixe l’empreinte de l’image Python. Utiliser une copie vérifiée de `bundle.py`, le commit complet et l’empreinte OpenPGP approuvés séparément ainsi qu’un trousseau local contenant la clé publique vérifiée. Exécuter à la racine du dépôt. Omettre `--start` pour préparer le paquet hors ligne. Ajouter `--fr` pour les liens français.

```sh
python3 -ISB qualification/test_fleet/bundle.py \
  --source "$SOURCE" --signer "$SIGNER" --output "$HOME/TEST-console" --start
```

The command checks the commit signature, reads only listed Git blobs, writes a deterministic `TEST-console.tar` with `source.json`, then verifies the installed bytes. Repeating the command requires identical contents. A missing signature, mismatched fingerprint or altered installed file stops installation. Compare two separate outputs with `cmp` to check reproduction. The source record covers these consoles only. It confers no release approval, runner authority, custody or evidence of image reproducibility.

La commande vérifie la signature du commit, lit uniquement les objets Git désignés, produit une archive déterministe `TEST-console.tar` avec `source.json`, puis vérifie les fichiers installés. Toute nouvelle exécution exige des fichiers identiques. Une signature absente, une empreinte différente ou un fichier modifié bloque l’installation. Comparer deux sorties distinctes avec `cmp`. La preuve de provenance se limite aux consoles. Elle ne valide ni une publication, ni un moteur, ni la garde des clés, ni la reproductibilité d’une image.

| TEST | English | Français |
| --- | --- | --- |
| LIGHT · Community 00001 | http://127.0.0.1:8781/ | http://127.0.0.1:8781/?lang=fr |
| Constitutional · v8.8.8 | http://127.0.0.1:8782/ | http://127.0.0.1:8782/?lang=fr |

## Local STOP and recovery / Arrêt local et reprise

On first start, the installer creates separate local tokens. Only their SHA-256 hashes enter the containers. To record an instruction, use the corresponding token from the local file shown in the console. Keep tokens private. The internal name `constitutional-v333` preserves the preview’s existing directory convention. It does not identify a Genesis. The two named volumes are separate.

Au premier démarrage, le programme crée deux jetons locaux distincts. Seules leurs empreintes SHA-256 entrent dans les conteneurs. Pour enregistrer une consigne d’arrêt, utiliser le jeton du fichier local indiqué dans la console. Garder les jetons confidentiels. Le nom interne `constitutional-v333` conserve le nom de dossier de l’aperçu. Il ne désigne aucune Genèse. Les volumes sont distincts.

```sh
cd "$HOME/TEST-console"
python3 -ISB fleet.py status
python3 -ISB fleet.py stop
```

The status command records both volume IDs and STOP flags in the host file `.console-volumes`. A changed volume or a lost STOP previously observed by this host blocks readback. Retain this file with the installation. It cannot detect rollback of both the host record and the volumes. The stop command halts the consoles and retains the volumes. To resume them, rerun the original verified installation command from the repository with the same output directory. Confirm both flags against the prior readback. Preserve the package, runtime directory and named volumes together. If any token or volume is missing, stop and recover the original protected copy. Do not create replacement credentials or delete a volume. The old preview’s manifest variables cannot activate this package.

La commande `status` conserve les identifiants des volumes et les consignes locales dans le fichier hôte `.console-volumes`. Un changement de volume ou la perte d’un arrêt déjà constaté bloque la vérification. Garder ce fichier avec l’installation. Il ne détecte pas un retour en arrière simultané du fichier et des volumes. La commande `stop` arrête les consoles en conservant les volumes. Pour les rétablir, reprendre depuis le dépôt la commande d’installation vérifiée avec le même dossier de sortie. Comparer les deux consignes au relevé précédent. Conserver ensemble le paquet, le dossier `runtime` et les volumes nommés. En cas de perte d’un jeton ou d’un volume, interrompre la reprise et restaurer la copie protégée d’origine. Ne pas recréer de jeton ni supprimer de volume. Les variables de manifeste du premier aperçu ne peuvent activer ce paquet.

## Checks / Vérifications

Run from this directory. The optional GnuPG test creates a disposable signing identity. The optional SQLite drill uses `cryptography` and a disposable key. The Docker check uses a fresh, random Compose project and deletes only its own disposable volumes. Use an isolated Docker host with both ports free.

Exécuter depuis ce dossier. Le test GnuPG facultatif utilise une identité jetable. L’essai SQLite facultatif requiert `cryptography` et emploie une clé jetable. Le test Docker crée un projet Compose au nom aléatoire et supprime uniquement ses propres volumes jetables. Utiliser un hôte Docker isolé où les deux ports sont libres.

```sh
TEST_DISPOSABLE_GPG=1 python3 -B -m unittest -v
node test_console.mjs
python3 -B restore_drill.py
python3 -ISB fleet.py smoke
```

The separate laboratory runner tests in `test_operator.py` and the signer-list comparison in `pair.py` do not establish exclusive signing, engine authenticity, backup recovery, live finality, independent shutdown or cost protection. Keep the original Community history through H5 and later, all 10,000 TEST and unresolved requests intact. Constitutional TEST requires its own approved Genesis and disjoint custody. Never use real SOV.

Les essais du moteur de laboratoire dans `test_operator.py` et la comparaison des listes de signataires dans `pair.py` ne prouvent ni l’exclusivité des signatures, ni l’authenticité du moteur, ni la reprise des sauvegardes réelles, ni la finalité en ligne, ni l’arrêt indépendant, ni la maîtrise des coûts. Préserver l’historique de Community depuis la Genèse, notamment le bloc 5 et ses successeurs, les 10 000 TEST et les demandes en suspens. Le réseau constitutionnel exige sa propre Genèse approuvée et une garde distincte. Aucun SOV réel.

### Interrupted startup / Démarrage interrompu

Use a local Docker Engine over a Unix socket. If Compose starts only part
of the pair or the checks fail, the launcher requests shutdown of the
project and checks container states directly. An unconfirmed stop requires a
fresh `python3 -ISB fleet.py stop` once the local daemon responds. Preserve
the two volumes. Use the same installation directory for all commands. STOP waits for
an in-progress startup before checking Docker. A concurrent startup is
refused. Status reads are serialized to retain the latest observed STOP. These controls affect local preview containers only.

Utiliser le moteur Docker local avec une socket Unix. En cas de démarrage
partiel ou d’échec des vérifications, le lanceur demande l’arrêt du projet
et vérifie directement l’état des conteneurs. Si l’arrêt reste incertain,
relancer `python3 -ISB fleet.py stop` lorsque le moteur répond. Conserver
les deux volumes. Exécuter toutes les commandes depuis le même dossier. STOP attend la
fin du démarrage en cours avant de vérifier Docker. Un démarrage simultané
est refusé. Les lectures sont sérialisées pour préserver le dernier arrêt observé. Ces commandes s’appliquent
uniquement aux conteneurs locaux de l’aperçu.

### Concurrent recovery / Reprise simultanée

The Linux supervisor test uses eight competing processes and one local state
directory. Only the lock holder can resume a runner. A cooperating runner
must keep the inherited directory descriptor open until it exits, including
after parent loss. A different supervisor can record STOP without changing the
owner's intent. Confirm the runner has exited separately. STOP preserves an
unresolved HOLD. These checks cover one filesystem and a disposable process.
Copies on other hosts still require independent signer exclusion. The packaged
consoles remain locked.

L’essai Linux met huit processus en concurrence sur un seul dossier local.
Seul le détenteur du verrou peut reprendre le programme. Le programme doit
conserver le descripteur du dossier jusqu’à sa fin, même si le processus
parent disparaît. Un autre superviseur peut inscrire une consigne d’arrêt
sans modifier la demande initiale. Vérifier séparément l’arrêt effectif.
La consigne préserve tout blocage en attente. L’exclusion des signataires
sur d’autres machines reste à vérifier. Les consoles demeurent verrouillées.
