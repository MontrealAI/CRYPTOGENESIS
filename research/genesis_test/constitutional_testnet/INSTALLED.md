# Recover a historical TEST snapshot · Reprendre un historique TEST

**Offline TEST only · Essai hors ligne seulement.** Use a new private folder. Keep the Light TESTnet, every operational database and every credential outside it. No synchronization, key import, grant, reissuance or activation is needed. Never retry the unresolved 25 TEST starter grant request.

Utilisez un nouveau dossier privé. Gardez le réseau Light, les bases actives et toutes les clés à l’extérieur. Aucun compte, aucun transfert de clé, aucune nouvelle émission et aucune activation ne sont nécessaires. Ne relancez jamais la demande initiale d’attribution de 25 TEST en attente.

## RC9 · Candidate only / Version candidate

The [RC7 source and hashes](https://github.com/MontrealAI/CRYPTOGENESIS/blob/fee345f67d307b2dae04d3e56c3f843921dc5b24/research/genesis_test/constitutional_testnet/INSTALLED.md)
remain historical. RC9 incorporates the observed-duration review and the
integrated Python sources through #420. Extra toolchains, compilers and
browser inputs still require the reviewed source tree. Do not substitute
this wheel into an RC7 launcher, a live chain or an approval for another digest.

Les empreintes RC7 demeurent historiques. RC9 ajoute le contrôle de la durée
réelle et les sources Python jusqu’à #420. Conserver les outils et les sources
séparés. Aucune autorisation de déploiement ni de substitution à RC7.

The [original RC9](https://github.com/MontrealAI/CRYPTOGENESIS/blob/f90d5c30e3b27bae24b031a97aef8f5f415804f2/research/genesis_test/constitutional_testnet/INSTALLED.md)
and the successor have the same filename. Keep them in separate directories.
The original SHA-256 was `4e011b1d3fb3ac2762f7893d18d838850de55a5e2c8958ac8ed3c884b1d61ea5`.
The successor adds seven developer verification modules and updates
`qualification/prague/developer/rpc.py` and RECORD. Its 3,408,295 bytes
exclude the separate R3.11 disposable governance trial.
No prior approval carries over.

Les deux versions portent le même nom. Conservez-les séparément.
Les sept ajouts et la modification du module RPC proviennent de #413.
Les 3 408 295 octets excluent l’essai distinct de gouvernance R3.11.
Une approbation antérieure ne se transfère pas.

## RC9 · Integrated TEST build / Version d’essai intégrée

RC9 prevents a delayed recovery from reactivating a retired disposable
worker and holds restored funded orders until the terminal checks pass.
See [the recovery limits](../../../qualification/test_fleet/recovery/README.md)
and [the order exercise](LIABILITY.md). Keep [the RC6 pins](https://github.com/MontrealAI/CRYPTOGENESIS/blob/03bdee2ee0aa1fd859cf6df199dfec11105eea48/research/genesis_test/constitutional_testnet/INSTALLED.md)
with the earlier artifact. The two versions use different wheel bytes.

RC9 includes the LIGHT operator tools and the offline planner in the build
inputs. The [historical RC5 input measurement](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52038913285/job/160902794974)
compares two clean builds of each profile under different creation masks.
The ordinary comparison wheel has SHA-256
`aaf5fb15362e7c1ef7ff0a4637cb7581a7639e736319f8e0d83846794ca1484c`.
It is a local control. Never distribute it as a replacement for 3.3.3.
The TEST wheel below has 1036 members excluding RECORD. For the full working
directory, use the exact reviewed Git revision. The wheel alone does not
contain the LIGHT web assets.

RC9 interdit de réactiver un processus retiré lors de la reprise locale.
La restauration d’un ordre provisionné reste en attente jusqu’à la
validation de l’état final. Conservez les empreintes de RC6 avec le
paquet antérieur.

RC9 comprend les outils d’exploitation LIGHT et le planificateur hors ligne.
L’essai de référence RC5 compare deux compilations propres par profil avec des masques de
création différents. Le paquet ordinaire sert uniquement de témoin local.
Conservez la distribution 3.3.3 d’origine. Le paquet TEST ci-dessous comprend
1036 entrées hors RECORD. Utilisez la révision Git vérifiée pour retrouver
les fichiers de l’interface LIGHT, qui restent séparés du paquet.

The [TEST wallet](../rc5_outbox_review/README.md) now checks local payment holds before submission.
Its explicit data directory must remain separate from any financial wallet.
Rebuild from the candidate source and verify the digest below. The earlier RC5 build has different bytes.

Le [portefeuille TEST](../rc5_outbox_review/README.md) vérifie les paiements en attente avant chaque envoi.
Son dossier de données doit rester distinct de tout portefeuille financier.
Recompilez la version candidate et comparez son empreinte ci-dessous. La version RC5 a une empreinte différente.

## 1 · Install / Installer

**Immutable RC9 source / Source RC9 immuable:** `57f4ff29c9b96f35ace6738464b591ad2e8c3b7c`,
tree `d9d35a888a9ab0ca470a92eee74c771f6d75c256`
([verified canonical run](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52475524652)).
The current builder archives that complete historical source, never an
evolving checkout. In a shallow clone, retain the exact commit before the
offline build (e.g. `git fetch --no-tags origin 57f4ff29c9b96f35ace6738464b591ad2e8c3b7c`).
This does not qualify the invoking checkout or any capacity successor.
For paired historical kits, use a separate checkout at the exact source.

Le programme de compilation reconstruit exclusivement cette source
historique complète. Une copie superficielle doit d’abord conserver le commit
exact. Cette vérification ne qualifie ni la copie appelante ni un successeur
de capacité. Pour les archives NODE et WALLET historiques, utiliser une copie
distincte positionnée sur ce commit.

Use a clean reviewed checkout, an isolated Linux amd64 environment, Python 3.12.16, setuptools 84.2.1 and pip 26.3. Check the commit against a separate trusted record. The wheel contains the three pinned TEST ledger modules. The stock rules and previously published artifacts remain separate. Do not install both distributions in the same environment. The reader reports its inherited core version 3.3.3. Check the distribution identity and digest separately.

Partez d’une copie propre du commit examiné, vérifié auprès d’une source distincte. Utilisez Linux amd64, Python 3.12.16, setuptools 84.2.1 et pip 26.3. Les trois modules du registre TEST sont intégrés au paquet. Gardez un environnement distinct pour le logiciel d’origine. La version du cœur reste 3.3.3. Vérifiez aussi l’identité et l’empreinte du paquet.

The initial build environment needs the two hash-pinned PyPI wheels. For local copies, export PIP_NO_INDEX=1 and set PIP_FIND_LINKS to the wheel directory first. Python’s bundled pip can have different bytes. Stop if verification fails.

La préparation exige deux paquets PyPI dont les empreintes sont fixées. Pour des copies locales, exportez PIP_NO_INDEX=1 et indiquez leur dossier dans PIP_FIND_LINKS. Le paquet pip fourni avec Python peut différer. Arrêtez en cas d’écart.

```sh
set -eu
umask 077
Q=$PWD/research/genesis_test/constitutional_testnet
WORK=$(mktemp -d)
python3 -m venv "$WORK/builder"
"$WORK/builder/bin/python" -m pip install --disable-pip-version-check --force-reinstall \
  --require-hashes --only-binary=:all: -r "$Q/requirements-build.txt"
"$WORK/builder/bin/python" -B "$Q/build_installed.py" "$WORK/wheels"
cd "$WORK"
printf '%s  %s\n' 785925266c7e47f359e506531ecd0d9a6faed6cf8995e5cb2e149cbc4dd3ceaa wheels/*.whl | sha256sum -c -
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
export CRYPTOGENESIS_LIBSODIUM=/usr/lib/x86_64-linux-gnu/libsodium.so.23
printf '%s  %s\n' 95b6c56e628dbd98abd9b4a3c1b1e9784352d9209a05d29eb31e11aeb20178ab "$CRYPTOGENESIS_BUNDLED_LIBCRYPTO" \
  85e2e494494f4f50c4b6d2b4ae90e885da1bfdefd52c4cc5767fd10abff62505 "$CRYPTOGENESIS_LIBSODIUM" | sha256sum -c -
python3 -m venv env
env/bin/python -I -m pip install --no-index --no-deps --no-compile wheels/*.whl
env/bin/python -IB -c 'from importlib.metadata import version; print(version("cryptogenesis-omega-constitutional-test"))'
```

Expected distribution version **8.8.8rc9**. If a hash differs, stop and identify the change. Never generate a replacement approval from the download. These hashes identify the review fixture, with no publisher signature or adoption. Use the private evidence package only after verifying its separately retained hash.

Version attendue **8.8.8rc9**. En cas d’écart, arrêtez et identifiez la différence. Ne remplacez pas une empreinte approuvée par celle du téléchargement. Ces empreintes identifient l’essai sans attester une signature de l’éditeur ou une adoption. Vérifiez séparément l’archive privée avant de l’utiliser.

## 2 · Recover / Restaurer

Set E to the absolute path of the extracted prior Evidence directory. Use local storage that supports durable sync and rename. Keep retained directories at 0700 and trust files at 0600. The labels below select one of two distinct proof formats. The 620 and 1,280 histories contain block signatures. The 700 history includes consensus rounds and two storage eras.

Définissez E comme le chemin absolu du dossier Evidence extrait. Utilisez un disque local qui prend en charge la synchronisation durable et le renommage. Conservez les dossiers privés en 0700 et les fichiers de confiance en 0600. Les historiques de 620 et de 1 280 paiements contiennent les signatures des blocs. Celui de 700 blocs conserve aussi les tours de consensus et deux formats de stockage.

```sh
: "${E:?Set the absolute Evidence path / indiquez le chemin absolu}"
restore_test () {
  env/bin/python -IB -m cryptogenesis recover-test "$1" "$2" --manifest "$2/$3" --sha256 "$4" --restore "$WORK/$5"
}
restore_test transfers "$E/fixture" fixture.json fc4f4cb9342ea5a4a66415ecb70907161f0c897218a82a863bf4208e8d41c519 recovered620
restore_test transfers "$E/grown/1280" fixture.json 13085fdbe760bd69e3d08a901c30367195dfa1c3ec159790a5f720a5d350c463 recovered1280
restore_test seals "$E/lane700/proof" pins.json 1bd6a87b4e61dd085a7f28ccbbaa2499122f99d00caf538661bda04f94e3de74 recovered700
```

Look for a zero exit, the expected height, the original receipt and a second measurement under `metrics.cold`. Only `verified/` is complete. An interruption or a disagreement leaves no completed result. Preserve diagnostics and start again in a different empty location. Keep the approved external manifest when moving the verified folder. An independent reader can now use the following command without the original archive.

Vérifiez le code de sortie zéro, la hauteur, le reçu initial et la deuxième mesure sous `metrics.cold`. Seul le dossier `verified/` est complet. Après une interruption ou un désaccord, conservez les diagnostics et reprenez dans un autre emplacement vide. Gardez le manifeste approuvé séparément. Sur une autre installation, relisez le dossier sans l’archive originale.

```sh
env/bin/python -IB -m cryptogenesis recover-test seals "$WORK/recovered700/verified" --cold \
  --manifest "$E/lane700/proof/pins.json" --sha256 1bd6a87b4e61dd085a7f28ccbbaa2499122f99d00caf538661bda04f94e3de74
```

H700 proves historical continuity only. Decisions 3–6 predate the enrolled-instrument correction. See [the funded-order exercise](LIABILITY.md) for a separate post-recovery settlement with the corrected references. Never substitute a new validator or infer current authority from this result.

H700 établit uniquement la continuité historique. Les décisions 3 à 6 précèdent la correction de la référence à l’instrument. Consultez [l’essai de paiement provisionné](LIABILITY.md) pour le règlement distinct après restauration. Ne substituez jamais un nouveau validateur et ne déduisez aucune autorisation actuelle de ce résultat.

## 3 · Wallet / Portefeuille

Choose EN or FR, confirm the TEST network and amount, save the receipt, reopen the wallet from a trusted backup and compare the transaction identity, height and final state in a separate verifier. When a response is missing, check the original identity first. A “pending” state is inconclusive. See the [browser journey](../../../docs/WALLET-BROWSER.md). Keep recovery material offline.

Choisissez EN ou FR, confirmez le réseau TEST et le montant, sauvegardez le reçu, rouvrez le portefeuille à partir d’une sauvegarde fiable et comparez l’identifiant, la hauteur et l’état final dans un autre vérificateur. Si la réponse manque, recherchez d’abord l’opération d’origine. La mention « en attente » ne permet pas de conclure. Consultez le [parcours Web](../../../docs/WALLET-BROWSER.md). Gardez les données de récupération hors ligne.

## 4 · Docker observer / Observateur Docker

The original `Dockerfile.recovery` runs the separate NODE and WALLET integration job. Use `Dockerfile.observer` for the installed historical reader. Start from the clean checkout and the private work directory in step 1. Use a non-root account on a dedicated Linux amd64 Docker test runner with a local daemon. Keep the approved Python base image available locally by its digest. Offline operation also requires a local builder that can resolve this digest without contacting the registry.

Le fichier d’origine `Dockerfile.recovery` exécute le test commun de NODE et WALLET. Pour le lecteur historique installé, choisissez `Dockerfile.observer`. Reprenez le dépôt propre et le dossier privé de l’étape 1. Utilisez un compte sans privilèges et un moteur Docker local sur un hôte Linux amd64 réservé aux essais. La compilation hors ligne exige que le moteur local puisse retrouver l’image Python approuvée par son empreinte sans consulter le registre.

```sh
cd "$WORK"
docker image inspect python@sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604 >/dev/null
python3 -IB "$Q/qualify_observer.py" --wheel "$WORK"/wheels/*.whl --output "$WORK/observer"
```

The script checks the three approved inputs, builds twice without cache, and runs a disposable 20-height TEST history with networking disabled. It verifies the H1 receipt, two witness handovers, both seal formats and the enrolled instrument. A wrong manifest must fail. The second image reads the restored state after the transport copy is removed. In `observer/receipt.json` compare both image IDs as well as the runtime and cold results. Matching replay results alone cannot establish byte-identical images. No deployment or signing authority follows. If any check fails, keep the output and diagnostics and start in a fresh directory after identifying the cause.

Le script vérifie les trois entrées, reconstruit deux fois sans cache et produit un historique TEST jetable de 20 blocs sans réseau. Il vérifie le reçu du premier bloc, les deux changements de témoins, les deux formats et l’instrument inscrit. Un manifeste erroné doit être refusé. Après suppression de la copie de transport, la seconde image relit l’état restauré. Dans `observer/receipt.json`, comparez les identifiants des deux images, le moteur et la relecture à froid. Des résultats identiques ne suffisent pas à prouver que les images sont identiques. Cet essai n’autorise ni déploiement ni signature réelle. En cas d’échec, gardez les résultats et les diagnostics. Identifiez la cause avant de reprendre dans un nouveau dossier.

The optional `--prepare-ci` flag permits network access during preparation on a disposable CI runner. It retrieves the pinned base and, if necessary, downloads authenticated Debian packages inside a stock container with no host mounts. Library pins still have to match. The build context contains only the observer recipe, wheel and two libraries. Runtime containers have no network access.

Sur un hôte d’intégration jetable, l’option `--prepare-ci` permet l’accès réseau pendant la préparation. Elle récupère l’image de base épinglée et, au besoin, télécharge les paquets Debian authentifiés dans un conteneur sans dossier hôte monté. Les empreintes des bibliothèques doivent toujours correspondre. Seuls la recette, le paquet Python et les deux bibliothèques entrent dans la compilation. Les essais s’exécutent sans réseau.

## Reader contract / Contrat de lecture

For ordinary v1 verification, pass `--snapshot SHA256 BYTES HEIGHT` to `cryptogenesis verify` or `python -m cryptogenesis.history_renewal audit` with separately approved values. A digest alone does not authenticate a source. An unpinned reader retains the prior 64 MiB and 10,000 block budgets. With a pin, exact input bytes and height replace those aggregate budgets. Frame, codec, signature, terminal checkpoint and durable output checks still apply. The transfer profile requires one transfer per block and four validators. The receipt index is derived, never a trust anchor. Memory still depends on current account state, witness history and native caches.

Pour un fichier v1 ordinaire, ajoutez `--snapshot SHA256 OCTETS HAUTEUR` aux commandes ci-dessus avec des valeurs approuvées séparément. Une empreinte seule n’authentifie pas une source. Sans référence approuvée, les limites restent de 64 Mio et 10 000 blocs. Avec référence, le lecteur exige la taille et la hauteur exactes. Il contrôle chaque enregistrement, les signatures, le point de contrôle final et la publication durable. Le profil de transferts exige un transfert par bloc et quatre validateurs. L’index est calculé à partir de l’historique. La mémoire dépend encore de l’état courant, des témoins et des caches.

## Deferred transfers / Transferts différés

If the approved transfer manifest names a deferred envelope, the ordinary recovery command requires it to have settled. To examine a shorter prefix before that settlement, supply the independently known envelope digest as well. A mismatch, a missing reference or an already settled envelope must fail. Absence before the cutoff says nothing about current validity, reserves, title or a debt. Use the same option for later cold readback of that prefix.

Si le manifeste approuvé désigne un ordre différé, la restauration normale exige son règlement. Pour examiner une période antérieure, indiquez aussi l’empreinte de l’ordre obtenue séparément. Un écart, une référence manquante ou un ordre déjà réglé entraînent un refus. L’absence à cette hauteur ne démontre ni validité actuelle, ni provision, ni titre, ni dette. Reprenez la même option pour la relecture à froid de cette période.

```sh
env/bin/python -IB -m cryptogenesis recover-test transfers "$E/grown/64" \
  --manifest "$E/grown/64/fixture.json" --sha256 6b1199082fcee04206de9ebb78faa454d956a81a762ed0cc95b80405583073df \
  --expect-unsettled 08d3bf6c8cb251f8814a078075f9c5da80f589b7a59ac7217fe16656fb09d129 \
  --restore "$WORK/recovered64"
```

The revised 700-seal sample uses a different origin. Use the following independent fixture pin with the proof directory from Reviewed700. Check that the extracted retained directories are private before use. Separately verify the enrolled instrument and the four review references with the reviewed fixture tool. A generic historical receipt never authorizes an instrument.

Le nouvel exemple de 700 blocs possède une origine distincte. Pour le dossier proof de Reviewed700, utilisez cette empreinte de référence. Après extraction, vérifiez les droits des dossiers privés. Vérifiez séparément l’instrument inscrit et les quatre références de révision à l’aide de l’outil de contrôle. Un reçu historique ne confère aucune autorisation.

```sh
: "${PROOF:?Use a private working copy of Reviewed700/proof / copie de travail privée}"
chmod 700 "$PROOF/retained" "$PROOF/retained/evidence"
chmod 600 "$PROOF/retained/trust.json" "$PROOF"/retained/evidence/*.json
restore_test seals "$PROOF" pins.json d1512ea8d96f23fa90fd7760f9a8ae24e2dc209921787954629ec681c74b702d reviewed700
```

## Build permissions / Permissions de compilation

On Linux, keep the caller at `umask 077`. Only the offline pip wheel subprocess uses a fixed mask of 022 inside private directories so its internal file modes reproduce the expected digest. The output directory stays 0700 and the finished wheel is 0600. Installation and recovery retain the caller’s private mask. In the same shell after step 1 run `"$WORK/builder/bin/python" -B "$Q/test_build_installed.py" -v` to compare both distributions byte for byte under masks 077 and 022.

Sous Linux, gardez `umask 077`. Seul le sous-processus de compilation hors ligne de pip utilise 022 dans des dossiers privés afin de reproduire les permissions internes et l’empreinte attendue. Le dossier reste à 0700 et le paquet produit est à 0600. L’installation et la reprise conservent le masque privé. Dans le même terminal après l’étape 1, la commande ci-dessus compare les deux distributions octet par octet avec les deux masques.


## Field review · Contrôle des preuves

This build incorporates the reviewed #374 field changes into the actual
qualification modules. The unchanged RC3 distributions remain separate.
The installed TEST wheel is version 8.8.8rc9. Use its exact digest above.
The ordinary build retains the original ledger rules and version label.
Its evidence modules also changed. Identify both builds by digest and
commit. Do not replace a retained release or accept an earlier Docker receipt.

The field checks require Python cryptography 50.0.0 on the review host.
With the TEST installation above, run the following command outside a
checkout. The test script locates the installed modules and checks all
reviewed source digests before loading the cases. It reads no live data.

Cette version intègre les contrôles de #374. L’édition TEST est 8.8.8rc9.
Le paquet ordinaire conserve le nom et la version du registre initial.
Les modules de contrôle changent aussi dans ce paquet. Vérifiez la révision
et les empreintes de chaque fichier. Ne remplacez aucune version conservée.
La commande ci-dessous vérifie les modules installés avec cryptography 50.0.0
dans l’environnement de contrôle. Elle ne consulte aucune donnée réelle.

```sh
python3 -IB "$Q/field_review/check_installed.py" "$WORK/env/bin/python"
```

The reviewer requires separate evidence and post-window reports. It grants
no authority and does not establish actual operating time or independent custody.
Le vérificateur exige des preuves distinctes et des rapports postérieurs à la
période. Il ne confère aucune autorité et ne prouve ni durée réelle ni garde indépendante.

### Observer reproducibility / Reproductibilité de l’observateur

The #371 observer read the same history with two different Docker image IDs.
The installed inputs and runtime probes agreed. The original evidence lacks
layer digests, so the cause of that difference remains unconfirmed.
The revised recipe stages the offline installation with a fixed timestamp,
including the containing directories. Only this prepared tree crosses into
the final pinned image. The probe compares 1036 installed members with the
approved wheel, excluding pip’s regenerated RECORD.

Use the same observer command shown above. Keep the private receipt and build
log if the command fails. Both image IDs, configuration IDs, ordered layer
lists and runtime reports must agree. A discrepancy stops qualification
even when the original receipt survives restoration. No registry push,
operational key or public service is part of this exercise.

Avec #371, les mêmes données ont été relues dans deux images dont les
identifiants différaient. Les fichiers d’entrée et les contrôles du moteur
concordaient. Les empreintes de couches manquent pour attribuer la cause.
La recette prépare maintenant les fichiers et les dossiers avec un horodatage
fixe. Seule cette arborescence entre dans l’image finale. Le contrôle compare
1036 entrées installées au paquet approuvé, sauf le fichier RECORD recréé
par pip.

Réutilisez la commande de contrôle Docker ci-dessus. Gardez le reçu privé et
le journal si elle échoue. Les identifiants d’image et de configuration, la
liste ordonnée des couches et les rapports d’exécution doivent concorder.
Tout écart suspend la qualification, même si la restauration a réussi.
Aucun déploiement ni aucune clé réelle ne sont nécessaires.

## Same proof on two architectures / Même preuve sur deux architectures

In `v888-rc5-inputs.yml`, a Linux producer creates one disposable H20
history from the installed TEST wheel. Two other Docker jobs use that
same evidence on AMD64 and Arm64. Each installs the byte-checked wheel
offline in a new environment. Signed Debian packages supply runtime
libraries during setup. Only the separate AMD64 observer image test
requires identical image IDs. The two architectures do not share binaries.

The producer sends the manifest digest separately from the history.
The consumer compares all installed members, exercises the pending wallet
on restart, restores the native receipt and checks a new process against
the verified store after removing its working copy of the input. Reproduce
on either Linux architecture from outside the authenticated checkout.
Use the isolated interpreter from step 1 and separately obtained source,
wheel and manifest commitments. Use the architecture's own OpenSSL 3.5
and libsodium. The library hashes in step 1 apply only to AMD64.

```sh
env/bin/python -IB "$Q/portable_readback.py" "$SOURCE" "$(uname -m)" \
  "$WHEEL" "$TRANSPORT" "$MANIFEST_SHA256"
```

The wallet hold test uses a local sink. The H1 payment is a separate
native transfer. H20 is a historical v888.2 rehearsal, with no R3.11
adoption, live freshness, signer transfer or independent operator claim.

Le producteur génère un seul historique TEST jetable. Les deux lecteurs
Docker, AMD64 et Arm64, vérifient la même preuve H20 et le reçu natif H1.
Chaque lecteur réinstalle le paquet hors ligne et relit le registre à froid.
Le test de réponse perdue est séparé du paiement certifié. Utilisez les
bibliothèques de votre architecture. Ces essais ne prouvent ni la garde
indépendante, ni une relève de signataire, ni l’adoption de R3.11.
