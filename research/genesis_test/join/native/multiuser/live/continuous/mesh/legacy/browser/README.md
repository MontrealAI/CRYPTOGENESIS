# GENESIS LEGACY ∞ · Restore a browser wallet after the portal closes

**Private synthetic TEST only · Essai privé sans valeur monétaire**

A browser creates the wallet, saves an encrypted download before submission and claims once. A fresh browser recovers the native account after the recognition service and first browser stop. It needs no recognition record, account name or receipt ID. The original [#204 rehearsal](../README.md) used a separate Python wallet process. The new worker derives both native signing keys inside Chromium.

Un navigateur crée le portefeuille, télécharge une sauvegarde chiffrée puis réclame une attribution fictive. Après la fermeture du portail et du premier navigateur, un nouveau navigateur retrouve le reçu sur la chaîne, vérifie le solde et signe un paiement. Aucun fichier nominatif, aucun SOV et aucune ouverture publique.

## What happened · Résultat

| Step | Observation |
|---|---|
| 1 · Activate | Desktop Chromium 158.0.8127.0, English, 1100 px. The fixture enrolled one temporary Ed25519 public key before native wallet creation. The historical key signed the chain-bound request. The new wallet proved possession with both native signature families. |
| 2 · Claim | One browser action. Two concurrent deliveries to the real loopback listener and a retry after certification returned the same envelope. A changed recognition signature and native replay were refused. One 100 TEST grant at block 2. |
| 3 · Disconnect | First browser process closed. The listener refused connections. The fixture removed its reservation database and discarded the slot record. A separate transfer added 7 TEST. Two empty NODE stores fetched 11 objects each via direct libp2p and Circuit Relay v2 respectively, on one machine. |
| 4 · Recover | A new Chromium process in French, 390 px viewport, rejected a wrong phrase and modified ciphertext before fetching proofs. With the correct file and phrase it read 11 objects from the relayed store. It reexecuted the certified prefix, matched the unique sponsored public policy and checked that policy still controlled the account. The old receipt showed 100 TEST and a fresh witness challenge established a balance of 107 at block 3. |
| 5 · Pay | The restored browser signed 5 TEST to Bob plus a 9 TEST fee. After 14 new relay reads it verified the payment and original receipt. Balance 93, nonce 1, total 10,000 TEST including 41 fees. Payment replay refused. |

[Proof references, chain pins and measurements](evidence/result.json) · [Native audit](evidence/audit.txt) · [Keyless checks](evidence/controls.txt) · [Digests](evidence/SHA256SUMS)

The first development run stopped before payment certification because the bridge omitted the native envelope's approvals field from its allowlist. The corrected test expects all four fields. Only the complete run is recorded here. Its history is independent of earlier fixtures and does not replace or extend a Community chain.

## Reproduce · Reproduire

Use the [#204 checkout](https://github.com/MontrealAI/CRYPTOGENESIS/commit/50544035a96c7fbf922aba4c979c1c7555290e68) plus this directory. Prepare the [mesh dependencies](../../README.md#reproduce-from-the-pr-source) and [browser base assets](../../../../../inherit/README.md) first. Run the commands below from mesh/legacy. Set CHROMIUM to the absolute executable path. The browser runner checks every kit member against [the original manifest](../../../../window/evidence/kit.json). It serves only the runtime components it needs through Playwright request interception. No deployment, credentials or running website required.

Depuis mesh/legacy, préparer les dépendances indiquées puis définir CHROMIUM avec le chemin absolu de Chromium. Chaque exécution utilise une chaîne TEST temporaire distincte. Ne jamais présenter cette vérification locale comme un essai sur deux appareils physiques.

~~~sh
set -eu
umask 077
. ./env.sh
D=$(mktemp -d)
python ../../../standing/assemble.py "$D/kit"
python browser/recover_browser.py "$D/kit" "$D/proof"
python audit.py "$D/proof"
LEGACY_PUBLIC_PROOFS="$D/proof" python browser/test_holder.py
~~~

To reuse an existing matching kit, omit assembly and substitute its absolute path. For a keyless regression run with the original #204 public fixture, use `python browser/test_holder.py` directly. For this recorded run, place the matching history.json.xz, head.json and result.json together in a fresh PROOF directory. Verify the digests and run the audit independently. The archive contains only public synthetic proofs. It cannot prove shutdown timing or physical placement.

Pour revérifier cet historique sans clé, réunir les trois fichiers de preuve dans un dossier PROOF, puis vérifier les empreintes et relancer l’audit. Les reçus attestent les opérations passées. Ils ne garantissent aucune disponibilité actuelle.

~~~sh
SUMS="$PWD/browser/evidence/SHA256SUMS"
(cd "$PROOF" && sha256sum -c "$SUMS")
python audit.py "$PROOF"
LEGACY_PUBLIC_PROOFS="$PROOF" python browser/test_holder.py
~~~

## Limits · Portée

- One Linux host and one controller, scripted inputs, intercepted browser HTTP and real loopback NODE streams. The browser checks CIDs and native proofs. It does not dial libp2p. The fixture supplies chain pins, witnesses, test holder enrollment, validators, a random passphrase and file transport. No independent first-load authentication or real eligibility decision.
- The synthetic backup contains an encrypted 32-byte seed. AES-GCM binds it to the chain and first CID. PBKDF2-SHA256 uses 600,000 iterations. Its format is specific to this fixture. Keep it separate from all personal or Community wallets. The runner deletes temporary wallet and signer state. Only four-block TEST histories with one grant for the restored policy are exercised.
- Un seul hôte, deux processus Chromium. Le banc d’essai transfère la sauvegarde et la phrase secrète. Restent à prouver la garde indépendante, la restauration sur un autre appareil physique, le fonctionnement sans l’hôte initial et l’authentification indépendante des logiciels et des points de confiance.

A clean source assembly with the pinned native base assets reproduced the browser asset inventory SHA-256 `195f3d424ba941b6925e52933dcf826ba3ae77e108ae8c919d0f69b30c176bd3`. The seven keyless checks passed both on the original #204 public history and the browser history. The checks use public policy descriptors only. Key possession was demonstrated by the browser payment.
