# Build and verify the worldwide deployment center

The editable English and French guides live in this directory. Each language has the same thirteen task routes, chapter anchors and executable examples. The enrolled release used in the worked examples is the immutable valueless RC.5.

At the root of the complete successor Git clone, run the following commands. The builder uses Python 3.12+, Pandoc 3.1.11.1 and the Git tree for `41115a5a4383d9f4aab3ba38b0ec492114fb5c22` to resolve archived references. Reading the published or extracted HTML requires a browser only.

```sh
python3 scripts/build_worldwide_docs.py
python3 scripts/verify_explorer_snapshot.py explorer
```

The builder consumes the repository’s worldwide, portable, institutional, blockchain and performance guides. It generates two Pages files plus the downloadable kit under `explorer/`. Each entry has fixed archive metadata. `BUILD-INPUTS.json` identifies the release used in the procedures and the content digests of the exact generation inputs. `SHA256SUMS` covers the other kit entries. The release publisher’s attestation binds the outer bytes to the exact distributed release. Rebuild twice on the same authoring toolchain and compare the archive SHA-256. The site validator checks that the committed source matches the included sources, including the paired command blocks.

Extract `worldwide-operator-kit.zip` in a new directory. Open `worldwide.html` or `worldwide-fr.html`. The primary procedures, local reference HTML, editable sources and public integration examples work offline. Publication URLs identify external provenance and binaries; software acquisition or live enrollment requires the operator’s approved channel.

The six-page `worldwide-operator-field-guide.pdf` provides printable site inspection, observer recovery and incident worksheets in both languages. Both HTML editions and the offline ZIP use the same PDF bytes.

## Édition française

Les deux langues conservent les mêmes treize parcours, ancres et commandes. Les commandes ci-dessus produisent les deux pages et le kit téléchargeable depuis la révision intégrée. Dans un répertoire neuf, décompressez le kit et ouvrez `worldwide-fr.html`. Les guides, leurs sources, les exemples et les empreintes sont utilisables hors ligne. La version et les entrées exactes sont identifiées dans `BUILD-INPUTS.json`. L’attestation de publication lie l’archive à la version distribuée. Les procédures de la machine réelle et l’inscription demeurent sous le contrôle de l’exploitant.

Le guide de terrain bilingue de six pages, `worldwide-operator-field-guide.pdf`, permet d’imprimer les fiches de vérification du site, de reprise d’un observateur et de consignation d’un incident. Les pages et le kit distribuent le même fichier.
