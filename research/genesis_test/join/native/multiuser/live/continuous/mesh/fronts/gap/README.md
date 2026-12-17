# Pending payment across a complete signer stop · Paiement en attente et arrêt des signataires

**Private TEST only.** Continue the [two-front trial](../README.md) once, on its sole original clean block-7 fixture. Keep the exact browser, relay, room ID, signed directory and validator journals. The harness uses the [#205](https://github.com/MontrealAI/CRYPTOGENESIS/pull/205) payment actions and an instrumented edge mailbox. The two front processes and private admission process do not change. No hosting, real assets or production activation are involved.

**Essai privé sans valeur monétaire.** Reprendre une seule fois l’état original au bloc 7 après une fermeture propre. Garder les trois journaux exclusifs et le même répertoire signé. Aucune copie des signataires, aucune réinitialisation et aucun autre processus de signature. L’essai suspend une demande signée à la passerelle avant sa remise aux validateurs. Il ne démontre pas une panne physique.

## Observations · 16 December 2026

The [trial trace](evidence/trace.txt) and the [native audit](evidence/ledger.json) use the same trust fingerprint, signed directory and chain as the previous three-wallet overlap. The sealed block-7 prefix was independently re-executed. A new participant joined in French on the first origin.

| Height | Evidence on the continuous history |
|---|---|
| 8 | One new account received 100 TEST. |
| 9 | The wallet paid 7 plus a 9 TEST fee and verified 84 remaining. Another signed transfer of 5 TEST was acknowledged at the edge and held out of the signer inbox. |
| 9, all seats off | The wallet hid the current balance and kept the pending ID. New French and English contexts verified the block-9 payment and block-2 grant respectively. Both fronts returned HTTP 503 to new reservations. |
| 10 | The restarted signers renewed the exact block-9 prefix. The unchanged pending envelope settled once. The original wallet verified 70 remaining after the 5 TEST payment and 9 TEST fee. |
| 10, new browser context | The original context closed. A fresh English context at the second origin imported the encrypted backup, matched the account and balance, and verified the same receipt. Deliberately replaying the original envelope there returned its known ID without a new offer. |
| 11 | The restored wallet paid 3 TEST plus a 9 TEST fee and verified the receipt. All three signing journals closed at the same block with no pending operation. |

Native replay of 45 public proof objects totaling 6,930,970 bytes checked the original seven blocks, all four new certificates, receipts, balances and nonces. The restored account finished at 58 TEST and nonce 3. The ledger retained 10,000 TEST including 110 in fees. The held transfer appears exactly once. These results apply to this local fixture only.

**Résultat.** Sans signataire actif, les deux passerelles ont suspendu les nouvelles demandes. Les reçus des blocs 2 et 9 restaient vérifiables. Après reprise, le paiement en attente a été exécuté une seule fois au bloc 10. Le portefeuille restauré dans un autre contexte de navigation a vérifié le reçu, puis envoyé 3 TEST au bloc 11. Le solde certifié était de 58 TEST.

## Procedure

Run immediately after the parent trial, before its one-hour signed directory expires. Use the verified Debian kit, the exact front build and the absolute path of the original clean host directory. T and FIXTURE below are the private paths from the parent instructions. The complete application manifest has SHA-256 `7c11d67c09ebc2dcb4426d8d449686de4639af4e173b72ad0db54cd0b7cda3f1`. The included gap.py, SHA-256 `e9c2e5ee35d915b585669e1e9f03dd223044384ceaa29e2cc5eede0d27349c47`, supplies browser actions and delivery. No extension code ships as a wallet or signer.

~~~sh
set -eu
umask 077
export PYTHONDONTWRITEBYTECODE=1
K="$T/private"
bash continue.sh "$K" "$T/fronts" "$FIXTURE" "$T/observed" > "$T/gap.log" 2>&1
LIVE="$K/repo/research/genesis_test/join/native/multiuser/live"
export PYTHONPATH="$K/lib:$K/repo:$LIVE:$LIVE/continuous"
export CRYPTOGENESIS_LIBSODIUM="$K/lib/libsodium.so.23"
/usr/bin/python3 -B audit.py "$FIXTURE/spool/out" "$T/observed" "$T/gap.log" "$T/gap-public" "$T/gap-results"
~~~

The health and evidence checks require the complete previous trial. An existing edge folder, running service or changed pin stops the harness. A whole-disk rollback cannot be detected by files on that same disk. The operator must guarantee exclusive latest custody. If shutdown, verification or delivery fails, retain the original and reconcile its mailbox before taking any further action. Never run this against any other history or repeat a failed transfer from a stale copy. Keep the fixture, browser files, raw logs and any encrypted backup private.

Les chemins doivent être absolus. Après le premier essai, utiliser le répertoire original et les résultats de cette exécution. Ne jamais fournir de sauvegarde ou de journal copié. Si la remise ou la vérification échoue, conserver le dossier privé et examiner l’opération en attente avant toute reprise. Le service de signature doit être arrêté entre les deux essais.

## Interpretation

The held operation has been acknowledged by admission. Its bytes have not reached the signer inbox. The harness stops the three seats cleanly and checks the checkpoint before permitting the two readers to proceed. After restart, it compares the full prefix and the unchanged envelope, then forwards that one envelope with a single hard link. A later duplicate check uses the original ID only after a verified receipt. An independently executed native replay verifies the historical certificates and accounting at issuance. Neither a browser balance nor a gateway response is sufficient proof.

Both origins are IPv4 loopback ports on the same computer. Each fresh context uses a separate browser store, with an encrypted wallet export passed locally between contexts. Real phones, independent people, separate hardware, loss during a journal write, lasting queue recovery after a gateway crash, independent proof retention and unattended next-day operation remain untested by this harness.
