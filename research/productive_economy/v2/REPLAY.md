# Reproduce both trials · Reproduire les deux essais

Use the complete offline edition on a Linux x86-64 host. Start in the extracted folder that contains `product`, `connected014`, `source`, `fly` and `v2`. Obtain the archive hash independently and compare it before using its contents. A matching internal inventory alone cannot authenticate the publisher.

Utilisez l’édition hors ligne complète sur un poste Linux x86-64. Placez-vous dans le dossier décompressé qui contient `product`, `connected014`, `source`, `fly` et `v2`. Avant d’ouvrir les fichiers, comparez l’empreinte de l’archive avec celle que vous avez obtenue d’une source indépendante. Le registre interne ne suffit pas à établir l’identité de l’éditeur.

## Run · Exécuter

The tested environment already had all of the following. The replay downloads nothing. Use a fresh virtual environment with assertions enabled and the pinned wheel installed in it. The isolated worker ignores PYTHONPATH. Use low-latency local storage. Preserve the worker’s isolation and deadline.

L’environnement vérifié comprenait les éléments ci-dessous. La relecture ne télécharge rien. Activez un environnement virtuel propre, sans désactiver les assertions, et installez-y la version indiquée de Wasmtime. Le processus isolé ignore PYTHONPATH. Privilégiez un disque local rapide et conservez l’isolement et le délai d’exécution prévus.

| Component · Composant | Tested version · Version vérifiée |
|---|---|
| Python | CPython 3.12.16, zlib 1.4, bz2, lzma |
| Native libraries · Bibliothèques natives | OpenSSL 3.5.10, libsodium.so.23, libseccomp.so.2 |
| Local tools · Outils locaux | Node.js 24.24.0, Zstandard CLI 1.5.7, sha256sum |
| Wasmtime | 51.0.0, Linux x86-64 wheel, SHA-256 `cb4a48bae3de3c0ca99a67e05debbe4bfe48bea7f25ac71ee42fb3fd681ef93c` |

Adjust the library path to your installation. Stop on any inventory error. Run the following in a shell with the virtual environment active.

Adaptez le chemin de la bibliothèque à votre installation. En cas d’écart dans le registre, interrompez la vérification. Exécutez ces commandes dans l’environnement virtuel actif.

```sh
sha256sum --check --quiet SHA256SUMS &&
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/lib/x86_64-linux-gnu/libcrypto.so.3 &&
python3 -B v2/reproduce.py
```

Progress goes to standard error. Standard output is JSON. Exit code 0 covers only the named checks. Use `--only recovery` for a short first test or `--jobs 5` to run the groups concurrently on a sufficiently provisioned host. A failed group returns a nonzero exit code. Rerun its printed command in the indicated directory. Preserve any adverse result. Avoid concurrent runs when the host is under load.

Les messages de progression sont dirigés vers la sortie d’erreur. La sortie standard contient le bilan JSON. Le code de sortie 0 ne vaut que pour les contrôles indiqués. Ajoutez `--only recovery` pour un premier essai rapide ou `--jobs 5` pour lancer les groupes en parallèle sur un poste suffisamment puissant. En cas d’échec, le code de sortie est non nul. Conservez le résultat et relancez la commande affichée dans le dossier indiqué. Évitez la vérification en parallèle sur un poste déjà très sollicité.

| `--only` | What is checked | Portée du contrôle |
|---|---|---|
| `original` | The 31 public files, H15 signatures, delivery and refusal cases, signed H42 history, original economics and Connected 014 comparisons from the four original archives | Les 31 fichiers publics, les signatures H15, les livraisons et les refus, le registre signé de 42 blocs, les calculs initiaux et les comparaisons Connected 014 à partir des quatre archives originales |
| `successor` | A separate H56 history, both native observers, original C receipt and three invalid settlement lookups | Un registre distinct de 56 blocs, les deux vérificateurs natifs, le reçu d’origine de C et trois recherches de règlement à rejeter |
| `work` | Compare all 37 inputs with the original records. Rebuild the A, B, C and E packets and compare correction, cost and alternative methods. Elapsed and CPU times will vary. Cost sensitivity uses the recorded observations. | Vérifier les 37 fichiers sources. Reconstituer les fichiers de réparation A, B, C et E. Comparer le rétablissement, les coûts et les solutions de rechange. Les temps varient selon le poste. L’analyse de sensibilité conserve les mesures initiales. |
| `recovery` | Independently recover all 138 pairs in JavaScript and reject six adverse cases using only a temporary copy of the three packets and the public inputs | Rétablir les 138 paires en JavaScript et rejeter six cas non conformes à l’aide de copies temporaires des trois fichiers de réparation et des données publiques |
| `economy` | Repeat the synthetic markets, financial audit, strategy tests, stresses and advisory decision with no authorization to spend | Reproduire les marchés synthétiques, la vérification des comptes, les essais stratégiques, les scénarios défavorables et la recommandation sans pouvoir de dépenser |
| `accounting` | Reconstruct both sets of accounts from the records without importing the native engine | Reconstituer les deux comptabilités à partir des pièces d’origine, sans charger le moteur natif |

The earlier H15 virtual machine has [its own instructions](../v1/historical.md). In the original offline kit, use `product/historical.md` from the extraction root. The script checks H15 public evidence without re-executing that earlier machine. It never initiates a settlement, signs a transaction or contacts a network. The H42 and H56 records belong to separate valueless research origins. Neither extends TEST-Y. This replay cannot establish real-world independence or revenue.

La machine virtuelle historique H15 fait l’objet d’[instructions distinctes](../v1/historical.md). Dans la trousse hors ligne d’origine, consultez `product/historical.md` à partir du dossier décompressé. Le programme vérifie les preuves publiques H15 sans relancer cette machine. Il n’amorce aucun règlement, ne signe aucune opération et ne communique avec aucun réseau. Les registres de 42 et de 56 blocs proviennent de deux essais distincts, sans valeur monétaire et sans continuité avec TEST-Y. Cette vérification ne démontre ni l’indépendance réelle des parties ni l’existence de recettes.

## Find the original receipt · Retrouver le reçu d’origine

```sh
python3 -B v2/native/run.py lookup --transaction 02aae6e49a0c24d172ea3406044d5892fc42715ed9bad71f26d0be9850ce03d5
```

Expect H56, worker-1 and 3,500 TEST. A missing confirmation calls for lookup by the full identifier. Never resubmit a payment as a lookup.

Résultat attendu au bloc 56 — compte worker-1, 3 500 TEST. Si la confirmation manque, recherchez le reçu avec l’identifiant complet. Ne relancez jamais le paiement pour en vérifier l’état.

## Git copies · Copies Git

The offline kit already contains the original archive intact. To reconstruct it from a Git checkout, set `P` to `docs/productive-economy-2` on SOVEREIGN or `docs/research/productive-economy-2` on Flywheel. Run only in a clean copy that lacks the ZIP. Consult [native instructions](native/README.md) for the pinned source roots and [work instructions](work/README.md) for restoring missing inputs.

La trousse hors ligne contient déjà l’archive intégrale. Pour la reconstituer à partir d’une copie Git, réglez `P` sur `docs/productive-economy-2` pour SOVEREIGN ou sur `docs/research/productive-economy-2` pour Flywheel. Utilisez uniquement une copie propre sans le fichier ZIP. Consultez les [instructions de relecture native](native/README.md) pour les révisions de référence et le [guide de rétablissement](work/README.md) pour les données manquantes.

```sh
Z=research/productive_economy/v2/native/Native-TEST-56.zip
( set -C; cat "$P/Proof-56.part0" "$P/Proof-56.part1" > "$Z" ) &&
printf '%s  %s\n' 8cd20b08843f7cb860387dc6d88e6ebb0c00e59cf84277520c4e6dc305560fde "$Z" | sha256sum --check
```

## Optional new isolated trial · Nouvel essai isolé facultatif

The following commands are outside the keyless replay. Only use them for a separately authorized disposable TEST origin. Choose an absent output folder. Record the printed checkpoint independently as FRESH_PIN. Its signatures and receipts must differ. A partial run without a terminal pin cannot resume.

Les commandes suivantes ne font pas partie de la relecture sans clé privée. Réservez-les à un nouvel essai TEST éphémère autorisé séparément. Indiquez un dossier qui n’existe pas. Consignez à part l’empreinte finale affichée dans FRESH_PIN. Les signatures et les reçus doivent différer. En l’absence d’empreinte finale, un essai interrompu ne peut pas reprendre.

```sh
python3 -B v2/native/run.py new-test --output "$PWD/fresh"
python3 -B v2/native/run.py replay --input "$PWD/fresh" --pin "$FRESH_PIN"
```
