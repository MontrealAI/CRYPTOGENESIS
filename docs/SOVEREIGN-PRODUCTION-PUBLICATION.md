# SOVEREIGN Ω v1.0.0 production publication

The manual production publisher releases software under `sovereign-v1.0.0`. It requires the canonical `main` qualification matrix for the selected commit, the exact public release package, and a distinct native software publication approval. Continuity adoption, constitutional adoption, financial activation and continuing operator authorization have separate signing and verification paths.

## Assemble and approve the public delivery

Use the exact accepted Git commit and tree for build provenance, product evidence and independent release review. In a flat public directory, place the reviewed assets, the independent `acceptance-record.json` and the enrolled `publication-policy.json`. Keep private evidence, custody details, credentials, genesis signing materials and operator configuration in their authorized systems.

Each of the five JSON documents uses the bounded canonical protocol JSON profile. All tags, source commits and tree identifiers are exact. The identity fields are `repository`, `tag`, `source` and `tree`.

| File | Required contents |
| --- | --- |
| `release-manifest.json` | Schema `sovereign.production-release-manifest.v1`, the identity fields, and `files` mapping each public asset filename to `product`, `bytes` and `sha256`. The inventory includes reviewed source, validator, wallet and verifier files. |
| `acceptance-record.json` | Schema `sovereign.production-release-acceptance.v2`, the identity fields, and `evidence` mapping every `REVIEW_EVIDENCE` label in `qualification.production_release` to the dual SHA-384 and SHA3-384 commitment to its independently accepted review. |
| `qualified-main-runs.json` | The complete `main` push qualification result for the same source, including the job attempts and conclusions. |
| `publication-policy.json` | Schema `sovereign.production-publication-policy.v1`, `threshold`, and `signers` mapping separately enrolled release signer identities to both native public keys. Retain `policy_pin(policy)` through an authenticated channel independent of distribution. |
| `publication-approval.json` | `statement` with schema `sovereign.production-software-publication.v1`, the identity fields, purpose `software-publication`, SHA-256 of the three exact manifest, acceptance and qualification files as `manifest_sha256`, `acceptance_sha256` and `main_qualification_sha256`, and Unix-second `issued_at` and `valid_until`. The `signatures` map holds the enrolled quorum’s native dual-family bundles over `signing_message(statement)`. |

Store the product classifications outside the public directory as a JSON object whose keys are the exact filenames and whose values are the product labels. The manifest checks the inventory and records the hash and size of each exact file. The qualification capture uses the authenticated GitHub CLI and checks the local Git object's tree against the selected tree.

```sh
python -m qualification.production_release manifest ./public-delivery \
  --approved-source "$APPROVED_SOURCE" --tree "$APPROVED_TREE" --products ./products.json
python -m qualification.production_release capture-qualification ./public-delivery \
  --approved-source "$APPROVED_SOURCE" --tree "$APPROVED_TREE"
```

Reviewers authenticate the underlying evidence before issuing their commitments. The chartered founding manifest includes the approved validator wheel and the separate opening and continuing runtime readbacks for the enrolled seats. [Prepare the runtime evidence](SOVEREIGN-MAINNET-IMPLEMENTATION.md#separate-founding-decisions-and-protected-startup)

Each protected release signer uses the authenticated verifier, an independently retained policy pin, the accepted source and tree, and a separately confirmed window. Generate the request from those inputs in the protected environment and compare it byte for byte with the operator's request before reviewing and signing its decoded native transcript. Keep the unsigned request and detached fragments outside public delivery. Each fragment uses the signer name as `authority` and its native dual-family bundle as `signatures`.

Require explicit review commitments for the permanent Founder Authority, the Founder's personal custody and its separation from institutional and constitutional credentials, enforceable institutional capital controls, and the established succession requirements. The protected publication signatures bind these commitments to the exact software. Obtain the reviews through the enrolled authorities and retain the underlying evidence privately. The previous frozen source and its assets remain reviewed evidence.

```sh
python -m qualification.production_release prepare ./public-delivery \
  --approved-source "$APPROVED_SOURCE" --tree "$APPROVED_TREE" \
  --policy-pin "$INDEPENDENT_PUBLICATION_POLICY_PIN" \
  --issued-at "$ISSUED_AT" --valid-until "$VALID_UNTIL" --output ./publication-request.json
python -m qualification.production_release assemble ./public-delivery \
  --approved-source "$APPROVED_SOURCE" --tree "$APPROVED_TREE" \
  --policy-pin "$INDEPENDENT_PUBLICATION_POLICY_PIN" --request ./publication-request.json \
  --fragment ./first-fragment.json --fragment ./second-fragment.json --fragment ./third-fragment.json
```

Supply one fragment per distinct signer and enough fragments for the actual enrolled quorum. Assembly reconstructs the request, verifies all signatures and writes the approval only while its window is current. The `verify` command below checks the complete signed stage before upload.

Put the verified public directory's files at the root of a ZIP archive and retain its SHA-256 independently. Serve those public bytes over the enrolled HTTPS staging origin. The archive contains only the approved public files and their signed controls. The unsigned request and detached signatures stay with the reviewers.

## Publish and verify

An authorized repository release operator or a service with scoped workflow dispatch may coordinate the delivery. GENESIS CONTROL Ω can prepare the manifest, quorum request, verified ZIP and workflow inputs from the exact accepted records. The workflow evaluates the signed approval and the protected GitHub environment. The release quorum, founding review, custody and witnessing retain their own enrolled authorities.

The repository release operator enrolls the `sovereign-production-publication` GitHub environment for `release/sovereign-v1.0.0` and sets its independently approved `SOVEREIGN_PUBLICATION_POLICY_PIN` and `SOVEREIGN_PUBLIC_STAGING_ORIGIN`. An authorized read-only administration credential in `IMMUTABILITY_READ_TOKEN` lets the publisher verify the repository’s live immutability setting. Only the protected publication job receives scoped delivery credentials.

### Scoped release operation

The enrolled operations host can run `sovereign-genesis-release --watch` with the approved workspace, source, tree and directory served at the approved HTTPS origin. Configure its repository credential with Actions write and Environments read access. Use an environment requiring independent deployment review with self-review disabled. The browser keeps its separate read-only credential.

The service verifies the exact signed archive before serving it and checks the live environment, reference and main history before dispatch. It records each exact dispatch intent and recovers the associated authenticated Actions run by its inputs. If dispatch returns no confirmed run, the service reconciles through Actions history. The operations team can resolve a failed or uncertain run through the protected process. The service verifies the stage's independent environment approval and artifact before adding the artifact ID and digest to the independently enrolled Genesis pins. It reconstructs the publication intent from the retained sealed Genesis and protected decisions before requesting promotion. The protected job applies the earlier of the publication and ceremony deadlines.

### Operator workflow

Create the release branch at the selected qualified main commit. On that branch, dispatch **Stage verified SOVEREIGN founding software** with the exact source, public archive URL and retained archive SHA-256. The read-only job verifies the approved origin, archive digest, live canonical qualification, release quorum and exact public files. It uploads the verified directory as `sovereign-v1.0.0-public-delivery` and records its artifact ID and Actions archive SHA-256. Preserve the staging receipt and archive for retries.

Dispatch **Publish approved SOVEREIGN founding software** on the same revision with the exact source and the staging job's artifact ID and Actions archive SHA-256. The publisher rechecks the exact-source Actions run, release quorum, package bytes and approval window. It records the draft release ID, uploads only missing approved bytes, and rechecks qualification, tag and immutability before public promotion. If interrupted, reuse the recorded `release_id` with the same source and package. The final readback verifies the immutable release and its exact asset inventory.

Obtain an already authenticated verifier and the expected source, tree and policy commitment independently of the download. A complete local copy can be checked offline from any authorized mirror. The offline command authenticates the package and reports the original publication window for archival verification.

```sh
python -m qualification.production_release verify ./public-delivery \
  --approved-source "$APPROVED_SOURCE" --tree "$APPROVED_TREE" \
  --policy-pin "$INDEPENDENT_PUBLICATION_POLICY_PIN"
```

Record the independently downloaded consumer installation receipts against the authorized manifest and perform commissioning under its separate enrolled authorities.

## Publication de la version fondatrice

Le flux manuel publie `sovereign-v1.0.0` à partir d’une révision exacte et qualifiée de `main`. Le dossier public associe les logiciels, le manifeste, le dossier d’acceptation et les validations canoniques. Le quorum de publication postquantique signe la révision, l’arbre Git, les empreintes des documents et la période d’autorisation. Obtenez le vérificateur et l’empreinte de la politique par un canal indépendant de la diffusion.

Le dossier d’acceptation v2 exige des engagements d’examen indépendants pour l’autorité permanente du fondateur, la séparation de sa garde personnelle et des pouvoirs constitutionnels et institutionnels, la protection du capital institutionnel et la succession. Les signatures de publication lient ces engagements à la révision exacte. Conservez les preuves sous-jacentes dans les systèmes privés autorisés. La révision gelée et ses fichiers demeurent des pièces d’examen.

Préparez l’inventaire avec `manifest` et consignez les validations GitHub avec `capture-qualification`. Chaque signataire reconstruit la demande avec `prepare` dans son environnement protégé et vérifie les octets avant de signer. Gardez la demande et les fragments de signature hors du dossier public. `assemble` vérifie les signatures distinctes et produit l’approbation pendant sa période de validité.

L’exploitant inscrit l’environnement `sovereign-production-publication` et l’origine HTTPS de préparation. Le premier flux vérifie l’archive publique autorisée et transmet l’identifiant et l’empreinte de l’artefact Actions au flux de publication. Déclenchez les deux flux sur la même révision de `release/sovereign-v1.0.0`. En cas d’interruption, réutilisez l’identifiant du brouillon et le même dossier. Le flux vérifie l’immuabilité et l’inventaire publié. L’adoption constitutionnelle, l’activation financière et la mise en service exigent leurs propres décisions authentifiées.
