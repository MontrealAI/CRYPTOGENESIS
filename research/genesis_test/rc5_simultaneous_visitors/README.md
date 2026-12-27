# RC5 TEST · Simultaneous wallet controls and delayed replies

[Trial](race.py) · [One-branch procedure](../../../.github/workflows/rc5-simultaneous-visitors.yml)

The workflow checks out the [RC5 source](https://github.com/MontrealAI/CRYPTOGENESIS/commit/ddf3e5a74de14adf468c5d999337eebd84ceeef4) separately from this harness. It checks the commit, tree, archive attestations, pinned runtime and 37-file inactive manifest `433a4659b3953e58343e1add06cbd795e5ffa6a88b82620354e56b9c4f1d304e`. To reproduce in a disposable Linux environment, follow the workflow with the trial directory as its first checkout, preserving the exact RC5 and original input revisions. The original compatible reader and simulated controller transport serve only the loopback fixture.

Four English and French tabs share a disposable wallet and browser store. The test requires all four real UI actions to overlap before the first POST, first for a single registration and then for conflicting 1, 3, 5 and 7 TEST payment drafts at the same nonce. It records and refuses excess dispatches. Any such attempt fails the test. Each successful controller response is withheld while two other HTTPS origins independently replay the new state. After both reads, the sender receives HTTP 503. The two observers share no sender journal. The harness supplies the payment ID as a lookup reference. Each observer must obtain its own proof. A seventh tab holds a different unfunded wallet in the sender store.

The trial checks the winning amount against the sending tab, all four local payment references, no second reservation, verified receipts, sender and recipient balances, conserved supply and STOP. The log records counts, deadlines, waits and digests, excluding browser codes and private keys. A failure remains a failure even if the controller finalized both operations. The public history digest varies with each disposable fixture.

This tests the interaction of concurrent user actions and delayed failures in one browser profile. Four competing forms share one account. There is no claim of protection across independent signers, general throughput, independent operation or live Community acceptance. No launch or retry is performed.

## Français

Quatre onglets français et anglais partagent le même portefeuille jetable et soumettent des choix concurrents. Le serveur retient les deux réponses après le règlement. Deux autres origines HTTPS vérifient les preuves avant le retour d’une erreur HTTP 503 à l’émetteur. Un septième onglet vérifie l’isolation d’un autre portefeuille. Toute tentative d’envoi supplémentaire fait échouer l’essai. La relecture native doit confirmer le montant gagnant, les reçus, les soldes, les 10 000 TEST et l’arrêt du service. Ce test local ne démontre aucune garde indépendante et ne touche pas à la demande réelle en attente.
