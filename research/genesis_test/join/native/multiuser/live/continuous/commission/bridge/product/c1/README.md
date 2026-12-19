# C1 · Private TEST | Essai privé • HOLD

**Do not deploy.** Offline review only. No authorization to start EC2, open ingress, create a chain, distribute TEST or take payments. No validator keys on AWS. No EC2 change requested.

**Ne pas déployer.** Examen hors ligne uniquement. Aucun démarrage EC2, accès public, lancement de chaîne, versement ou paiement. Aucune clé de validation sur AWS. Le reçu historique de 100 TEST ne prouve pas un solde actuel.

## Reproducible staging installer

Run `python3 -IB stage.py C1.pyz` inside this source directory with the two pinned parent modules present. Compare the digest against the separately verified artifact. Before execution, check the exact workflow, repository, source commit and subject digest of the attestation. Reject a different build or unsigned substitution. The release workflow is for offline staging only.

On a clean unprivileged Linux x86-64 review machine with Python 3.12 or later, run `python3 -IB C1.pyz B2.tar.gz READER.zip NEW_DIRECTORY` with the exact two archives below. Never use an existing destination. The installer verifies both inputs, checks the B2 inventory, tests replica recovery, checks the historical worker and its negative case, and writes an inert C1 directory with local inventory. It omits B2 startup scripts. No field plan is authorized. Never transfer the private receipt to an unapproved host.

## Inputs and reproduction

The unchanged B2 archive must match c88a8da4f89a7eade1762e124adaed100fa918ed9a7a2625dc7b5420de7a92c4 and its prior attestation 83626292. That acceptance covers B2 only. Require separate provenance and review for C1. No source of trust comes from a checksum delivered inside its own archive.

In a fresh unprivileged Linux x86-64 work directory, verify the external package digest first. Extract the verified B2 archive to B1, retaining its inventory. Never run nodectl or bootstrap. In c1 use entrance.mjs, heads.mjs and relay-window.mjs from B1. Use relay.mjs and mesh.mjs from the parent product directory at 4bbd4be4185e60d0a8ac3714dcbd2cc918f69444. Link c1/node_modules and c1/gossip to the corresponding B1 directories. Supply blocks from the private reader ZIP 8a0c04ce239d7e96c66ed1b90e043dfad27a233819ca3871581dc1c070253583. The private inputs are separate from the reproducible installer. No keys or operational roster required.

    B1/node c1/check-replica.mjs blocks recovered
    B1/node c1/check-worker.mjs recovered blocks --corrupt
    B1/node c1/check-worker.mjs recovered blocks
    python c1/check-browser.py recovered

The first three checks passed on Node 24.24.0. The digest error in the negative test is expected. The last check requires Playwright and Chromium. It remains pending here. In-memory libp2p stream pairs simulate transport. The Node worker harness executes only the pinned reader and supplies browser globals. It does not certify a browser, the selected Community core, live settlement or the network.

## Proposed Internet trial • separate approval required

Use only an existing operator-controlled private routed overlay across independent Internet connections. No public listener or new provider. Each machine has one distinct private address and persistent transport ID, a canonical owner-only state directory and an independently checked roster. Enroll once. Refuse missing state, unexpected identity or clock rollback. Keep identity and TLS material outside the package. Two independent non-AWS peers must survive AWS removal. Test two relay providers and a separate client. Record actual host and network independence privately.

Proposed ceiling per host is 600 seconds, 1 CPU, 512 MiB RAM, 256 MiB writable data and 256 MiB combined wire traffic. Require independent host enforcement including overhead and automatic withdrawal. Reconfirm C$0 for the whole window, including retained resources. Stop on uncertainty. Source-restrict the overlay and permit only roster TCP 4401 and owner-only HTTPS 8443 within it. No extra AWS ingress under B2. Pin a browser-trusted name, certificate and owner access policy privately. Reject a missing control.

Bind plan digest to reviewed bytes, roster, seeds, local identity, roles, address, ports, TLS policy, fixed UTC interval, limits and stop owner. Host must authenticate it before prepare and continuously enforce withdrawal. Initialize each SQLite ledger exactly once with identical digest and interval. Use relayWindow for circuits.db (8 MiB) and transferWindow for replica.db (64 MiB), proof.db (36 MiB) and app.db (44 MiB). Charge 4 MiB per circuit and 1 MiB per block. Keep ledgers across restart. Enforce the 36-read / 36 MiB proof ceiling across gateways by activating one reader at a time with conserved remaining capacity. Local meters alone cannot enforce a shared ceiling.

The host integration is outstanding. It must own timers, ingress, storage protection and listener closure. Restore the source from the pinned blocks only. Start the approved mesh, wait for signed candidates and sync an empty second store. Verify all 21 blocks before enabling its gateway. Discovery uses roster seeds. A signed hint conveys no finality. C1 includes the relay server but requires separate client circuit reservation, forced fallback and path evidence. Never treat a second direct connection as a relay.

Cut direct reachability, exercise relay one then relay two, withdraw AWS and the first origin, restart the independent mirror, and fetch from it into another empty store. On Wi-Fi then cellular use the replacement HTTPS name and verify the historical receipt in English and French. Capture redacted UTC times, provider changes, CIDs, budgets and verification verdicts. Stop on mismatch, unexpected routes, budget exhaustion or loss of authorization. Withdraw access first, call stop, confirm listeners closed, enforce the host deadline even on failure, and verify EC2 Stopped. Preserve the state and redacted evidence. Any uncertain stop is a failed test.

## Community Genesis • HOLD

Keep #190 f1451c5747db481977bc0b1bf2aac89130108ad7 tree aec0f1238818588b9dffd60c5611fb7d378798bd and all 770 modules. Pin runtime, dependencies, configuration, verifier and proposed Genesis digest separately. Confirm A/B/C then B/C/D, independent non-AWS custody, W1–W3 with two eligible witnesses across both phases and family coverage, and replacement access through #184. Require exact-profile isolated rehearsal and separate Founder approval before initialization.

Following authorization, prove fresh native settlement, wallet recovery and a second payment after original infrastructure withdrawal on one continuous chain. Require separate public approval before sharing one bilingual entrance.

Discover → Watch → Get TEST → Pay → Verify → Introduce
Découvrir → Suivre → Obtenir des TEST → Payer → Vérifier → Inviter

## Décision opérationnelle

Essai proposé de dix minutes sur un réseau privé reliant des sites indépendants. Coût supplémentaire maximal de 0 $ CA. Vérifier les limites, l’identité, les autorisations et l’arrêt automatique avant toute mise en service. Retirer AWS et la première adresse, puis vérifier le reçu depuis une copie indépendante sur Wi-Fi et réseau cellulaire. Fermer les accès et confirmer l’arrêt. Les engagements des opérateurs et des témoins restent à confirmer. La création de la chaîne et son ouverture au public exigent deux décisions distinctes du fondateur.
