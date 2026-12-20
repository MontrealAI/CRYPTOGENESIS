# Community TEST 00001 · Private validator review / Vérification privée du validateur

**Software only · Aucune mise en service.** This software includes no approved Genesis, roster, voting wallet, commissioned network or external authority. Only a separately verified protected-branch attestation authenticates an archive. Do not install unverified builds. AWS remains excluded except under a separate, exact Founder approval for Community TEST 00001 only. The sole proposed exception covers four private us-east-2 hosts under one disclosed Founder administration, one distinct TEST seat per host, native 3-of-4 finality. Never count these as independent custodians. Require verified 2-of-3 history witness coverage, exclusive persistent signing state, external fencing, approved recovery and a tested C$0 cutoff. This package grants no exception by itself.

**Logiciel uniquement.** Cette distribution ne contient ni Genèse approuvée, ni liste de validateurs autorisés, ni portefeuille de vote. Vérifiez l’attestation de la branche protégée avant toute installation. AWS reste exclu sauf approbation distincte et précise du fondateur pour Community TEST 00001 uniquement. Seule dérogation proposée, quatre hôtes privés en us-east-2 sous une seule administration déclarée du fondateur, un siège TEST distinct par hôte et finalité native de trois sur quatre. Une seule garde administrative. Exiger la disponibilité vérifiée de deux témoins sur trois, un état de signature persistant et exclusif, un verrouillage externe, une reprise approuvée et un arrêt testé à 0 $ CA. Cette distribution seule n’accorde aucune dérogation.

## Verify a delivery / Vérifier une distribution

Use a current GitHub CLI with attestation verification. Obtain the attested revision, archive digest and manifest digest independently through the approved handoff. Use a fresh private directory under a non-root account on Ubuntu 24.04 x86-64. Verify the archive before extraction. Stop on any error, missing pin or unexpected source.

Utilisez une version de GitHub CLI prenant en charge les attestations. Obtenez séparément la révision et les empreintes de l’archive et du manifeste auprès du responsable autorisé. Utilisez un nouveau dossier privé sur Ubuntu 24.04 x86-64 sans privilèges. Vérifiez l’archive avant l’extraction. Arrêtez en cas d’écart ou de donnée manquante.

~~~sh
set -eu
umask 077
archive=sovereign-validator-TEST.tar.gz
repo=MontrealAI/CRYPTOGENESIS
printf '%s  %s\n' "${ARCHIVE_SHA256:?}" "$archive" | sha256sum -c -
gh attestation verify "$archive" --repo "$repo" --deny-self-hosted-runners \
  --source-ref refs/heads/test/v333-operational-publisher \
  --source-digest "${SOURCE_REVISION:?}" --signer-workflow "$repo/.github/workflows/v333-public-input-qualification.yml"
test ! -e SOVEREIGN-Validator-TEST
tar xzf "$archive" --no-same-owner
cd SOVEREIGN-Validator-TEST
./python/bin/python3.12 -ISB verify.py "${MANIFEST_SHA256:?}"
~~~

Expected / Attendu — 770 modules, authority false, activation false. All operational records must remain outside this directory. No registration or key generation takes place. Conservez les données d’exploitation hors de ce répertoire. Aucune inscription et aucune génération de clé.

## Evidence boundary

The native source is f1451c5747db481977bc0b1bf2aac89130108ad7. The recipe reuses the staged builder and standard-input adapter from 85c5a365c22e45f8b766a9e785b2b83de51b71cf without that branch’s publishing workflow. It selects CPython asset 852848282, independently matched in #284. It keeps the original 770 Python modules, native rules, browser core and receipt worker pinned.

The adapter checks four opening seats and the valueless-bounded-validator-expansion-v2 configuration. The browser adapter now decodes and hashes v2 seals using their 3 MiB native budget. Other profiles retain the ordinary 2 MiB bound. The standard-input service can accept a single structured progress frame in a poll request and checks the seal and witness array separately for accept. It preserves normal command limits and enforces bounded line reads. The service has no Internet listener. Its external approval digest and local decision fields require a separately authenticated custodian handoff. They confer no authority on their own.

Each PR runner verifies the archive, starts the disabled service and rejects changes to the service, browser worker or native library. The two jobs compare archive digests, size, manifest, software notices and dependency inventory. The PR exposes only public evidence and cannot attest or publish. On the protected branch, two clean jobs build again. A separate job compares their bytes. A publisher with no checkout attests those bytes, then a fresh consumer downloads and verifies the artifact. The attestation identifies the exact source commit. MANIFEST.json records the immutable recipe Git tree so a merge does not change the runtime. See notices/SOURCES.md for source and licence scope.

A successful software check does not certify deployment, signer persistence, distributed operation or current settlement. Every host must separately pin the system libraries it loads, its approved role, custody, network path and recovery floor.

Never recreate a consumed seat. A restore requires pre-existing persistent databases, an independently authenticated checkpoint from height one or later and a separate decision. Stop on partial or missing records and obtain independent custody review. No recovery of an interrupted opening is qualified.

## Portée des contrôles

Les 770 modules natifs restent inchangés. Les limites de 3 Mio s’appliquent uniquement aux preuves des tours v2. La vérification du démarrage se fait sans autorité ni accès public. Avant fusion, seuls les résultats publics de qualification sont transmis. Après fusion sur la branche protégée, les octets sont comparés, attestés et vérifiés après téléchargement. La garde indépendante, le règlement natif et la reprise restent à démontrer avant toute mise en service.

Ne recréez jamais un siège déjà utilisé. Une reprise exige les bases d’origine, un point de contrôle authentifié indépendamment à partir du premier bloc et une décision distincte. Si les données sont incomplètes, arrêtez et demandez une vérification indépendante.

## Private continuity review / Vérification privée de la continuité

Preserve the complete last checkpoint separately from the local floor digest. When that checkpoint expires, the restore argument must carry both the exact retained checkpoint and a newer, currently valid witness bundle under the same policy at the same height, block and state root. Any gap or discrepancy requires a stop. The floor advances only after the databases and pending-round checks pass. Ordinary intake allows one pending intent. A retry must match its canonical bytes. The four-seat adapter cannot by itself commission an additional operator.

Conservez séparément le dernier point de contrôle complet. Après expiration, la reprise exige la preuve conservée et une nouvelle attestation valide des témoins pour la même politique, la même hauteur, le même bloc et la même racine d’état. En cas d’écart, arrêtez. Une seule demande peut rester en attente. Toute nouvelle tentative doit être identique. L’admission d’un nouvel opérateur exige une procédure distincte.
