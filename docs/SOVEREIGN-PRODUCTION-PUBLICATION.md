# SOVEREIGN Ω v1.0.0 production publication

The official immutable `sovereign-v1.0.0` software uses the repository-attested distribution profile below. It requires exact canonical qualification, an approved manifest, independent deployment review in the protected environment, and authenticated immutable release readback. The retained native-signed delivery profile has its own independent exact-source software acceptance and native publication quorum requirements. Neither profile authorizes role enrollment, continuity or constitutional adoption, financial activation, or commissioning; those remain separate protected Genesis steps.

## Build the repository review candidate

Dispatch **Assemble exact SOVEREIGN founding software candidate** on `main` with the full selected commit. The read-only workflow authenticates the exact canonical workflow matrix and the software, macOS and Windows Actions archives. It reproduces the Git source archive and creates a verifier bundle from the source-matched wheel. The resulting `sovereign-v1.0.0-review-candidate` artifact includes the candidate manifest and qualification records in `software/`, with the producer receipts and product classification alongside that directory.

Carry forward the exact reviewed `software/` bytes. Keep `candidate-receipt.json` and `products.json` outside the publication directory. This initial unsigned inventory covers the native software and source. Review any additional browser assets and their build provenance against the final inventory before seeking its release authorizations. Previously accepted inventories retain their original source and scope.

## Repository-attested software distribution

The repository profile uses a dedicated hosted signer and includes both portable browser files. Qualify the exact source on canonical `main` and dispatch the existing browser wallet workflow from that revision. Retain the immutable browser and native producer IDs. The assembly records the certified portable browser journey against the two distributed files and the separately bundled TEST network journey with its own digests.

Dispatch **Publish attested SOVEREIGN founding software** from the exact authorized release branch. The publish job requires the enrolled `sovereign-production-publication` environment, review by an authorized reviewer other than the dispatcher, the live immutability read credential, and approved `SOVEREIGN_REPOSITORY_SOFTWARE_SOURCE` and `SOVEREIGN_REPOSITORY_SOFTWARE_MANIFEST_SHA256` settings. Confirm the exact generated manifest through the release intake. An interrupted publication can resume using its numeric release ID and the same inventory.

Obtain the approved source, Git tree, manifest SHA-256 and release ID through an independent channel. Use Python 3.12 or later and a GitHub CLI with attestation support. The verifier checks the dedicated hosted workflow's signature and fetches the immutable public tag and every published byte.

```sh
python -m qualification.repository_distribution fetch ./verified-software \
  --source "$APPROVED_SOURCE" --tree "$APPROVED_TREE" \
  --manifest-sha256 "$APPROVED_MANIFEST_SHA256" --release-id "$APPROVED_RELEASE_ID"
```

For a repeat review, run `reverify` from the reviewed verifier checkout against a retained download and the same independently held inputs. It rechecks the live immutable release and exact public inventory both before and after verifying all local files and the publisher attestation. It returns the same software-only receipt without fetching the asset payloads again. Keep the retained directory under the operator's control. If any check fails, investigate the evidence or use `fetch` into a fresh directory.

```sh
python -m qualification.repository_distribution reverify ./verified-software \
  --source "$APPROVED_SOURCE" --tree "$APPROVED_TREE" \
  --manifest-sha256 "$APPROVED_MANIFEST_SHA256" --release-id "$APPROVED_RELEASE_ID"
```

The publisher then runs **Verify and install published SOVEREIGN software** on Linux x86-64, macOS Apple Silicon and Intel, and Windows x64. Each job downloads and authenticates the entire public inventory before installing the wheel and desktop wallet. The Linux job also runs the published validator executable and portable browser wallet and relay. Retain the distinct download, installation and valueless TEST receipts from every runner before recording **GO — SOFTWARE RELEASED**. The hosted tests cover the automated launch paths. Keep any human macOS first-open checks under the applicable Gatekeeper policy as separate evidence.

To repeat consumer verification without publishing again, dispatch that same read-only workflow on the release branch or `verification/sovereign-v1.0.0` at the exact published commit. Supply the independently retained commit, Git tree, manifest digest and release ID.

Before native Genesis admission, verify the official readback and enroll the separate native policy. Reviewers sign the distinct `sovereign.repository-financial-admission.v1` transcript only after software publication. Keep its approval, policy, exact software acceptance and readback in the protected Genesis intake. The signed founding review commits to those files, the exact release manifest and both per-seat runtime inventories. Start Genesis Control with the independently retained `--repository-release-id`, `--repository-manifest-sha256` and `--publication-pin`. The native verifier uses OpenSSL 3.5 or later and libsodium.

## Assemble and approve the native-signed public delivery

Use the exact accepted Git commit and tree for build provenance, product evidence and independent release review. In a flat public directory, place the reviewed assets, the independent `acceptance-record.json` and the enrolled `publication-policy.json`. Keep private evidence, custody details, credentials, genesis signing materials and operator configuration in their authorized systems.

Each of the five JSON documents uses the bounded canonical protocol JSON profile. All tags, source commits and tree identifiers are exact. The identity fields are `repository`, `tag`, `source` and `tree`.

| File | Required contents |
| --- | --- |
| `release-manifest.json` | Schema `sovereign.production-release-manifest.v1`, the identity fields, and `files` mapping each public asset filename to `product`, `bytes` and `sha256`. The inventory includes reviewed source, validator, wallet and verifier files. |
| `acceptance-record.json` | Schema `sovereign.production-software-acceptance.v1`, the identity fields, and `evidence` mapping every `SOFTWARE_REVIEW_EVIDENCE` label in `qualification.production_release` to the dual SHA-384 and SHA3-384 commitment to its independently accepted software review. |
| `qualified-main-runs.json` | The complete `main` push qualification result for the same source, including the job attempts and conclusions. |
| `publication-policy.json` | Schema `sovereign.production-publication-policy.v1`, `threshold`, and `signers` mapping separately enrolled release signer identities to both native public keys. Retain `policy_pin(policy)` through an authenticated channel independent of distribution. |
| `publication-approval.json` | `statement` with schema `sovereign.production-software-publication.v1`, the identity fields, purpose `software-publication`, SHA-256 of the three exact manifest, acceptance and qualification files as `manifest_sha256`, `acceptance_sha256` and `main_qualification_sha256`, and Unix-second `issued_at` and `valid_until`. The `signatures` map holds the enrolled quorum’s native dual-family bundles over `signing_message(statement)`. |

Store the product classifications outside the public directory as a JSON object whose keys are the exact filenames and whose values are the product labels. The manifest checks the inventory and records the hash and size of each exact file. The qualification capture uses the authenticated GitHub CLI and checks the local Git object's tree against the selected tree. When using the hosted review candidate, retain its existing manifest and qualification files. Run these commands when preparing those files manually.

```sh
python -m qualification.production_release manifest ./public-delivery \
  --approved-source "$APPROVED_SOURCE" --tree "$APPROVED_TREE" --products ./products.json
python -m qualification.production_release capture-qualification ./public-delivery \
  --approved-source "$APPROVED_SOURCE" --tree "$APPROVED_TREE"
```

Reviewers authenticate the underlying evidence before issuing their commitments. The software manifest includes the approved validator wheel. During Genesis, the founding quorum binds the separately measured opening and continuing runtimes to the signed financial package. The retained `sovereign.production-release-acceptance.v2` format remains available for historical verification. [Prepare the runtime evidence](SOVEREIGN-MAINNET-IMPLEMENTATION.md#separate-founding-decisions-and-protected-startup)

Each protected release signer uses the authenticated verifier, an independently retained policy pin, the accepted source and tree, and a separately confirmed window. Generate the request from those inputs in the protected environment and compare it byte for byte with the operator's request before reviewing and signing its decoded native transcript. Keep the unsigned request and detached fragments outside public delivery. Each fragment uses the signer name as `authority` and its native dual-family bundle as `signatures`.

Require explicit software review commitments for permanent Founder Authority, the personal custody mechanisms and their separation from institutional and constitutional credentials, enforceable institutional capital controls, succession, and the Genesis and validator enrollment machinery. The publication signatures bind those software reviews to the exact distribution. The verified founding review later binds the actual identities, custody, instruments, runtimes, economics and topology. Obtain both reviews through their enrolled authorities and retain the underlying evidence privately.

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

An authorized repository release operator or service with scoped workflow dispatch prepares the manifest, quorum request, verified ZIP and workflow inputs from the exact accepted records. The software approval is collected through the authorized release intake. The workflow verifies that approval inside the protected GitHub environment. GENESIS CONTROL Ω subsequently authenticates the immutable distribution and starts the separate founding process.

The repository release operator enrolls the `sovereign-production-publication` GitHub environment for `release/sovereign-v1.0.0` and sets its independently approved `SOVEREIGN_PUBLICATION_POLICY_PIN` and `SOVEREIGN_PUBLIC_STAGING_ORIGIN`. An authorized read-only administration credential in `IMMUTABILITY_READ_TOKEN` lets the publisher verify the repository’s live immutability setting. Only the protected publication job receives scoped delivery credentials.

### Scoped release operation

The enrolled operations host runs `sovereign-genesis-release --watch` with a private software operations workspace, exact source and tree, and a directory served at the approved HTTPS origin. Configure its repository credential with Actions write and Environments read access. Use an environment requiring independent deployment review with self-review disabled.

Place the reviewed assets and unsigned controls in `intake/software/`. Provide the product classification, policy pin, HTTPS origin and authorization window in `intake/release-inputs.json` using the fields `products`, `policy_pin`, `origin`, `issued_at` and `valid_until`. The service generates the exact request in `software-handoff/`. Return the enrolled quorum fragments in `intake/publication-signatures.json` as `request` (the request's SHA-256 filename prefix) and `fragments` (the distinct signer responses). The service then assembles the signed archive.

The service verifies the signed archive, live environment, release branch and canonical history before staging. It retains each dispatch intent and reconciles uncertain dispatches against Actions history. After independent staging approval and artifact verification, it requests promotion under the software approval's validity window. It authenticates the resulting public release and retains `release-operation/software-release.json`. The `--legacy-ceremony` option resumes a previously retained ceremony-coupled operation.

### Operator workflow

Create the release branch at the selected qualified main commit. On that branch, dispatch **Stage verified SOVEREIGN founding software** with the exact source, public archive URL and retained archive SHA-256. The read-only job verifies the approved origin, archive digest, live canonical qualification, release quorum and exact public files. It uploads the verified directory as `sovereign-v1.0.0-public-delivery` and records its artifact ID and Actions archive SHA-256. Preserve the staging receipt and archive for retries.

Dispatch **Publish approved SOVEREIGN founding software** on the same revision with the exact source and the staging job's artifact ID and Actions archive SHA-256. The publisher rechecks the exact-source Actions run, release quorum, package bytes and approval window. It records the draft release ID, uploads only missing approved bytes, and rechecks qualification, tag and immutability before public promotion. If interrupted, reuse the recorded `release_id` with the same source and package. The final readback verifies the immutable release and its exact asset inventory.

Obtain an already authenticated verifier and the expected source, tree and policy commitment independently of the download. A complete local copy can be checked offline from any authorized mirror. The offline command authenticates the package and reports the original publication window for archival verification.

```sh
python -m qualification.production_release verify ./public-delivery \
  --approved-source "$APPROVED_SOURCE" --tree "$APPROVED_TREE" \
  --policy-pin "$INDEPENDENT_PUBLICATION_POLICY_PIN"
```

Verify the official public release and download its exact assets with the independently retained source, tree and policy pin. This retrieval uses the public release and tag metadata and the signed inventory.

```sh
python -m qualification.production_release fetch-published ./verified-release \
  --approved-source "$APPROVED_SOURCE" --tree "$APPROVED_TREE" \
  --policy-pin "$INDEPENDENT_PUBLICATION_POLICY_PIN"
```

Record the independently downloaded consumer installation receipts against the authorized manifest. **GO — SOFTWARE RELEASE** means publication and consumer verification are complete. The qualified installed engine can then reach **GO — READY TO INITIATE GENESIS** while the founding-specific inputs are still empty. **GO — GENESIS COMPLETE** follows authorized native activation and verification of the witnessed first block and commissioning receipt. [Protected Genesis session](FOUNDING-QUALIFICATION.md#genesis-control-%CF%89-protected-session)

## Publication de la version fondatrice

Lancez **Assemble exact SOVEREIGN founding software candidate** depuis `main` avec la révision complète choisie. Ce flux en lecture seule vérifie les travaux canoniques, les archives Actions et la concordance du code source. L’artefact `sovereign-v1.0.0-review-candidate` contient le logiciel et les preuves dans `software/`. Conservez `candidate-receipt.json` et `products.json` à l’extérieur du dossier de publication. Cet inventaire initial non signé couvre le logiciel natif et son code source. Examinez tout ajout destiné au navigateur et la provenance de sa compilation dans l’inventaire final avant de demander les autorisations de publication. Les inventaires déjà acceptés conservent leur révision et leur portée d’origine.

### Diffusion avec attestation du dépôt

Qualifiez la révision exacte sur `main` et lancez le flux du portefeuille navigateur depuis cette révision. Conservez les identifiants d’artefacts des compilations et du navigateur. La diffusion inclut les deux fichiers portables liés au reçu certifié TEST. Le réseau TEST préconfiguré possède son propre reçu et ses propres empreintes.

Le flux **Publish attested SOVEREIGN founding software** suit la branche de publication autorisée. L’environnement `sovereign-production-publication` exige la vérification par une personne autorisée distincte de celle qui lance le flux, le contrôle de l’immuabilité et les paramètres approuvés `SOVEREIGN_REPOSITORY_SOFTWARE_SOURCE` et `SOVEREIGN_REPOSITORY_SOFTWARE_MANIFEST_SHA256`. Utilisez le même inventaire et le même identifiant de version numérique en cas de reprise.

Obtenez la révision, l’arbre Git, l’empreinte SHA-256 du manifeste et l’identifiant de version par un canal indépendant. Exécutez la commande `qualification.repository_distribution fetch` ci-dessus avec Python 3.12 ou ultérieur et une version de GitHub CLI qui vérifie les attestations. La commande vérifie le flux signataire et tous les fichiers publics immuables.

Le flux **Verify and install published SOVEREIGN software** vérifie l’inventaire public et installe le paquet Python et le portefeuille sur Linux x86-64, macOS Apple Silicon et Intel, et Windows x64. La tâche Linux exécute aussi le validateur, le portefeuille navigateur et son relais publiés. Conservez les reçus distincts de téléchargement, d’installation et d’opération TEST sans valeur de chaque plateforme avant de déclarer **GO — LOGICIEL PUBLIÉ**. Conservez séparément les vérifications humaines de première ouverture sur macOS avec la politique Gatekeeper applicable. Pour répéter ces vérifications, lancez le même flux en lecture seule sur la branche de publication exacte avec les quatre paramètres retenus.

Pour l’admission à la Genèse, faites signer le document distinct `sovereign.repository-financial-admission.v1` après la publication. Conservez l’approbation, la politique, le dossier d’acceptation et le reçu dans l’espace protégé. L’examen fondateur lie ces documents au manifeste de publication et aux vérifications des environnements de chaque validateur. Lancez le contrôle de la Genèse avec les valeurs obtenues indépendamment de `--repository-release-id`, `--repository-manifest-sha256` et `--publication-pin`. Le vérificateur natif exige OpenSSL 3.5 ou ultérieur et libsodium.

### Diffusion avec signature native

Le flux manuel publie `sovereign-v1.0.0` à partir d’une révision exacte et qualifiée de `main`. Le dossier public associe les logiciels, le manifeste, le dossier d’acceptation et les validations canoniques. Le quorum de publication postquantique signe la révision, l’arbre Git, les empreintes des documents et la période d’autorisation. Obtenez le vérificateur et l’empreinte de la politique par un canal indépendant de la diffusion.

Le dossier `sovereign.production-software-acceptance.v1` exige des engagements d’examen indépendants du logiciel. Ils couvrent l’autorité permanente du Fondateur, les mécanismes de garde, la protection du capital, la succession et la préparation de la Genèse. Le quorum de publication les lie à la révision exacte. Les mesures des validateurs et les autorisations liées à la chaîne effective sont signées dans le dossier de fondation pendant la séance protégée.

Pour une préparation manuelle, créez l’inventaire avec `manifest` et consignez les validations GitHub avec `capture-qualification`. Pour le candidat produit par le flux, conservez les fichiers existants. Chaque signataire reconstruit la demande avec `prepare` dans son environnement protégé et vérifie les octets avant de signer. Gardez la demande et les fragments de signature hors du dossier public. `assemble` vérifie les signatures distinctes et produit l’approbation pendant sa période de validité.

L’exploitant inscrit l’environnement `sovereign-production-publication` et l’origine HTTPS de préparation. Le premier flux vérifie l’archive publique autorisée et transmet l’identifiant et l’empreinte de l’artefact Actions au flux de publication. Déclenchez les deux flux sur la même révision de `release/sovereign-v1.0.0`. En cas d’interruption, réutilisez l’identifiant du brouillon et le même dossier. Le flux vérifie l’immuabilité et l’inventaire publié. L’adoption constitutionnelle, l’activation financière et la mise en service exigent leurs propres décisions authentifiées.
