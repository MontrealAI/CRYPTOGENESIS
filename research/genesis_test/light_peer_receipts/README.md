# LIGHT TEST · Recover a payment in another tab

This inactive candidate builds from the reviewed lock candidate at cb5156b. The renderer watches the grant or payment reservation for the selected chain, wallet and nonce. It reads the stored marker again before enabling controls and before accepting a lock. A storage event can wake the display. Its contents cannot establish a payment or move a balance.

A peer reservation clears the displayed balance, draft and code input. A pending payment ID stays read-only until the visitor verifies the matching transfer locally. A bare hold remains blocked. A changed or unreadable payment record suspends the view. No marker is deleted. No notification sends a request.

[Hosted procedure](../../../.github/workflows/light-peer-receipts.yml) · [Browser test](exercise.py) · [Assembly](build_peer.py)

Run the workflow steps with public pinned inputs in a disposable Linux workspace. The build recreates the 37-file parent twice and changes only its renderer copy. The history reader, journal keys, worker, native verifier, ledger and deployed assets are unchanged. The trial uses a trusted loopback TLS origin and compares the parent entrance against the candidate in the same Chromium profile. It drops the reply after a single 2 TEST transfer with a 9 TEST fee. Other checks cover a second wallet, stale forms, missed events, browser restart, an interrupted subsequent nonce and STOP.

This covers tabs sharing one storage partition. It does not coordinate devices or recover erased browser data. Disposable validators and witnesses share one administrative domain. This test cannot establish public availability, resolve a Community request, authorize a retry or change operator custody.

## Français · Récupérer un paiement dans un autre onglet

Lorsqu’un onglet réserve un paiement, les autres onglets du même portefeuille effacent le solde affiché, le brouillon et le code saisi. Ils relisent la réservation locale. Si un identifiant est disponible, il faut vérifier le reçu sur l’appareil avant de préparer un autre paiement. Une simple notification ne confirme jamais le règlement. Aucune réservation n’est supprimée.

Cet essai compare six onglets et deux portefeuilles jetables. La réponse est interrompue après le règlement. La vérification porte aussi sur la réouverture du navigateur et le maintien d’une réservation ultérieure sans identifiant. La simulation se limite à un seul hôte et à un même espace de stockage. Elle n’autorise aucun nouvel envoi sur le réseau public.
