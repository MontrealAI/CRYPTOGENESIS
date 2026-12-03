# Build and verify the worldwide deployment center

The editable English and French guides live in this directory. Each language has the same thirteen task routes, chapter anchors and executable examples. The enrolled release used in the worked examples is the immutable valueless RC.5.

At the root of the complete successor Git clone, run the following commands. The builder uses Python 3.12+, Pandoc 3.1.11.1 and the Git tree for `41115a5a4383d9f4aab3ba38b0ec492114fb5c22` to resolve archived references. Reading the published or extracted HTML requires a browser only.

```sh
python3 scripts/build_worldwide_docs.py
python3 scripts/verify_explorer_snapshot.py explorer
```

Cold-replay an authenticated ZIP with `python3 scripts/qualify_worldwide_kit.py worldwide-operator-kit.zip --sha256 "$TRUSTED_KIT_SHA256"`. Use the SHA-256 from the verified release manifest or reviewed Git tree. Python uses only its standard library, unpacks into a fresh directory and exercises the three public blockchain identities, their test suite, institutional inventory, record recovery and the altered-record control. The command prints a JSON receipt. It can run with the network disconnected.

The builder consumes the repository’s worldwide, portable, institutional, blockchain and performance guides. It generates two Pages files plus the downloadable kit under `explorer/`. Each entry has fixed archive metadata. `BUILD-INPUTS.json` identifies the release used in the procedures and the content digests of the exact generation inputs. `SHA256SUMS` covers the other kit entries. The release publisher’s attestation binds the outer bytes to the exact distributed release. Rebuild twice on the same authoring toolchain and compare the archive SHA-256. The site validator checks that the committed source matches the included sources, including the paired command blocks.

Extract `worldwide-operator-kit.zip` in a new directory. Open `worldwide.html` or `worldwide-fr.html`. The primary procedures, local reference HTML, editable sources and public integration examples work offline. Publication URLs identify external provenance and binaries; software acquisition or live enrollment requires the operator’s approved channel.

The six-page `worldwide-operator-field-guide.pdf` provides printable site inspection, observer recovery and incident worksheets in both languages. Both HTML editions and the offline ZIP use the same PDF bytes.

To regenerate the printable PDF in the source checkout, use `python3 scripts/build_operator_field_guide.py` with ReportLab 4.4.9 and system DejaVu Sans, Serif and Mono. Its reviewed release inputs live in `docs/worldwide/field-guide-release.json`. Both authoring sources ship under `sources/` in the kit. Read the PDF and HTML with an ordinary viewer or browser.

## Édition française

Les deux langues conservent les mêmes treize parcours, ancres et commandes. Les commandes ci-dessus produisent les deux pages et le kit téléchargeable depuis la révision intégrée. Dans un répertoire neuf, décompressez le kit et ouvrez `worldwide-fr.html`. Les guides, leurs sources, les exemples et les empreintes sont utilisables hors ligne. La version et les entrées exactes sont identifiées dans `BUILD-INPUTS.json`. L’attestation de publication lie l’archive à la version distribuée. Les procédures de la machine réelle et l’inscription demeurent sous le contrôle de l’exploitant.

Le guide de terrain bilingue de six pages, `worldwide-operator-field-guide.pdf`, permet d’imprimer les fiches de vérification du site, de reprise d’un observateur et de consignation d’un incident. Les pages et le kit distribuent le même fichier.

Pour régénérer le PDF dans le dépôt, utilisez `python3 scripts/build_operator_field_guide.py` avec ReportLab 4.4.9 et les polices système DejaVu Sans, Serif et Mono. La révision et les empreintes approuvées figurent dans `docs/worldwide/field-guide-release.json`. Les deux sources se trouvent également dans le sous-répertoire `sources/` du kit.

Pour reproduire les exemples depuis un répertoire neuf, exécutez `scripts/qualify_worldwide_kit.py` avec l’archive et l’empreinte authentifiée comme indiqué ci-dessus. L’essai fonctionne hors ligne, couvre les trois spécimens publics et le pilote institutionnel, vérifie le cas de récupération altérée et produit un reçu JSON.
