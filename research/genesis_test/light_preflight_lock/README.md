# LIGHT TEST · Cross-tab reservation check

This inactive renderer builds on the pinned expiry candidate. The grant and payment paths request the existing exclusive Web Lock with `ifAvailable`. A busy lock stops the operation before the wallet writes a reservation. An available lock still requires the current page, authenticated state, native time checks and the existing journal. The signing worker, history reader, payment nonce, grant identity, key names and stored values remain unchanged. No old marker can be deleted or reassigned by this change.

[Hosted procedure](../../../.github/workflows/light-preflight-lock.yml) · [Browser comparison](exercise.py)

Two isolated HTTPS origins use the same disposable history. Each has a wallet tab and a second tab holding a real Web Lock. The baseline queues a payment at block 6. The peer releases the lock only after the signed deadline. The test requires observation of a persistent hold in that control profile. In the candidate, contention must create neither a grant marker nor a payment reservation. The test then allows a first dispatch with explicit input and fresh review on the disposable ledger, checks both receipt views, verifies native replay and stops admission before expiry. Neither origin is public. The local browser secret is generated in the trial and is never an operator credential.

The lock coordinates tabs sharing one origin and storage partition. It cannot reconcile separate devices or authorize any repeat of a real request. An existing hold always requires certified reconciliation.

## Français · Réservation entre onglets

La version à l’étude vérifie immédiatement le verrou du navigateur et la validité de l’attestation avant de réserver un paiement. Si un autre onglet détient le verrou, le portefeuille s’arrête sans inscrire de nouvelle réservation. Les réservations existantes restent intactes.

L’essai utilise deux origines HTTPS locales et quatre onglets. Le témoin conserve le verrou jusqu’à l’expiration. La version corrigée exige une nouvelle vérification explicite du paiement d’essai. Les reçus en français et en anglais sont comparés au registre natif. Cette expérience ne rapproche pas les demandes provenant de plusieurs appareils et n’autorise aucune répétition sur le réseau public.
