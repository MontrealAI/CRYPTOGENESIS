# LIGHT TEST · Settlement with 16 local actors

[Hosted procedure](../../../.github/workflows/light-actor-trial.yml) · [Trial](actors.py)

Run only on the disposable TEST runtime authenticated by the workflow. The program accepts no wallets or network configuration. It generates fresh fixture keys inside four validator, three witness, one sponsor and eight wallet processes. Each validator and witness verifies every certified block while alive. The coordinator schedules votes and routes public data. Each wallet receives one 25 TEST grant, then pays 7 TEST to its neighbour. Every grant incurs a 14 TEST sponsor fee. Each payment costs another 9 TEST. Expected final balances are 16 per wallet, 9,687 for the sponsor, 184 in fees and one in reserve.

The trial covers each three-seat validator quorum and each witness pair. After H5 it kills the next proposer and one witness. When this proposer is due at H6, H10 and H14, the coordinator triggers a simulated deadline. The survivors must sign and verify the timeout quorum and certify round 1. The native verifier must refuse both omitted and incomplete timeout evidence. Cold replay checks the exact proposer sequence and the absence of both stopped participants. Both surviving witnesses must approve a fresh same-tip checkpoint. After shutdown a fresh process checks all receipts and balances from public data alone. A single-witness checkpoint, two-validator certificate, duplicate sponsor request and repeated grant transaction must fail.

This is a coordinated simulation using native TEST signatures on one ephemeral host. It does not test real network timeout detection, adversarial consensus, power loss, durable sponsor fencing, independent operators, field custody, live recovery or the original Community grant. No keys or fixture history are exported.

## Français · Règlement avec 16 processus locaux

Quatre validateurs, trois témoins, un commanditaire et huit portefeuilles utilisent des clés de test distinctes. Chaque portefeuille reçoit 25 TEST, puis verse 7 TEST au suivant. Les frais de chaque inscription et de chaque paiement sont respectivement de 14 et 9 TEST. Chaque portefeuille termine avec 16 TEST.

Après le bloc 5, le prochain proposant et un témoin sont arrêtés de force. Aux blocs 6, 10 et 14, trois votes signés sont exigés pour passer au tour suivant. Le déclenchement du délai est simulé. Les processus restants doivent atteindre le bloc 16 et renouveler son attestation. Après leur arrêt, un lecteur neuf contrôle les 16 reçus, tous les soldes et les 10 000 TEST. Les doublons et les signatures en nombre insuffisant doivent être refusés.

Un seul hôte orchestre cet essai. Les responsables indépendants, la détection réelle des délais réseau, la garde réelle et la demande initiale restent à vérifier. Aucun déploiement public.
