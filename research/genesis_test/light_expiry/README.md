# LIGHT TEST · Expiry and returning wallets

The [isolated hosted check](../../../.github/workflows/light-expiry-reentry.yml) builds a review-only copy from the pinned inactive parent and #378. The final entrance checks the deadline while idle, on focus, on visibility changes, on return to the page and before button actions. Only verified history sets the deadline. The native reader is unchanged. Expiry clears the current status, balance, recovery input and unsigned draft. It leaves the original wallet, saved history, receipt identifiers and duplicate prevention records intact. A new code that the visitor has yet to save remains available.

One temporary Linux host runs a control page and two language tabs over loopback HTTPS using a private test CA. The test signs a short-lived disposable H5 checkpoint, waits for the real deadline, and checks that a stale refresh cannot advance the saved record or submit a request. After browser shutdown the disposable witnesses issue a distinct checkpoint over the same certified state. The returning profile must verify it before any operations. The exercise compares both language views against native replay of a fixture grant and transfer.

No clock manipulation, field identities, real funds, live gateway, credential upload, changes to journal policy or permission to renew a field checkpoint. Browser storage is confined to the temporary directory. Timers can be delayed while a tab is suspended. The wallet checks again on return and on action. A local timer never certifies a payment.

## Français · Expiration et retour au portefeuille

La version à l’essai efface le solde affiché, le code saisi et le projet de paiement lorsque l’attestation expire. Elle conserve les identifiants de reçu et les protections contre les doublons. Un code nouvellement créé reste disponible pour que son propriétaire puisse le noter. Il faut actualiser les blocs et vérifier une nouvelle attestation avant de poursuivre.

Le test compare trois onglets sous HTTPS local, attend l’échéance réelle, ferme le navigateur et retrouve le même portefeuille. La vérification native contrôle ensuite le versement et le paiement dans les deux langues. Les identités sont temporaires. Aucun changement au réseau public.
