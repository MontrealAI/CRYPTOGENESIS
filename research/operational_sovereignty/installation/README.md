# NODE ∞ · WALLET ∞ — Offline TEST / Essai hors ligne

**Experimental, unsigned.** Use a trusted checkout of this patch and the separately authenticated private R3.17 review ZIP. Keep the ZIP, generated records and histories outside Git. No external service, daemon, production keys or payment is needed. Preserve the two original RC9 kits as read-only. No existing installation or chain is upgraded.

**Expérimental, non signé.** Partir d’une copie vérifiée de cette modification et du ZIP privé R3.17 authentifié séparément. Conserver ce ZIP, les relevés et les historiques hors de Git. Aucun service externe, démon, paiement ou secret de production requis. Garder les deux trousses RC9 originales en lecture seule. Les installations et chaînes existantes restent intactes.

## R3.17 scope / Portée de R3.17

Check the outer archive, four committed sources and preserved R3.16 input before rebuilding. The installer compares the 162 inherited cases byte for byte, checks the additional case, and verifies both directions of the clause and schedule references. The 81 cases without a mapped trial retain a proposed starting point for review. The register grants no approval. The experimental `omega317` package includes the two reviewer-restoration modules. The ordinary 75-block receipt check and separate restoration trial have different origins.

Vérifiez l’archive, les quatre sources et le dossier R3.16 conservé avant de reconstruire. L’outil compare les 162 cas hérités octet par octet, contrôle le cas ajouté et vérifie les renvois des clauses et annexes dans les deux sens. Les 81 cas sans essai associé conservent une piste d’examen. Le registre ne donne aucune approbation. Le paquet expérimental `omega317` comprend les deux modules de rétablissement du collège d’examen. La vérification des reçus sur 75 blocs et l’essai de rétablissement ont des origines distinctes.

## Rebuild / Reconstruction

Tested locally on Linux x86-64, Python 3.12 with pip, Node.js 24, OpenSSL 3.5 with its matching libcrypto and libsodium. Run from the repository root. Set `REVIEW` to the absolute private ZIP path. Confirm local library paths first. The scripts install into fresh temporary directories with pip offline. They reject an existing output directory.

Essais locaux sous Linux x86-64, Python 3.12 avec pip, Node.js 24, OpenSSL 3.5 avec la bibliothèque libcrypto correspondante et libsodium. Depuis la racine du dépôt, définir `REVIEW` comme chemin absolu vers le ZIP privé. Vérifier le chemin des bibliothèques sur la machine. Les installations temporaires utilisent pip hors ligne. Chaque dossier de sortie doit être nouveau.

```sh
set -eu
umask 077
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
HERE="$PWD/research/operational_sovereignty"
I="$HERE/installation"
KITS="$PWD/docs/test-y/downloads"
BOX=$(mktemp -d)
python3 -IB "$I/test_install_test.py" -v
python3 -IB "$I/install_test.py" build --review "$REVIEW" --kits "$KITS" --out "$BOX/build"
```

### Optional legacy comparison / Comparaison historique facultative

The three historical files are external inputs from the preserved #432 study. Set `PARITY` to that study’s `research/parity` directory containing `matched.py`, `mandate/review.py` and `mandate/examples.py`. The script pins each file before use. The rest of the installation and replay procedure is self-contained with the two kits, private ZIP and this patch.

Les trois fichiers historiques proviennent de l’étude conservée du dossier #432. Définir `PARITY` comme chemin du dossier `research/parity` de cette étude, contenant `matched.py`, `mandate/review.py` et `mandate/examples.py`. Le script vérifie chaque empreinte avant l’essai. Les autres étapes d’installation et de relecture utilisent seulement les deux trousses, le ZIP privé et cette modification.

```sh
python3 -IB "$I/check_legacy.py" --review "$REVIEW" --kits "$KITS" --out "$BOX/legacy" \
  --engine "$HERE/engine" --candidate "$BOX"/build/*.whl --parity "$PARITY"
```

## Verify an existing run / Vérifier un essai existant

Set `RUN` to the history folder and `PIN` to the independently authenticated SHA-256 of its checkpoint.json. The two issuers and two fresh readers must use identical derivative bytes. The readback script also uses a separate OpenSSL reader. Receipt lookup must reconcile the original effect without another payment.

Définir `RUN` comme dossier de l’historique et `PIN` comme SHA-256 de son fichier checkpoint.json authentifié par une voie indépendante. Les deux émetteurs et les deux lecteurs réinstallés doivent utiliser le même paquet dérivé, octet par octet. Une lecture distincte utilise OpenSSL. La récupération du reçu doit retrouver l’effet d’origine sans second paiement.

```sh
python3 -IB "$I/install_test.py" verify --review "$REVIEW" --kits "$KITS" --out "$BOX/cold" \
  --history "$RUN" --pin "$PIN" --candidate "$BOX"/build/*.whl
python3 -IB "$I/readback.py" --history "$RUN" --cold "$BOX/cold" --pin "$PIN" --out "$BOX/read"
python3 -IB "$I/reconcile.py" --review "$REVIEW" --kits "$KITS" --out "$BOX/receipts" \
  --history "$RUN" --pin "$PIN" --candidate "$BOX"/build/*.whl
```

## Optional fresh exercise / Nouvel essai facultatif

Create two unrelated, valueless, single-host origins with disposable signatures. Expect new identifiers. Keep the printed checkpoint digest separately. A digest produced by this exercise cannot attest independent operation.

Créer deux origines distinctes, sans valeur, sur un seul hôte avec signatures jetables. Les identifiants changeront. Conserver séparément l’empreinte affichée du point de contrôle. Elle ne prouve aucune exploitation indépendante.

```sh
python3 -IB "$I/install_test.py" issue --review "$REVIEW" --kits "$KITS" \
  --out "$BOX/run" --candidate "$BOX"/build/*.whl
```

## Scope / Portée

The installer verifies both kit inventories and the common wheel. It narrowly denies unsupported legacy reserve replacements in the constitutional TEST profile, includes the isolated engine and a machine-readable registration, and removes console entry points. It checks every installed runtime file. Original launchers and web clients remain unchanged. The registration binds source identifiers and commitments. It does not enforce every clause. Reader agreement covers the selected effects only. Both installations share code and administration. This exercise cannot qualify production equivalence, establish independent custody, approve adoption or commission a release.

Le programme vérifie les inventaires des deux trousses et leur paquet Python commun. Pour le profil TEST constitutionnel, il refuse les remplacements de mandat de réserve sans prise en charge suffisante, inclut le moteur isolé et un registre lisible par machine, puis retire les points d’entrée de console. Il vérifie chaque fichier exécutable ou de données installé. Les lanceurs et clients Web d’origine restent intacts. Le registre lie les identifiants aux empreintes des sources sans appliquer toutes les clauses. L’accord des lecteurs ne porte que sur les effets sélectionnés. Les installations partagent code et administration. Cet essai ne qualifie ni l’équivalence avec la production ni la garde indépendante. Il ne vaut ni adoption ni mise en service.
