# SOVEREIGN Ω v1.0.0 production publication

The manual production publisher releases software under `sovereign-v1.0.0`. It requires the canonical `main` qualification matrix for the selected commit, the exact public release package, and a distinct native software publication approval. Constitutional adoption, financial activation, and continuing operator authorization use their own signing and verification paths.

## Assemble and approve the public delivery

Use the exact accepted Git commit and tree for build provenance, product evidence and the independent release review. Retain the complete `qualification.testnet_prerelease.gate(source)` result from authenticated GitHub Actions. The stage contains only artifacts and commitments approved for public release. Keep private evidence, custody details, credentials, genesis signing materials and operator configuration in their respective authorized systems.

Each of the five JSON documents uses the bounded canonical protocol JSON profile. All tags, source commits and tree identifiers are exact. The identity fields are `repository`, `tag`, `source` and `tree`.

| File | Required contents |
| --- | --- |
| `release-manifest.json` | Schema `sovereign.production-release-manifest.v1`, the identity fields, and `files` mapping each public asset filename to `product`, `bytes` and `sha256`. The inventory includes reviewed source, validator, wallet and verifier files. |
| `acceptance-record.json` | Schema `sovereign.production-release-acceptance.v1`, the identity fields, and `evidence` mapping every `REVIEW_EVIDENCE` label in `qualification.production_release` to the dual SHA-384 and SHA3-384 commitment to its independently accepted review. |
| `qualified-main-runs.json` | The complete `main` push qualification result for the same source, including the job attempts and conclusions. |
| `publication-policy.json` | Schema `sovereign.production-publication-policy.v1`, `threshold`, and `signers` mapping separately enrolled release signer identities to both native public keys. Retain `policy_pin(policy)` through an authenticated channel independent of distribution. |
| `publication-approval.json` | `statement` with schema `sovereign.production-software-publication.v1`, the identity fields, purpose `software-publication`, SHA-256 of the three exact manifest, acceptance and qualification files as `manifest_sha256`, `acceptance_sha256` and `main_qualification_sha256`, and Unix-second `issued_at` and `valid_until`. The `signatures` map holds the enrolled quorum’s native dual-family bundles over `signing_message(statement)`. |

Reviewers and signers authenticate the actual evidence before generating the corresponding commitments. Each signer checks the scope, source, tree, files and validity window using independently authenticated inputs. The publication verifier checks the signed record and its exact bindings. Reviewers retain the underlying acceptance decisions independently.

Upload the public directory as one flat GitHub Actions artifact named `sovereign-v1.0.0-public-delivery` from a successful run on the exact canonical repository source. Retain its numeric artifact ID and SHA-256. Preserve the exact staged bytes for a retry. The publisher checks the artifact’s successful run, source, size and digest before unpacking and independently verifies the release quorum and inventory.

## Publish and verify

The repository release operator enrolls the `sovereign-production-publication` GitHub environment for `release/sovereign-v1.0.0` and sets its independently approved `SOVEREIGN_PUBLICATION_POLICY_PIN`. An authorized read-only administration credential in `IMMUTABILITY_READ_TOKEN` lets the publisher verify the repository’s live immutability setting. Only the protected publication job receives its scoped delivery credentials.

Create the release branch at the selected qualified main commit. On that branch, dispatch **Publish approved SOVEREIGN founding software** with the exact source, artifact ID and staged SHA-256. The publisher verifies live canonical qualification and the publication validity window. It records the draft release ID, uploads only missing approved bytes, and rechecks the exact qualification, tag and immutability before public promotion. If interrupted, reuse the recorded `release_id` with the same source and package. The final readback verifies the immutable release and its exact asset inventory.

Obtain an already authenticated verifier and the expected source, tree and policy commitment independently of the download. A complete local copy can be checked offline from any authorized mirror. The offline command authenticates the package and reports the original publication window for archival verification.

```sh
python -m qualification.production_release verify ./public-delivery \
  --approved-source "$APPROVED_SOURCE" --tree "$APPROVED_TREE" \
  --policy-pin "$INDEPENDENT_PUBLICATION_POLICY_PIN"
```

Record the independently downloaded consumer installation receipts against the authorized manifest and perform commissioning under its separate enrolled authorities.

## Publication de la version fondatrice

Le flux manuel publie `sovereign-v1.0.0` à partir d’une révision exacte et qualifiée de `main`. Le dossier public associe les logiciels, le manifeste, le dossier d’acceptation et les validations canoniques. Le quorum de publication postquantique signe la révision, l’arbre Git, les empreintes des documents et la période d’autorisation. Obtenez le vérificateur et l’empreinte de la politique par un canal indépendant de la diffusion.

L’exploitant inscrit l’environnement `sovereign-production-publication`, puis déclenche le flux sur `release/sovereign-v1.0.0` avec la révision approuvée, l’identifiant de l’artefact préparé et son empreinte SHA-256. En cas d’interruption, réutilisez l’identifiant du brouillon et le même dossier. Le flux vérifie l’immuabilité et l’inventaire publié. L’adoption constitutionnelle, l’activation financière et la mise en service exigent leurs propres décisions authentifiées.
