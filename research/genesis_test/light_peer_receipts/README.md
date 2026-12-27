# LIGHT TEST · Recover a payment in another tab

This inactive candidate builds from the reviewed lock candidate at cb5156b. The renderer watches the grant or payment reservation for the selected chain, wallet and nonce. It reads the stored marker again before enabling controls and before accepting a lock. A storage event can wake the display. Its contents cannot establish a payment or move a balance.

A peer reservation clears the displayed balance, draft and code input. A pending payment ID stays read-only until the visitor verifies the matching transfer locally. A bare hold remains blocked. A changed or unreadable payment record suspends the view. The wallet also saves a SHA-256 reference for a new registration after generating the possession proof and before dispatch. It covers the canonical request body and proof. The two writes are intentionally conservative. A crash after the original hold but before the reference leaves the request blocked and unattributed. The reference alone proves neither dispatch nor settlement. On replay the wallet compares it with the request inside the native sponsor transaction. A missing or conflicting local reference cannot claim a match. Registration of an account remains distinct from attribution to a particular request. The browser store is local evidence, not an authenticated operator journal.

No marker is deleted. No notification sends a request.

[Hosted procedure](../../../.github/workflows/light-peer-receipts.yml) · [Browser test](exercise.py) · [Assembly](build_peer.py)

Run the workflow steps with public pinned inputs in a disposable Linux workspace. The expected review manifest is `032a9586415b35369c8a6e611d35246f08443d838303909c2aa3472102157619`.
The build recreates the 37-file parent twice and changes only its renderer copy. The history reader, original journal entries, worker, native verifier, ledger and deployed assets are unchanged. The trial uses a trusted loopback TLS origin and compares the parent entrance against the candidate in the same Chromium profile. It withholds both replies after registration and after a single 2 TEST transfer with a 9 TEST fee. A separate browser profile checks a legacy hold and a mismatched reference against the same certified registration. Other checks cover a second wallet, stale forms, missed events, browser restart, an interrupted subsequent nonce and STOP.

The [state test](check_peers.mjs) runs the same slot observer in 64 simulated wallet views. It checks eight scenarios including missed events, a busy worker, an unreadable store, a malformed entry, disappearance of a hold and substitution of an ID. Each wake checks the other 63 views for unintended clearing. These are deterministic state transitions with mocked storage. The browser test separately interrupts a local write after the marker is saved and requires zero HTTP submissions for that wallet.

This covers tabs sharing one storage partition. It does not coordinate devices or recover erased browser data. Disposable validators and witnesses share one administrative domain. This test cannot establish public availability, resolve a Community request, authorize a retry or change operator custody.

## Français · Récupérer un paiement dans un autre onglet

Lorsqu’un onglet réserve un paiement, les autres onglets du même portefeuille effacent le solde affiché, le brouillon et le code saisi. Ils relisent la réservation locale. Si un identifiant est disponible, il faut vérifier le reçu sur l’appareil avant de préparer un autre paiement. Une simple notification ne confirme jamais le règlement. Aucune réservation n’est supprimée.

Cet essai compare six onglets et deux portefeuilles jetables. Les deux réponses sont interrompues après le règlement. Une nouvelle demande d’inscription conserve une empreinte locale du contenu et de la preuve. Seule la comparaison avec la transaction certifiée peut confirmer une correspondance. Un ancien marqueur ou une empreinte différente ne suffit pas. La vérification porte aussi sur la réouverture du navigateur et le maintien d’une réservation ultérieure sans identifiant. Un autre essai simule 64 portefeuilles avec huit scénarios et contrôle les 63 autres vues à chaque modification. La simulation se limite à un seul hôte et à un même espace de stockage. Elle n’autorise aucun nouvel envoi sur le réseau public.
