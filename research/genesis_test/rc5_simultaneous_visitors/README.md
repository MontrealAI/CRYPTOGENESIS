# RC5 TEST · Simultaneous wallet controls and delayed replies

[Trial](race.py) · [PR procedure](../../../.github/workflows/rc5-simultaneous-visitors.yml)

The workflow checks out the same exact PR commit for both the browser and the harness and compares their Git trees. It checks the commit, tree, archive attestations, pinned runtime and 37-file inactive manifest `20fa71cf25d21c1f6c947029b5da18d9e45c9dc226fa580b3eb5dd388fbd017b`. To reproduce in a disposable Linux environment, follow the workflow with the trial directory as its first checkout, preserving the reviewed PR and original input revisions. The original compatible reader and simulated controller transport serve only the loopback fixture.

Four English and French tabs share a disposable wallet and browser store. The test requires all four real UI actions to overlap before the first POST, first for a single registration and then for conflicting 1, 3, 5 and 7 TEST payment drafts at the same nonce. It records and refuses excess dispatches. Any such attempt fails the test. Each successful controller response is withheld while two other HTTPS origins independently replay the new state. After both reads, the sender receives HTTP 503. The two observers share no sender journal. The harness supplies the payment ID as a lookup reference. Each observer must obtain its own proof. A seventh tab holds a different unfunded wallet in the sender store.

The trial checks the winning amount against the sending tab, all four local payment references, no second reservation, verified receipts, sender and recipient balances, conserved supply and STOP. The log records counts, deadlines, waits and digests, excluding browser codes and private keys. A failure remains a failure even if the controller finalized both operations. The public history digest varies with each disposable fixture.

This tests the interaction of concurrent user actions and delayed failures in one browser profile. Four competing forms share one account. There is no claim of protection across independent signers, general throughput, independent operation or live Community acceptance. No launch or retry is performed.

## Français

Quatre onglets français et anglais partagent le même portefeuille jetable et soumettent des choix concurrents. Le serveur retient les deux réponses après le règlement. Deux autres origines HTTPS vérifient les preuves avant le retour d’une erreur HTTP 503 à l’émetteur. Un septième onglet vérifie l’isolation d’un autre portefeuille. Toute tentative d’envoi supplémentaire fait échouer l’essai. La relecture native doit confirmer le montant gagnant, les reçus, les soldes, les 10 000 TEST et l’arrêt du service. Ce test local ne démontre aucune garde indépendante et ne touche pas à la demande réelle en attente.

## Recover the last outgoing payment on a fresh origin

The [successor builder](receipt_recovery.py) verifies the 37-file parent above and changes only the inactive renderer. The successor inventory is `577594b871e18d67d7ac1231576a5564079c04d255d1afe93a118d4a1ba0164e`. After identifying the wallet, the renderer first checks the local journal. If both the current slot and the preceding slot are absent, it can find the most recent outgoing transfer in the locally replayed history by chain, sender and preceding nonce. It fills the ID without writing any record or sending anything. Select **Verify receipts locally** to obtain a proof. A historical payment cannot identify an unrecorded attempt, establish receipt of a reply or authorize a retry.

After the delayed replies, the two reader tabs each visit a new HTTPS origin without a supplied payment ID. The parent and successor run against the same H7. The parent leaves the field blank. The successor must recover the correct ID, show no receipt before verification, then independently verify it. A fresh simulated hold on the previous or current nonce must keep payments blocked without ID substitution. All five origins and all validator seats run on one disposable host.

## Retrouver le dernier paiement sur une nouvelle origine

Sur deux nouvelles origines HTTPS, ouvrez le portefeuille avec son code de récupération. En l’absence de trace locale pour les deux derniers emplacements, le portefeuille cherche le dernier paiement envoyé dans l’historique vérifié. Il remplit le champ de l’identifiant sans écrire dans le journal ni envoyer de demande. Choisissez **Vérifier les reçus localement** pour obtenir la preuve. Un paiement antérieur ne permet pas de conclure qu’une tentative sans trace a été réglée. Ne répétez pas la demande. L’essai vérifie aussi le maintien des deux types de réservations locales sur un seul hôte jetable.
