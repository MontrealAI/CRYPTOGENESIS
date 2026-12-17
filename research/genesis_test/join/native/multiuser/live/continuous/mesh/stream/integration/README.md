# Payments integration 1 · Private TEST · Essai privé

**HOLD.** This is a local qualification bundle for Debian 13 amd64. It includes the #200 bilingual participant client with the #205 turn admission changes. Use the pinned #202 validator runtime separately. A new fixture has no continuity with any existing community wallet. Do not publish its URL or deploy its loopback authority.

**En attente.** Ce dossier réunit le portefeuille bilingue #200 et la file d’admission #205 pour un essai local sous Debian 13 amd64. Le service #202 reste séparé. Ne jamais créer une chaîne de remplacement pour rétablir le service. Aucun déploiement public ni nouvelle autorité.

## Inputs and assembly

Use [all five published files](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/join1-demo-test-v0.1.0-pre.1) in ASSETS, the [#200 community build](../../../routes/community/README.md) in APP and the [exact #205 source](https://github.com/MontrealAI/CRYPTOGENESIS/tree/d0e84abec452a58fcd9c9fb2bbc52447931df90b/research/genesis_test/join/native/multiuser/live/continuous/overlap) in OVERLAP. Pin the installed files and the independent ZIP digests in [the evidence directory](../evidence). Use absolute paths. Follow the published Debian prerequisites plus jq, curl, libnss3-tools and a Python environment with cryptography for the one-time integration fixture. Never load a real signer or an existing network into this test. Use an isolated tmpfs with adequate free space and an unprivileged account. The minimum measured guest for a signer restart does not size the entire test.

~~~sh
set -eu
umask 077
D=$(mktemp -d)
python prepare.py "$ASSETS" "$APP" "$OVERLAP" "$D/integration"
cmp "$D/integration/BUILD.json" ../evidence/BUILD.json
tar -xzf "$ASSETS/Private-Linux-amd64.tar.gz" -C "$D"
unzip -q "$ASSETS/Website.zip" -d "$D/private/client"
for f in phone watch discovery network
do
  node --check "$D/integration/web/$f.js"
done
bash "$D/integration/test.sh" "$D/private" candidate
~~~

If using the prebuilt private overlay, independently verify its ZIP before extraction and compare BUILD.json and each listed file. It contains no deployed room, TLS credentials, payment wallet, signer package or live network identity. The unchanged relay.py has its own separate historical front end. Use edge.py via test.sh for the integration.

Par défaut test.sh crée un réseau synthétique de laboratoire. La reprise d’une chaîne existante exige son état original et ses journaux exclusifs. L’archive ne contient ni identité de réseau active, ni clé TLS, ni portefeuille. Comparer les empreintes avant toute exécution.

## Recovery and limits

The local runner accepts RESUME_LAB only for a clean, stopped **test** directory created by this very runner, with exclusive, current signer journals and valid test TLS and fixtures. Never use a copy, time-shifted snapshot or uncertain signing state. The same pin remains in use. A clean run must print CHECKPOINT-VERIFIED. If an edge offer survives an interrupted test, retain it, stop and reconcile. Never commission again to bypass a failed resume. After an accepted clean candidate run, the same isolated fixture can run gap once using the original test directory. The gap harness holds one exact signed request at the edge, drains and stops all three local seats and resumes them from the existing journals. This is software testing on one machine.

~~~sh
RESUME_LAB="$ORIGINAL_TEST_DIRECTORY" bash "$D/integration/test.sh" "$D/private" gap
~~~

A fresh fixture pins its chain and ephemeral directory key to the browser test harness, then starts the HTTPS server on loopback. One configured bootstrap is intentionally absent. The other serves a signed directory for an hour. No durable renewal process or independently authenticated web shell is implied. The admission token expires in 75 seconds. Only a verified same-origin ingress can receive a signed write in this version. Multiple independent ingress processes do not share a queue. Monitor stale leases and invalid proofs. No fee or debit follows from HTTP acknowledgment alone.

En cas de doute sur l’état des journaux, arrêter les écritures et conserver les preuves. Ne jamais recréer les signataires. L’essai gap garde une demande en attente, arrête les trois sièges locaux et reprend les journaux originaux. Une seule passerelle d’écriture est active. Le répertoire de test expire au bout d’une heure. La preuve réseau sur appareils physiques reste à faire.
