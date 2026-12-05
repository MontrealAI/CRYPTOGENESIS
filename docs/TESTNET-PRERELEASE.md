# Publishing and verifying the valueless testnet release

The release workflow assembles tested software for `sovereign-testnet-v0.1.0-rc.7`. A push to `main` runs qualification. After qualification passes, create `release/sovereign-testnet-v0.1.0-rc.7` at the reviewed commit in canonical `main` history. The publisher also accepts an explicit dispatch on that branch. If the gate starts early, rerun it on the same commit after the required evidence is ready. [RC.1 published artifacts](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.1) · [RC.2 published artifacts](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.2) · [RC.3 published artifacts](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.3)

Pour préparer `sovereign-testnet-v0.1.0-rc.7`, attendre la qualification sur `main` et créer `release/sovereign-testnet-v0.1.0-rc.7` à la révision examinée. Le flux peut être déclenché explicitement sur cette branche. Vérifier ensuite l’attestation de `SHA256SUMS` et comparer les octets téléchargés à ce manifeste.

The gate discovers GitHub Actions run IDs from the commit’s check records. It reads each original run and verifies its repository, workflow path, push event, main branch, commit and complete enrolled job roster. Every required job must have succeeded. The same discovery path supplies independent checkpoint references to the post-publication consumer.

Le contrôle retrouve les exécutions GitHub Actions dans les vérifications associées au commit. Il confirme le dépôt, le flux de travail, la branche principale, l’événement de poussée, le commit et tous les travaux attendus. Chaque travail requis doit avoir réussi. Le vérificateur après publication utilise la même méthode pour retrouver les points de contrôle.

RC.7 adds a separate exact-source producer for `sponsor-bound-frontier-capture.zip`. Linux x86-64 and arm64 each replay the 25 certified blocks from a separately delivered head, restore a keyless observer and verify four new receipts and four historical RC.5 receipts with an installed wheel. The published Linux consumer repeats the exercise with the released wheel. The historical refund is rebuilt from its archived signed commission and refund. The signed release manifest also covers `portable-institutional-qualification.json` and the bilingual `worldwide-operator-kit.zip`. Each desktop consumer checks the kit against the selected Git commit, the documentation archive and every entry in its internal manifest.

La RC.7 ajoute un producteur distinct pour `sponsor-bound-frontier-capture.zip`. Sous Linux x86-64 et arm64, chaque machine rejoue 25 blocs certifiés à partir d’une tête reçue séparément, restaure un observateur sans clé et vérifie quatre reçus récents et quatre reçus de la RC.5 avec le paquet Python installé. Le vérificateur Linux après publication recommence avec le paquet publié. Le remboursement historique est reconstruit à partir du mandat et du remboursement signés d’origine. Le manifeste signé couvre aussi `portable-institutional-qualification.json` et la trousse bilingue `worldwide-operator-kit.zip`. Chaque système vérifie cette trousse contre le commit choisi, l’archive documentaire et chacune des entrées de son manifeste interne.

The separate `populated-frontier-capture.zip` gate requires 32,776 certified accounts on canonical `main`. A prospective 17-unit obligation settles and a five-unit obligation expires and refunds. A second runner restores the witnessed checkpoint and repeats process interruptions after the vault withdrawal and after the Frontier payment. The release consumer repeats both recoveries from the published archive. Pull requests use 31 accounts for this additional gate.

L’archive distincte `populated-frontier-capture.zip` doit qualifier 32 776 comptes certifiés sur `main`. Un mandat prospectif de 17 unités est réglé et un mandat de cinq unités est remboursé après expiration. Une deuxième machine restaure le point de contrôle attesté et répète les interruptions après le retrait du coffre et après le paiement Frontier. Le vérificateur recommence ces deux reprises avec l’archive publiée. Les demandes d’intégration utilisent 31 comptes pour cette vérification supplémentaire.

The source includes the bilingual changelog, operator instructions and the archived public Network 001 explorer. The documentation ZIP contains these materials separately. Independent endpoints, disaster recovery operators, real-value settlement, externally reviewed reserves and owner authorizations have separate requirements. Downloading, building or publishing the software performs no network commissioning.

The release also includes `monetary-arithmetic.json`. A hosted producer obtained 14 expected results using the Z3 executable. The replay job checks the exact two models through the shared library before publication. Repeat the comparison from the tagged source with `python -m qualification.monetary_proofs verify monetary-arithmetic.json`. [Arithmetic scope and controls](MONETARY-ARITHMETIC.md)

## Contents and verification

1. Obtain `SHA256SUMS`, `SHA256SUMS.sigstore.json` and the desired assets from the release. Obtain the independent expected commit through the approved source review. Check that the Git tag and `provenance.json` match that commit.
2. Use a recent GitHub CLI with attestation support. The following command authenticates GitHub's build provenance for the checksum manifest. The checksums authenticate the listed downloads. For a complete local download, run both commands in the release directory.

```sh
gh attestation verify SHA256SUMS --bundle SHA256SUMS.sigstore.json \
  --repo MontrealAI/CRYPTOGENESIS \
  --signer-workflow MontrealAI/CRYPTOGENESIS/.github/workflows/testnet-prerelease.yml \
  --source-digest "$REVIEWED_SHA" --source-ref refs/heads/release/sovereign-testnet-v0.1.0-rc.7
sha256sum --check SHA256SUMS
```

3. Install the Python wheel in a fresh environment or follow the Linux, macOS or Windows wallet instructions for the relevant installer. The native ELF is Linux amd64 and dynamically links CPython and the host libraries. Use its matching Linux runtime, or use the qualified Linux amd64 OCI archive and its installed-image CycloneDX inventory. Set the executable bit on the downloaded ELF before running `./sovereign-validator-linux-amd64 doctor`. The inventory beside the source archive reports the build host runtime. Platform wallet bundles can carry additional runtime dependencies documented for that platform.
4. `provenance.json` identifies the workflow runs, jobs and immutable upstream artifact IDs used. `native-readiness-4.zip`, `native-readiness-7.zip`, both cross-host cohort ZIPs, the Ω Assets reference ZIP and the productive/commercial lifecycle ZIP carry separate public receipts. Download all assets again for a checksum discrepancy. Where you trust an external observer, compare its independently retained chain/checkpoint pins during replay.

## What the publisher checks

The gate requires a completed, successful `push` on `main` for the exact source in every listed workflow and a success conclusion for its jobs. It checks artifact ID, source head, byte size and SHA-256 before selecting software for publication. The macOS and Windows archives bind to the successful job's attempt number. GitHub retains diagnostic archives from failed attempts under distinct names. Public proof bundles must match their reviewed file lists and source digests. The verifier rejects unexpected paths, signer-key material, changed financial-activation declarations and duplicate artifact IDs. The Linux executable and image, source, wheel and wallet bundles come from the qualification build jobs. The source archive must reproduce the reviewed Git tree. The installed image SBOM must identify the release source and exact OCI archive. Publication never force-updates a tag or replaces uploaded bytes. A rerun can finish an incomplete draft when its source, metadata and existing file digests match.

| Required workflow | Scope |
| --- | --- |
| `qualification.yml` | Full baseline suite, standard native 4/7 rounds, recovery, CometBFT, deterministic Linux executable, image, inventory and wheel |
| `native-arm-reserves.yml` and `host-ceremony.yml` | Arm64 reserve implementations and separate four/seven validator hosted cohorts |
| `wallet-macos.yml` and `wallet-windows.yml` | Native platform wallet packaging and user journeys |
| `sovereign-compute-research.yml` and `sovereign-native-compute.yml` | Detached Compute and integrated native execution |
| `sovereign-omega.yml` and `sovereign-economic-genesis.yml` | Integrated valueless economic and isolated execution histories |
| `omega-assets.yml` | Certified assets, commerce, wallet and usage proofs |
| `assurance-routing.yml` and `assurance-sodium-compatibility.yml` | Current monitoring/routing implementation and public runtime-provider compatibility |
| `testnet-lifecycle.yml` | CPython 3.12 Prague/portable execution, public research, commercial operations, four native evolution transitions and cold replay |
| `stellar-scale.yml` | Seven valueless successor campaigns and signed native account expansion with cold recovery |
| `universal-programmability.yml` | Compiler rebuild, native Wasm and Prague execution, ethers read tooling, governed application storage expansion and clean Linux x86-64 and Arm64 replay |
| `frontier-capture.yml` | Prospective funding, public-data measurement, native reward settlement and expiry, licensed use, model checking and clean Linux x86-64 and Arm64 replay and recovery |

The native account campaign release asset includes the signed history, content-addressed snapshot and cold-replay receipt. The consumer obtains the head separately from the exact-source producer. [Account campaign](NATIVE-ACCOUNT-STATE.md)

Le paquet des comptes natifs contient l’historique signé, l’instantané adressé par empreinte et le reçu de rejeu à froid. Le vérificateur obtient la tête séparément auprès du producteur de cette révision. [Essai des comptes natifs](NATIVE-ACCOUNT-STATE-FR.md)

The release's `universal-evolution-testnet.zip` holds the public genesis, nine signed logical block records, both checkpoints, four local peer observations and a source-bound report. The producer first verifies the actual JSON and compressed SQLite eras. The offline reader recreates the post-transition native store from the retained signed records. The original database digest is a producer observation. GitHub supplies the producer's checkpoint to a second runner separately from the ZIP. This is one hosted run. Independent observers can retain the terminal pins through a separate channel.

To verify from the matching source checkout after unpacking the archive, run:

```sh
python -m qualification.evolution_receipt verify PATH_TO_UNPACKED_ARCHIVE --pins TRUSTED_PINS.json --source EXACT_GIT_COMMIT
```

The pinned external EMERGENCE and NanoDA proof studies retain their historical branches and specialist proof-replay procedures. They describe their own upstream research revisions. Their historical success is separate from the current release decisions.

The RC.6 Linux consumer installs the downloaded wheel outside the checkout and runs its public verifier on each Frontier Capture payment or refund certificate. It uses the separately downloaded producer checkpoint and reconciles the results to the cold replay. The receipt records the wheel digest, individual decisions and principal, paid, refunded and reserved amounts.

Pour la RC.6, le vérificateur Linux installe la roue Python téléchargée hors du dépôt et contrôle chaque certificat de paiement ou de remboursement de Frontier Capture. Il utilise le point de contrôle du producteur obtenu séparément et rapproche les montants avec ceux du rejeu à froid. Le reçu conserve l’empreinte de la roue, les décisions individuelles et les montants engagés, versés, remboursés et réservés.

The original release and verification workflows remain available from their versioned branches. Follow the instructions in that release’s immutable source when reproducing a historical release.

The detached attestation identifies the authorized GitHub workflow execution. Legal title, an owner's signature, organizationally independent custody and production activation are outside its scope. The workflow never moves its tag. Administrators control GitHub's repository-level release immutability setting.

### Publish a successor to RC.9 / Publier une version après la RC.9

Record the owner’s delegation, authorized selection of the exact valueless source and the repository administrator’s live immutability verification. After all 25 canonical `main` push workflows and 87 job records are qualified, an authorized release operator selects that source on `release/<tag>` and manually runs **Publish qualified valueless testnet software** on that branch. Supply the exact valueless `sovereign-testnet-v0.1.0-rc.N` tag (`N` greater than 9) as `release_tag` and the 40-character approved source as `approved_source`. Branch creation and pushes do not publish successors. For a retry, supply the same tag and source and the retained `release_id`. The publisher checks live immutability before draft creation and again before public promotion. Retain the exact-source qualification and dispatch receipts. The integrated production candidate receives its final pre-launch review separately. [Owner authorization](https://github.com/MontrealAI/CRYPTOGENESIS/issues/69#issuecomment-7444875598)

Consignez la délégation du propriétaire, la sélection autorisée de la révision exacte sans valeur et la vérification en direct du paramètre d’immuabilité par un administrateur du dépôt. Une fois qualifiés les 25 flux de poussée sur `main` et leurs 87 enregistrements de travaux, l’opérateur autorisé choisit cette révision sur `release/<tag>` et déclenche manuellement **Publish qualified valueless testnet software** sur cette branche. Dans `release_tag`, indiquez l’étiquette exacte `sovereign-testnet-v0.1.0-rc.N` sans valeur financière (`N` supérieur à 9). Dans `approved_source`, indiquez les 40 caractères de la révision approuvée. La création d’une branche ou une poussée ne déclenche pas la publication d’une version ultérieure. Pour reprendre, indiquez la même étiquette, la même révision et le `release_id` conservé. Le flux vérifie le paramètre d’immuabilité avant la création du brouillon et avant sa mise en ligne. Conservez les reçus de qualification de la révision exacte et de déclenchement. La version de production intégrée fait l’objet d’un examen final distinct avant son lancement. [Autorisation du propriétaire](https://github.com/MontrealAI/CRYPTOGENESIS/issues/69#issuecomment-7444875598)

Run **Verify published valueless RC on clean machines** on the corresponding `verification/<tag>` branch with the exact tag, source and independently retained manifest SHA-256. Retain the Linux, macOS and Windows results for the downloaded release.

Déclenchez **Verify published valueless RC on clean machines** sur la branche `verification/<tag>` correspondante avec l’étiquette, la révision et l’empreinte SHA-256 du manifeste conservée indépendamment. Conservez les résultats Linux, macOS et Windows obtenus avec la version téléchargée.

### Resume an interrupted publication

The publish step records the numeric GitHub release ID in its log and job summary as soon as GitHub creates the draft. To resume a draft missing from GitHub’s tag or list views, run the same publication workflow on its release branch and enter the recorded ID in `release_id`. The publisher reads that exact release with its scoped workflow token, checks its tag, source, notes and title, verifies any prior attachments, and uploads only missing files. An occupied tag with no verified release ID requires investigation. The final read checks the published inventory and immutable status.

### Reprendre une publication interrompue

Dès la création du brouillon, l’étape de publication inscrit son identifiant numérique GitHub dans le journal et le résumé de la tâche. Si les vues par étiquette ou par liste omettent le brouillon, relancez le même flux sur la branche de publication et entrez cet identifiant dans `release_id`. Le vérificateur contrôle l’étiquette, la révision, les notes, le titre et les fichiers déjà joints avant d’ajouter les fichiers manquants. Une étiquette occupée sans identifiant vérifié exige un examen. Une dernière lecture contrôle l’inventaire publié et son état immuable.

## Reproduce the source capacity inventory

The release publishes `source-coverage.json` and `source-limits.csv`. The first binds every tracked path to its Git object and identifies the inspection method or exclusion. The second records candidate bounds and their classifications. Rows marked `unresolved; human review` require a subsystem review. A static match alone establishes neither a safe operating capacity nor a demonstrated bottleneck. On Ubuntu 24.04, run the following commands from the verified release checkout using the system Python 3 interpreter.

```sh
python3 -m qualification.stellar_limits --revision HEAD --coverage rebuilt-coverage.json > rebuilt-limits.csv
cmp rebuilt-coverage.json /path/to/downloads/source-coverage.json
cmp rebuilt-limits.csv /path/to/downloads/source-limits.csv
```

**Français.** L’inventaire associe chaque fichier suivi à son objet Git et chaque limite repérée à une classification. Les entrées qui demandent un examen humain restent ouvertes. Exécutez les mêmes commandes depuis la révision publiée avec Python 3 du système sous Ubuntu 24.04 pour comparer l’inventaire aux deux fichiers téléchargés.
