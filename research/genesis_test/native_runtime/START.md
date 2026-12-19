# Community TEST 00001 · Private validator review / Vérification privée du validateur

**HOLD · Aucune mise en service.** This qualification build has no publisher attestation, approved Genesis, roster, voting wallet, commissioned network or external authority. Do not install or transfer the candidate to any operator. Treat the instructions below as a review of the future verification procedure. No validator belongs on AWS.

**En attente.** Cette version d’évaluation n’a ni attestation du diffuseur, ni Genèse approuvée, ni liste de validateurs autorisés, ni portefeuille de vote. Ne l’installez pas et ne la transmettez pas. La procédure ci-dessous décrit uniquement la vérification à effectuer après publication autorisée. Aucun validateur sur AWS.

## Verify a future authenticated delivery / Vérifier une future distribution authentifiée

Obtain the source revision, publisher workflow, archive digest and manifest digest independently through the approved handoff. Use a fresh private directory under a non-root account on Ubuntu 24.04 x86-64. Verify the archive before extraction. Stop on any error, missing pin or unexpected source.

Obtenez séparément la révision, le processus de publication et les empreintes de l’archive et du manifeste auprès du responsable autorisé. Utilisez un nouveau dossier privé sur Ubuntu 24.04 x86-64 sans privilèges. Vérifiez l’archive avant l’extraction. Arrêtez en cas d’écart ou de donnée manquante.

~~~sh
set -eu
umask 077
archive=sovereign-validator-TEST.tar.gz
repo=MontrealAI/CRYPTOGENESIS
printf '%s  %s\n' "${ARCHIVE_SHA256:?}" "$archive" | sha256sum -c -
gh attestation verify "$archive" --repo "$repo" --deny-self-hosted-runners \
  --source-ref refs/heads/test/v333-operational-publisher \
  --source-digest "${SOURCE_REVISION:?}" --signer-workflow "${PUBLISHER_WORKFLOW:?}"
test ! -e SOVEREIGN-Validator-TEST
tar xzf "$archive" --no-same-owner
cd SOVEREIGN-Validator-TEST
./python/bin/python3.12 -ISB verify.py "${MANIFEST_SHA256:?}"
~~~

Expected / Attendu — 770 modules, authority false, activation false. All operational records must remain outside this directory. No registration or key generation takes place. Conservez les données d’exploitation hors de ce répertoire. Aucune inscription et aucune génération de clé.

## Evidence boundary

The native source is f1451c5747db481977bc0b1bf2aac89130108ad7. The recipe reuses the staged builder and standard-input adapter from 85c5a365c22e45f8b766a9e785b2b83de51b71cf without that branch’s publishing workflow. It selects CPython asset 852848282, independently matched in #284. It keeps the original 770 Python modules, native rules, browser core and receipt worker pinned.

The adapter checks four opening seats and the valueless-bounded-validator-expansion-v2 configuration. The browser adapter now decodes and hashes v2 seals using their 3 MiB native budget. Other profiles retain the ordinary 2 MiB bound. The standard-input service can accept a single structured progress frame in a poll request and checks the seal and witness array separately for accept. It preserves normal command limits and enforces bounded line reads. The service has no Internet listener. Its external approval digest and local decision fields require a separately authenticated custodian handoff. They confer no authority on their own.

Each PR runner verifies the assembled archive, performs disabled startup, and rejects mutations of the service, browser worker and native library. Only public evidence is uploaded. The two runners compare archive size, SHA-256, SHA-512, manifest and dependency inventory. No package or permission to issue attestations is granted by this PR. The final gate remains closed pending complete redistribution notices for linked and embedded components, independent approval and deployment binding, verified custody, certified native settlement and recovery. Each commissioned host must separately verify its loaded system libraries. The ELF report describes direct dependencies, not a measurement of a future host.

Never recreate a consumed seat. A restore requires pre-existing persistent databases, an independently authenticated checkpoint from height one or later and a separate decision. Stop on partial or missing records and obtain independent custody review. No recovery of an interrupted opening is qualified.

## Portée des contrôles

Les 770 modules natifs restent inchangés. Les limites de 3 Mio s’appliquent uniquement aux preuves des tours v2. La vérification du démarrage se fait sans autorité ni accès public. Seuls les résultats publics de qualification sont transmis. La vérification des licences, la garde indépendante, le règlement natif et la reprise restent à démontrer avant toute publication.

Ne recréez jamais un siège déjà utilisé. Une reprise exige les bases d’origine, un point de contrôle authentifié indépendamment à partir du premier bloc et une décision distincte. Si les données sont incomplètes, arrêtez et demandez une vérification indépendante.
