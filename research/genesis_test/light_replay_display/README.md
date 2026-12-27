# LIGHT TEST · Match the wallet view to the replayed block

A visitor can recover one wallet in two browsers with separate storage. A storage notification in the first cannot update the second. In the second browser, the previous renderer could show a fresh block height alongside an old balance after a payment review failed. A registration that had already settled elsewhere could leave the request button enabled again after code entry. The transaction checks still rejected those actions.

The [review builder](build_display.py) starts at the exact peer-receipts manifest `d21dd9516fbb2d26327462aa057b58745d18e2d59680be01ffbe1190071c62fa`. Every accepted read updates the selected wallet from the same replay before displaying its block height. The wallet distinguishes account registration from local request attribution. When a stored draft no longer matches the account it clears the draft, asks the user to check receipts and requires the wallet to be reopened for a new review. It never advances a journal to match a different device. A payment that exceeds the new balance displays the 9 TEST fee.

## Reproduce

Follow the [isolated workflow](../../../.github/workflows/light-replay-display.yml) in a clean, disposable Linux environment, including the pinned source, release archives, attestation checks and browser runtime. The [comparison](exercise.py) builds twice, checks all 37 entries and changes only the renderer in the inactive copy. One Chromium profile visits two loopback HTTPS origins with separate browser stores. The sender alone can post. The second origin serves English and French tabs for both the parent and the proposed renderer. An attempted observer POST is recorded, blocked and fails the test.

1. Open the same disposable wallet at H5. Register once at the sender. Check the observers against the H6 receipt before any new reservation.
2. Reopen at H6 and review a 7 TEST transfer with a 9 TEST fee. Complete the transfer once at the sender.
3. Compare stale send and fresh review at H7. Require the corrected views to show 9 TEST, clear the old draft and leave no outgoing record in observer storage. Require all four observers to verify the same receipt.
4. Check native replay, the sender’s unchanged markers, two total POSTs, 10,000 TEST in every state and refusal after STOP.

This tests separate storage on one host with disposable keys and simulated controller transport. It gives no cross-device exclusion, live receipt, public availability or independent custody evidence. No historical launcher, protected release, signer, existing marker or Community request is modified.

## Français · Solde et inscription après une opération sur un autre appareil

Un portefeuille ouvert dans deux navigateurs ne partage pas nécessairement ses données locales. Après une actualisation, le numéro du bloc pouvait avancer tandis que le solde restait périmé. La version à l’étude calcule le solde et l’inscription à partir du même historique vérifié. Une inscription déjà réglée ne déclenche aucune nouvelle demande. Si le compte a changé, le portefeuille efface le brouillon et invite à vérifier les reçus avant de rouvrir le portefeuille.

L’essai utilise deux origines HTTPS locales et cinq onglets. Seul l’émetteur peut transmettre une opération. Les quatre autres onglets comparent les deux versions en français et en anglais. Après un paiement de 7 TEST et des frais de 9 TEST, le solde doit passer de 25 à 9 TEST. Une vérification native contrôle les 10 000 TEST à chaque bloc. Cet essai sur un seul hôte ne confirme aucun règlement sur le réseau public. La demande initiale reste en attente.
