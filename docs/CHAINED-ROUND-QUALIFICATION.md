# Chained round qualification

The CONTINUUM follow-up uses the [dual-PQ round peers](DISTRIBUTED-ROUND-QUALIFICATION.md) at four sequential heights. The native ledger certifies a transfer, a one-seat membership replacement, a validator key rotation, and a second transfer. Every height has its own proposer, signed rounds, journal, and certified parent. The ordinary native archive replays all four blocks.

| Height | Operation | Certified authorization |
| --- | --- | --- |
| 1 | Transfer 7 units after the first proposer is withheld | Genesis roster and key policies. Signed timeouts advance the live quorum to round 1. |
| 2 | Replace one validator | Epoch 0 incumbents authorize the isolated membership transition. The entrant proves possession of both enrolled keys. The outgoing role durably stops at this height. |
| 3 | Rotate both PQ keys for a continuing validator | Epoch 1 roster includes the entrant. Current keys authorize the transition and the staged replacement keys prove possession. |
| 4 | Transfer 10 units after restart of the rotated signer | Epoch 2 requires the activated replacement keys. The entrant participates and the outgoing role is already retired. |

Both cohorts use ML-DSA-65 and SLH-DSA-SHA2-128f throughout. The fixture preauthorizes the four transaction envelopes with disposable signer keys. Validator processes independently construct each candidate under their current certified parent, rotate the proposer, authenticate both round phases, and request their native votes after durable round finality. There is no sequencer or central collection of live votes. Before changing its native store, a peer persists its exact pair of verified round and native certificates. A restart checks the persisted prefix in order and can complete an interrupted installation. Each round journal binds the chain, height, parent, epoch, roster and validator.

The entrant starts without genesis voting authority. It pulls the first two certificates through loopback peers, verifies the old-roster authorization and new possession proofs, and atomically installs the verified native history as an active role. The rotated validator exits after height 3. With that process absent, the remaining validators publish one fewer signed timeout than quorum and certify no new block in the observed window. The restarted validator reloads the certified epoch and the staged version-2 wallet before voting at height 4. Withheld incumbents start from genesis after height 4 and install every certificate pair from peers. Final balances are 83 and 17. Public replay checks proposer authentication, round and native quorum, the signed subquorum observations, the effects of each transition, and the matching records from the native archive.

The existing competing-lock live controls and bounded functional model remain separate. This experiment uses one preauthorized candidate per height. Any result covers the observed schedules, fixed initial roster size, authorized one-seat transition, and host's local filesystem and loopback behavior. Peer transport hardening, external checkpoint distribution, autonomous transaction admission, continuous open-ended BFT, and persistent independent validator and witness operation remain open.

```sh
python -m qualification.chained_round --output runs/chained-round
python -m qualification.chained_round --verify runs/chained-round/7
python -m unittest -v tests.test_chained_round tests.test_distributed_round tests.test_round_transcript
```

The verification command uses the genesis contained in the disposable evidence. For separately pinned verification, add `--chain-id` and `--tip` with independently trusted commitments. Keep all work directories other than the public case artifacts private.

The optional soak appends eight one-unit transfers after the same replacement, rotation and restart. Withheld validators remain offline through height 12, then verify and install the entire prefix from peers. The expected final balances are 75 and 25. The original four-height exercise is the default.

```sh
python -m qualification.chained_round --soak --output runs/chained-round-soak
python -m qualification.chained_round --soak --verify runs/chained-round-soak/4
python -m qualification.chained_round --soak --verify runs/chained-round-soak/7
```

## Français

Cette qualification exerce quatre hauteurs certifiées avec quatre puis sept processus de validation. Le premier proposant est indisponible. Un quorum de messages de délai authentifiés permet au proposant suivant de certifier un transfert. Le registre certifie ensuite le remplacement d’un siège, une rotation de clés postquantiques et un second transfert.

Le nouveau validateur vérifie les deux premiers blocs auprès de ses pairs avant de signer. Le validateur remplacé conserve son dernier état certifié à la hauteur 2. Le validateur dont les clés ont été renouvelées redémarre après la hauteur 3 et utilise sa nouvelle politique à la hauteur 4. Les participants retardés récupèrent l’ensemble des certificats auprès des pairs. Le rejeu public contrôle les deux familles de signatures, les transitions de politique et les soldes finaux de 83 et 17.

L’essai utilise une proposition préautorisée par hauteur et un seul hôte. La sécurité du transport en production, la diffusion indépendante des points de contrôle et le fonctionnement permanent de validateurs et de témoins indépendants restent à qualifier.

L’option `--soak` ajoute huit transferts d’une unité. Les validateurs retardés restent hors ligne jusqu’à la hauteur 12, puis vérifient et installent l’historique complet auprès des pairs. Les soldes attendus sont de 75 et 25. Le scénario de quatre hauteurs reste l’option par défaut.
