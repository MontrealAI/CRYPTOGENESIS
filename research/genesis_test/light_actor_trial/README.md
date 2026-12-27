# LIGHT TEST · Settlement with 16 local actors

[Hosted procedure](../../../.github/workflows/light-actor-trial.yml) · [Trial](actors.py)

Run only on the disposable TEST runtime authenticated by the workflow. The program accepts no wallets or network configuration. It generates fresh fixture keys inside four validator, three witness, one sponsor and eight wallet processes. Each validator and witness verifies every certified block while alive. The coordinator schedules votes and routes public data. Each wallet receives one 25 TEST grant, then pays 7 TEST to its neighbour. Every grant incurs a 14 TEST sponsor fee. Each payment costs another 9 TEST. Expected final balances are 16 per wallet, 9,687 for the sponsor, 184 in fees and one in reserve.

The trial covers each three-seat validator quorum and each witness pair. After H13 it kills one validator and one witness, with the next three proposers still available. Both surviving witnesses must approve a fresh same-tip checkpoint. After shutdown a fresh process checks all receipts and balances from public data alone. A single-witness checkpoint, two-validator certificate, duplicate sponsor request and repeated grant transaction must fail.

This is a coordinated simulation using native TEST signatures on one ephemeral host. It does not test a missing leader, adversarial consensus, power loss, durable sponsor fencing, independent operators, field custody, live recovery or the original Community grant. No keys or fixture history are exported.

## Français · Règlement avec 16 processus locaux

Quatre validateurs, trois témoins, un commanditaire et huit portefeuilles utilisent des clés de test distinctes. Chaque portefeuille reçoit 25 TEST, puis verse 7 TEST au suivant. Les frais de chaque inscription et de chaque paiement sont respectivement de 14 et 9 TEST. Chaque portefeuille termine avec 16 TEST.

Après le bloc 13, un validateur et un témoin sont arrêtés de force. Les processus restants doivent atteindre le bloc 16 et renouveler son attestation. Après leur arrêt, un lecteur neuf contrôle les 16 reçus, tous les soldes et les 10 000 TEST. Les doublons et les signatures en nombre insuffisant doivent être refusés.

Un seul hôte orchestre cet essai. Les responsables indépendants, la panne du proposant, la garde réelle et la demande initiale restent à vérifier. Aucun déploiement public.
