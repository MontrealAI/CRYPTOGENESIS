# Native history for the browser regression · Historique natif pour le navigateur

**Disposable TEST only. One local process creates ephemeral roles.** This directory is a development fixture. Keep the generator and working directory out of NODE, wallets, websites and release archives. No existing chain, operational journal, participant record or financial asset enters this process. Reproduction always changes the TEST identity. The original history for the measured run is the proof archive.

**Essai synthétique sans valeur.** Les rôles temporaires résident en mémoire sur un seul ordinateur. Ne jamais publier le dossier de travail, les portefeuilles ou le générateur dans une trousse de déploiement. Aucun rôle indépendant, aucune disponibilité publique et aucune perte physique d’hôte ne sont démontrés. Une nouvelle exécution produit un identifiant différent.

## Why a new fixture was needed

The prior 515-block historical archive has no active signing roles or corresponding browser wallet. This test requires a browser-owned account already funded under the same chain as a later payment. The new history retains its original roles in memory from the first certified block until the payment is checked. The first checkpoint and genesis identity remain constant. The TEST native ledger executes each block under its ordinary rules. The client checks the resulting certificates, checkpoints and settlement proofs.

| Heights | Event |
| --- | --- |
| 1 | Native TEST Compute profile admission on the same staged configuration as the browser. No product capability is opened by this transaction. |
| 2 | Signed grant request from the original wallet. A native sponsor pays 100 TEST to the wallet and 14 TEST in fees. |
| 3–515 | 513 sponsor transfers of 1 TEST each, with a 9 TEST fee each. Sponsor starts with 9,799 and retains 4,555. The guest retains 100 with nonce zero. |
| 516 | The recovered wallet signs a new transfer. One native settlement and one nonce increment are expected. |

The old v1 manifest and full feed exist on the local producer for compatibility checks. Their construction and storage grow with the history. The browser path uses the compact projection and linked native chunks. The finite test length and the temporary producer’s object bound are not synchronization rules.

## Reproduce the producer · Reproduire la source

Use the verified [Beacon installation](../../beacon/START-HERE.md), including its Python environment and the unmodified [two-front application](../../fronts/README.md). Set BEACON_HOME to the absolute installed directory. Set FRONTS to the authenticated application directory and RUN to a new private directory, mode 0700, shared only with this test harness. Start in this source directory. Run the browser driver from the parent instructions in a separate process.

~~~sh
set -eu
umask 077
export BEACON_HOME
. ./environment.sh
python -P -u build.py "$FRONTS/web" "$RUN"
~~~

The producer accepts no network connections. It creates RUN/public with chain anchors, linked chunks and public proof objects. It waits for complete browser POST envelopes, made visible atomically at RUN/grant and then RUN/payment by the private driver. At each wait it renews the current checkpoint every 14 seconds. The driver can request early renewal by creating RUN/renew. It must withhold delivery of the payment until block 515. The producer verifies admission before advancing. It rejects a changed request ID or a payment from any other owner. The final hold lets the browser complete independent verification. Create RUN/stop only after verification. Each wait expires after two hours. No signing keys are persisted and the generator cannot resume an abandoned history.

Le générateur ne reçoit aucune connexion réseau. Il attend la demande signée du portefeuille initial, puis le paiement du portefeuille restauré au bloc 515. Les signatures ne sont jamais recréées à partir d’une sauvegarde de validateur. Seul le navigateur reprend sa synchronisation. Utiliser un dossier privé neuf et ne jamais relier ce banc d’essai à un service public.

## Verify the measured archive · Vérifier l’archive

The [final native audit](evidence/native.json) verifies the block 2 grant of 100 TEST, the unchanged guest balance at heights 511, 512, 513 and 515, and a single outbound payment of 3 TEST plus 9 TEST in fees at height 516. The restored wallet finished with 88 TEST and nonce 1. Supply remained 10,000 including 4,640 in fees. The linked graph contains 2,066 objects totaling 285,468,728 payload bytes. The archive adds six selected v1 prefixes and the two verification anchors.

Le bloc 516 a réglé 3 TEST et prélevé 9 TEST de frais. Le portefeuille restauré détenait ensuite 88 TEST et son compteur d’opérations valait 1. La somme de tous les soldes demeure de 10 000 TEST.

Check the [published digest](evidence/ZIP.sha256) of the private proof archive before extraction. Use only its extracted directory for SOURCE. Authenticate the digests of the first pins and block 516 target independently. Compare the output with the measured record. The checker disables native signing. It follows the linked proof objects by CID, replays every certificate, witness statement and settlement at issuance, checks transaction uniqueness, and reconciles every balance and nonce with the expected transitions. It also regenerates selected v1 receipt roots. It reads no browser storage, feeds, passwords, private signer state or eligibility information.

~~~sh
set -eu
umask 077
export BEACON_HOME
. ./keyless.sh
PINS_SHA256=43cb86ccae2644a9236e4d06f00a4ce89a955111b61c8edf72853c3cb3e0354c
TARGET_SHA256=dcd46f1189f26c785b153aa0d5ca70e70883863e1653da80ea6b10e292e92d89
python -P -u audit.py "$SOURCE" 516 "$PINS_SHA256" "$TARGET_SHA256" > "$RESULT"
cmp "$RESULT" evidence/native.json
~~~

On a fresh trial use the independently retained input digests of that trial. Its identifiers and receipts will differ. To export public proof data add the option `--export "$NEW_ARCHIVE"` with a new filename outside the working directory. Only the exact referenced CIDs, selected original links and pinned anchors are exported. Detached freshness renewals, ingress data, browser profiles, backup files and temporary keys are excluded.

Vérifier l’empreinte de l’archive avant extraction et celles des deux points de confiance par une voie indépendante. La relecture de l’historique démontre les opérations à leur date de certification. Elle ne démontre ni un solde actuel ni la disponibilité du réseau. Les preuves ne permettent pas de rétablir un signataire.

### Cross-check the prepayment checkpoint

The original independently executed [prepayment replay](evidence/prepayment.json) used the OpenSSL 3.5.10 command-line provider. The final audit selects the installed Debian libcrypto.so.3 provider and the same native consensus and settlement checks. The first pinned checkpoint, prior ownership and nonce must agree. To reproduce the first result, add the [block 515 target](evidence/target-515.json) to a fresh extraction of the later proof archive. All required proof objects are part of its authenticated prefix.

~~~sh
set -eu
umask 077
export BEACON_HOME
. ./keyless.sh
unset CRYPTOGENESIS_BUNDLED_LIBCRYPTO
test ! -e "$SOURCE/target-515.json"
cp evidence/target-515.json "$SOURCE/"
python -P -u audit.py "$SOURCE" 515 \
  43cb86ccae2644a9236e4d06f00a4ce89a955111b61c8edf72853c3cb3e0354c \
  b3f2be927d5c9e4ebf165fb2d307095e876c3803e3f95525ffc4c0279bb380be > "$RESULT515"
cmp "$RESULT515" evidence/prepayment.json
~~~

La relecture du bloc 515 vérifie le solde de 100 TEST du bénéficiaire et son compteur à zéro avant le nouveau paiement. Le bloc 516 doit prolonger ce préfixe sans remplacer ni rejouer l’attribution initiale.

[Archive checks](evidence/archive.txt) cover extraction and deterministic re-export. To compare byte for byte, supply `--export` during the block 516 audit, then compare the two ZIPs using `cmp`. Use the same Python and zlib versions for deterministic compression. The raw CIDs and cryptographic proofs remain the verification boundary across packaging versions.
