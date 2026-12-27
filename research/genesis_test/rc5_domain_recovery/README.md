# Asynchronous recovery of three TEST domains

A replacement observer can receive equally authentic histories at incompatible heights. For example, A reports its refund at height 12 while B has yet to supply the cancellation at height 9. This review computes the minimum further evidence needed to reconcile that observation without decreasing a single height.

[The workflow](../../../.github/workflows/rc5-domain-recovery.yml) checks the inactive [RC5 package](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52046684398) and [three-domain public evidence](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52046683981) at `d37e36e4130af21227073d7869d2114cdccaa4ed`. It requires the hash-locked optional compute runtime. The public artifacts are temporary. With those original verified inputs, run `python -Bu sweep.py /absolute/path/to/evidence` from here using the installed TEST wheel. No validator, seed, wallet or remote service is needed for the replay.

## What the check establishes

[The replay](sweep.py) verifies the 66-file inventory, public commitments, separate domain rosters, 29 certified blocks and the 12 published observations. The fixture has one TEST supply of 1,000,000 units, two transfers of 250, three jobs with 15 units of escrow each, and one cancelled transfer of 31. These amounts apply only to this synthetic experiment.

[The reader](support.py) extracts six dependencies by matching each embedded peer block body against its verified origin. If a receiver already contains a reference, the referenced history must be at least that high. Apply these constraints until none of the heights changes. Each increase is necessary for every possible forward completion. No increase can exceed a retained tip.

An independent calculation uses the fixture’s payment schedule. It enumerates all 13 × 10 × 9 height combinations, compares native reconciliation in all six input orders, and checks spendable funds, funds in transit, job escrow and each entitlement status. For every incompatible observation it compares the proposed extension with **every** valid extension. A single unexpected acceptance, rejection, amount or avoidable increase fails the run.

For (12, 0, 0) the required public evidence reaches (12, 9, 1). For (0, 9, 0) it reaches (11, 9, 1). A suggestion changes no state. Keep incomplete observations on hold pending actual certified evidence. The exercise uses a complete frozen archive under one operator. It gives no authority to roll back, sign, relay, refund, deploy or grant live credit.

## Français

Trois historiques authentiques peuvent être incompatibles si une décision dépend d’un bloc qui manque encore sur un autre domaine. Le lecteur indique les hauteurs minimales à obtenir sans jamais reculer. Il compare les 1 170 combinaisons dans les six ordres possibles et vérifie les soldes, les fonds en transit, les sommes bloquées et les remboursements.

Cet essai utilise une archive complète, des unités TEST sans valeur et un seul exploitant. Toute observation incomplète reste en attente des preuves certifiées. Le calcul ne déclenche aucun paiement, remboursement, retour en arrière ni lancement.
