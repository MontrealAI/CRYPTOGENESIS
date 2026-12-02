# Reproducing the seven valueless successor campaigns

[Français](#reproduire-les-sept-campagnes-du-successeur) · [Capacity matrix](STELLAR-SCALE.md) · [GitHub qualification runs](https://github.com/MontrealAI/CRYPTOGENESIS/actions/workflows/stellar-scale.yml)

Select a reviewed successor commit. Obtain its full 40-character SHA through a trusted channel. Use Linux, Git, OpenSSL, libsodium, libseccomp and the pinned Python dependencies. The hosted workflow pins its Python container by digest. A new working directory outside the checkout is required. Each run creates ephemeral valueless keys locally, validates its own native outcomes, and reopens signed evidence in fresh interpreter processes. Fresh runs generate different test keys and different certified heads. Retain the separately obtained native checkpoint for verification of a particular history.

```sh
git checkout --detach "$TRUSTED_SOURCE"
test "$(git rev-parse HEAD)" = "$TRUSTED_SOURCE"
python -m venv /tmp/sov-stellar-venv
. /tmp/sov-stellar-venv/bin/activate
python -m pip install -r sovereign_compute/requirements.txt -r sovereign_compute/prague-requirements.txt
work=$(mktemp -d)
mkdir "$work/receipts"
for case in SS-01 SS-02 SS-03 SS-04 SS-05 SS-06 SS-07; do
  python -m qualification.stellar_release_gate run "$case" "$work/$case" --source "$TRUSTED_SOURCE" || exit 1
  cp "$work/$case/$case.json" "$work/receipts/" || exit 1
done
python -m qualification.stellar_release_gate register "$work/receipts" "$work/stellar-register.json" --source "$TRUSTED_SOURCE"
```

| Case | What the gate requires |
|---|---|
| SS-01 | 129 concurrently funded native work orders, 4,097 Prague application obligations with individual proofs, two settlements and 4,095 refunds, separate funding and duplicate controls. |
| SS-02 | 65 signed review renewals, 64 archived and one hot, a cold native replay and a 16-transition portable segment bound to two retained endpoints. The real technological transitions have a separate lifecycle workflow. |
| SS-03 | 129 certified and replayed asset registrations, operation at address 129, complete lookup from nine independent read-only partitions, refusal of stale and revoked rights and the SQLite cost comparison through 16,384 projected rows. |
| SS-04 | 34 genuine operations in 34 authorized stages, 55 certified blocks, recovery of 1,025 structural stages and a separate owner-signed charter with two delegates, two procurement grants and revocation. |
| SS-05 | 1,027 canonical accounts, 323 signed registrations, 324 certified blocks and a changed balance rejected. The separate disk projection measures 131,073 account and 4,097 contract records. |
| SS-06 | 71 certificates, owner-independent authorization of a 48-to-64 native reservation increase, preservation of funded escrow, settlement and exactly one final spend of two signed conflicting claims. |
| SS-07 | Eight synchronous Wasm frames, rejection of frame nine, 40 metered read-only calls across bounded pages and a native replay after step 16. The separate signed Prague history commits 9, 10 and 12 synchronous frames and rolls back six rejected calls. |

SS-07 retains both native checkpoints in a version 2 receipt. Obtain both from a separately trusted operator when verifying those existing histories. Earlier source revisions retain their original single-history verification code. [Synchronous Prague verification](PRAGUE-SYNCHRONOUS-FRAMES.md)

The PR jobs have read-only repository access. Their artifacts contain only the seven narrow receipts, a register and the original workflow metadata. Each receipt has exact effects, locally measured time and memory, the public native checkpoint and digests of the campaign observations. Arbitrary strings, wallet files, raw directories and signing material are excluded by construction. To retain signed histories locally, use the underlying campaign commands in the architecture guides and keep their detached checkpoints. The source-based reproduction above regenerates the test material.

A qualifying push to canonical `main`, or a manual run from that branch, also produces a GitHub OIDC attestation of the register. Download the seven named case artifacts, the register, and the detached attestation from that exact run. Keep just the seven case JSON files in the receipts directory. Verify the attestation with the independent source and workflow identity, regenerate the register, then compare exact bytes.

```sh
gh attestation verify stellar-register.json --bundle stellar-register.sigstore.json \
  --repo MontrealAI/CRYPTOGENESIS --source-digest "$TRUSTED_SOURCE" \
  --signer-workflow MontrealAI/CRYPTOGENESIS/.github/workflows/stellar-scale.yml \
  --source-ref refs/heads/main
python -m qualification.stellar_release_gate register receipts reproduced.json --source "$TRUSTED_SOURCE"
cmp stellar-register.json reproduced.json
```

For durable retention, select the numeric run ID on the trusted canonical revision and use an authenticated GitHub CLI with read access to Actions. The collector checks the outer ZIP digests, verifies the signed run and source, and reconstructs the register before creating the destination. Its transport receipt records each GitHub artifact ID and expiry date. Preserve the directory and a separately trusted Sigstore root to repeat verification after hosted artifacts expire.

```sh
python -m qualification.stellar_hosted_evidence collect ./stellar-evidence --source "$TRUSTED_SOURCE" --run "$RUN_ID"
python -m qualification.stellar_hosted_evidence verify ./stellar-evidence --source "$TRUSTED_SOURCE" --run "$RUN_ID" --trusted-root /trusted/trusted_root.jsonl
```

Only the campaign evidence is qualified by this workflow. Hosted runners share an administrative trust domain. Operators, witnesses, physical custody, commercial evidence and financial activation retain separate authorization.

### Retained canonical run

The seven hosted campaigns passed on source `269004a16f0e64817557adf7693503d78c243107`. GitHub signed the register in attempt 1 of run 46959555157. The snapshot preserves the original nine Actions ZIPs, their transport metadata, the detached signature and the individual case receipts. This successor run qualifies the stated valueless experiments. It uses a later revision than the first testnet release candidate. [Canonical run](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/46959555157) · [Retained evidence](../evidence/stellar-hosted/269004a16f0e/)

From a checkout containing the verifier, use a separately trusted source SHA and confirm the numeric run ID before verifying.

```sh
snapshot=evidence/stellar-hosted/269004a16f0e
(cd "$snapshot" && sha256sum --check SHA256SUMS)
python -m qualification.stellar_hosted_evidence verify "$snapshot" \
  --source "$TRUSTED_SOURCE" --run 46959555157
```

## Reproduire les sept campagnes du successeur

Obtenez l’empreinte Git complète de 40 caractères par un canal de confiance. Utilisez une copie propre, Linux, les dépendances de calcul indiquées et un répertoire neuf à l’extérieur du dépôt. Les commandes ci-dessus exécutent les sept campagnes et reconstruisent le registre. Chaque nouvelle campagne génère ses propres clés d’essai sans valeur financière. Pour vérifier un historique déjà créé, conservez séparément ses points de contrôle.

| Cas | Condition vérifiée |
|---|---|
| SS-01 | 129 mandats natifs financés simultanément, 4 097 obligations applicatives avec preuves individuelles, deux règlements, 4 095 remboursements et protection contre les doubles paiements. |
| SS-02 | 65 renouvellements de preuves signés, 64 enregistrements archivés, un actif, rejeu à froid et segment de 16 transitions lié à deux ancrages. |
| SS-03 | 129 actifs certifiés, utilisation du 129e, recherche complète dans neuf partitions, rejet des preuves périmées ou révoquées et comparaison avec SQLite jusqu’à 16 384 entrées structurelles. |
| SS-04 | 34 étapes d’opérations autorisées, 55 blocs certifiés, 1 025 étapes structurelles et une charte hiérarchique avec deux délégataires, deux mandats d’approvisionnement et révocation. |
| SS-05 | 1 027 comptes natifs, 323 inscriptions signées, 324 blocs certifiés, refus d’un solde modifié et projection distincte de 131 073 comptes et 4 097 contrats. |
| SS-06 | 71 certificats, expansion gouvernée de 48 à 64 contrats, maintien et règlement du séquestre et une seule dépense finale parmi deux propositions concurrentes. |
| SS-07 | Huit cadres Wasm synchrones, refus du neuvième, 40 appels en lecture seule et reprise après la seizième étape. Un historique Prague distinct certifie 9, 10 et 12 niveaux synchrones et l’annulation intégrale de six appels refusés. |

Le reçu SS-07 version 2 contient deux points de contrôle natifs. Obtenez-les auprès d’un opérateur de confiance pour vérifier ces historiques précis. Les versions antérieures du code conservent le vérificateur de leur reçu d’origine. [Vérification du profil Prague](PRAGUE-SYNCHRONOUS-FRAMES.md)

Les travaux des demandes de fusion disposent d’un accès au dépôt en lecture seule. Les résultats publiés comprennent les compteurs autorisés, des empreintes de preuves, les ancrages natifs et les mesures de ressources. Une modification du code sur la branche canonique, ou une exécution manuelle depuis cette branche, déclenche aussi l’attestation OIDC du registre. Téléchargez l’attestation et les sept reçus du même travail, vérifiez la révision attendue, reconstruisez puis comparez le registre octet par octet avec les commandes ci-dessus. Pour conserver les historiques signés, employez les commandes détaillées des guides et archivez séparément leurs ancrages. La vérification par un opérateur indépendant, la garde physique et l’activation financière requièrent d’autres autorisations.

Pour conserver durablement les reçus, utilisez les commandes `collect` et `verify` ci-dessus avec le numéro de l’exécution canonique et la révision de confiance. La collecte nécessite un accès en lecture aux artefacts GitHub Actions. Elle vérifie les empreintes des archives, l’identité du flux, la branche `main`, l’exécution signée et le registre reconstruit. Le fichier `transport.json` contient les identifiants et dates d’expiration réellement fournis par GitHub. Une copie locale et une racine Sigstore obtenue séparément permettent ensuite une vérification hors ligne.

### Exécution canonique archivée

Les sept campagnes hébergées ont réussi à la révision `269004a16f0e64817557adf7693503d78c243107`. GitHub a signé le registre lors de la première tentative de l’exécution 46959555157. Les neuf archives ZIP d’origine, leurs métadonnées de transport, la signature détachée et les reçus de chaque campagne sont conservés dans le dépôt. Cette qualification porte sur les expériences sans valeur financière du successeur, à une révision postérieure à la première version candidate du réseau d’essai. [Exécution canonique](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/46959555157) · [Preuves archivées](../evidence/stellar-hosted/269004a16f0e/)

Depuis une copie contenant le vérificateur, obtenez la révision de confiance par un canal distinct, confirmez le numéro de l’exécution, puis utilisez les deux commandes de la section anglaise pour contrôler les empreintes et vérifier la signature.
