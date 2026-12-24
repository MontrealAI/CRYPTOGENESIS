# Community TEST 00001 · Disposable recovery / Reprise sur données jetables

**Current status / État actuel (23 December 2026):** this is the historical disposable H3 recovery package, not the live H5 network or a complete public deployment. / Ceci est le paquet historique de reprise jetable H3, non le réseau H5 réel ni un déploiement public complet. See the [bilingual portable launch handoff / dossier de déploiement portable bilingue](../../docs/COMMUNITY-TEST-00001-PORTABLE-HANDOFF.md) for current evidence and release acceptance.

**No public endpoint. No real wallet.** For the current field status and historical instructions, see the [bilingual guide](../../docs/COMMUNITY-TEST-00001-REPRODUCTION.md). This checks recovery inside a disposable native fixture. No validator service is installed.

## English

Use Docker Engine on Linux x86-64 with space for a 1 GiB temporary filesystem. Run from a clean checkout of the reviewed integration. Supply only the public continuity archive described below.

```sh
bash deploy/community-test-portable/run.sh /path/to/Community-00001-Continuity.tar
```

Expect `PASS COLD H3 PAYMENT ONLY`, `PASS GUARDED H2`, `PASS atomic public proof store` and exit status 0. Four simulated stores are restored, one payment follows the grant, duplicate attempts are refused and the final supply is checked. A separate OS process reopens the proof store after witness renewal and verifies retained receipt bytes. This tests application recovery inside one container. Removing the container destroys its disposable state. It does not demonstrate a persistent service across machine or container replacement.

## Français

Sur Linux x86-64 avec Docker Engine, prévoir 1 Gio pour le système de fichiers temporaire. Depuis la racine du dépôt, exécuter la commande ci-dessus avec l’archive publique vérifiée. Aucun portefeuille réel, secret ou répertoire privé. Aucun lien public actif.

La reprise doit afficher les trois lignes de réussite indiquées ci-dessus et se terminer avec le code 0. Le scénario restaure quatre magasins de données, vérifie un paiement unique, refuse les doublons et contrôle les 10 000 TEST. Les données sont supprimées à la fermeture du conteneur. Cette vérification ne prouve pas la disponibilité du réseau public.

## Rebuild / Reconstruire

Use the [pinned stock verification procedure](https://github.com/MontrealAI/CRYPTOGENESIS/blob/3b77de52ea318ecf67a57d809a865accff10303c/docs/COMMUNITY-TEST-00001-REPRODUCTION.md) for the two [published TEST files](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/community-00001-test-b1fe8530f7ee). From a separate clean full clone on Ubuntu 24.04 x86-64 with GNU tar, place the verified outer tar outside the checkout and run the following with unused output paths.

```sh
git switch --detach 3b77de52ea318ecf67a57d809a865accff10303c
bash research/genesis_test/community_reproduction/package.sh ../community-00001-TEST.tar ../Community-00001-Continuity.tar
```

[Independent receipt](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7964054428) · SHA-256 `0e4bba5d7b7de83ea63f510c385b4410a08b398c80abeb190db18aa58df669c4`. The workflow checks publisher attestations on the two stock inputs and rebuilds twice. The runner pulls the Docker Official Image by immutable digest. Digest verification checks content identity only. No separate image signature or continuity release attestation is claimed.

A digest failure stops before extraction. Obtain the exact archive again. For platform or Docker errors, use the native Ubuntu path in the guide. Do not add privileges, host directories, provider credentials or wallet state. The historical signed checkout is for offline rebuilds only. The [current controller decision](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7966299462) supersedes historical operator instructions.
