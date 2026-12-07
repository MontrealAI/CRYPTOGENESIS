# Build and verify the worldwide deployment center

The editable English and French guides live in this directory. Each language has the same thirteen task routes, chapter anchors and executable examples. The 3 December 2026 historical example uses the immutable valueless RC.5. The support matrix separately identifies the immutable releases with completed installation receipts.

To reproduce the RC.13 installation guides and offline kit, run `python3 scripts/build_worldwide_docs.py --refresh-installation-guides` from the complete Git clone. This uses the historical guide and portal inputs preserved in commit `5a471ad67521d222e5bade691b3a8c0a8c8e132e`, Pandoc 3.1.11.1 and zlib 1.3.2. Validate the result with `python3 scripts/verify_explorer_snapshot.py explorer`.

To build the full deployment center at its documentation source checkpoint, run the following commands. The builder uses Python 3.12+, Pandoc 3.1.11.1 and the Git tree for `41115a5a4383d9f4aab3ba38b0ec492114fb5c22` to resolve archived references. Reading the published or extracted HTML requires a browser only.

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

Pour reproduire le kit RC.13 depuis le clone Git complet, exécutez `python3 scripts/build_worldwide_docs.py --refresh-installation-guides` avec Pandoc 3.1.11.1 et zlib 1.3.2. Vérifiez le résultat avec `python3 scripts/verify_explorer_snapshot.py explorer`.

Les deux langues conservent les mêmes treize parcours, ancres et commandes. Les commandes ci-dessus produisent les deux pages et le kit téléchargeable depuis la révision intégrée. Dans un répertoire neuf, décompressez le kit et ouvrez `worldwide-fr.html`. Les guides, leurs sources, les exemples et les empreintes sont utilisables hors ligne. La version et les entrées exactes sont identifiées dans `BUILD-INPUTS.json`. L’attestation de publication lie l’archive à la version distribuée. Les procédures de la machine réelle et l’inscription demeurent sous le contrôle de l’exploitant.

Le guide de terrain bilingue de six pages, `worldwide-operator-field-guide.pdf`, permet d’imprimer les fiches de vérification du site, de reprise d’un observateur et de consignation d’un incident. Les pages et le kit distribuent le même fichier.

Pour régénérer le PDF dans le dépôt, utilisez `python3 scripts/build_operator_field_guide.py` avec ReportLab 4.4.9 et les polices système DejaVu Sans, Serif et Mono. La révision et les empreintes approuvées figurent dans `docs/worldwide/field-guide-release.json`. Les deux sources se trouvent également dans le sous-répertoire `sources/` du kit.

Pour reproduire les exemples depuis un répertoire neuf, exécutez `scripts/qualify_worldwide_kit.py` avec l’archive et l’empreinte authentifiée comme indiqué ci-dessus. L’essai fonctionne hors ligne, couvre les trois spécimens publics et le pilote institutionnel, vérifie le cas de récupération altérée et produit un reçu JSON.

## Record a newly observed operator installation

After an immutable RC.6 or RC.7 has actually been published, run the release selector and installation guide in a fresh directory with the separately retained exact tag, source SHA and manifest SHA-256. Preserve the attested manifest, the published operator documentation, provider result and completed `operator-installation.json`. The maintainer can add the verified installation as `observed_installation` in `evidence/worldwide-operator-selector-rc6.json` or `evidence/worldwide-operator-selector-rc7.json` and retain the measured controls alongside it. A public-only ZIP with the same basename can carry the raw installation receipt, attested manifest, trusted producer observations and verified replays. The builder checks the included installation and manifest against the row before linking the ZIP. Rebuilding the center updates the tables in both editable support matrices and packages the receipt. The full source and manifest identifiers come from the measured receipt. A candidate SHA, a CI preview or a successful assembly without publication cannot supply this record.

Après publication immuable de RC.6 ou RC.7, exécutez la sélection et l’installation depuis un répertoire neuf avec l’étiquette et les empreintes de source et de manifeste confirmées séparément. Conservez le manifeste attesté, la documentation publiée, le diagnostic du fournisseur et le reçu d’installation. Le responsable documentaire inscrit ce dernier sous `observed_installation` dans le fichier de preuves de l’étiquette correspondante, avec les résultats des contrôles. Une archive ZIP publique du même nom peut conserver le reçu d’installation brut, le manifeste attesté, les observations des producteurs et les rejeux. La génération compare le reçu et le manifeste de l’archive à la ligne correspondante. Elle actualise les deux matrices modifiables et ajoute le reçu au kit. Une révision candidate ou une compilation privée ne remplit pas cette condition.
