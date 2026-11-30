# Distributed round qualification

The valueless experiment operates four or seven separate validator processes at one ledger height. Peers pull public consensus packets directly over loopback TCP. The parent creates the disposable identities, controls process availability, observes outcomes, and writes evidence. Each validator selects and signs its own round action. Message authentication requires ML-DSA-65 and SLH-DSA-SHA2-128f under the committed roster. The scope is application message authentication over a local transport.

## Progress and persistence

1. Each process verifies the two independently valid native transfer proposals against the common parent. The candidate bodies and roster are supplied before the exercise.
2. A timer lets a validator announce an authenticated timeout. A local quorum of matching timeout messages advances the persisted round. The proposer rotates in canonical validator-identity order. Its signed proposal commits to a previous round proof when it uses one.
3. Prevotes and precommits use the [existing round transcript domain](ROUND-TRANSCRIPT.md). An authenticated prevote quorum permits a precommit. A validator with a different durable lock requires a prior prevote certificate at or above the locked round to vote for the new value.
4. A validator persists verified round finality before requesting its ordinary native block vote. After collecting a separate native quorum, the validator commits through the existing ledger store. The archive replays through the ordinary v1 verifier. The public round evidence and native certificate use distinct authentication domains.

## Scenarios and controls

| Exercise | Four validators, threshold three | Seven validators, threshold five |
| --- | --- | --- |
| Proposer loss | Two live validators publish authentic timeouts below quorum. A third becomes reachable and the next proposer reaches round-one finality. The original proposer joins later and installs the same certified block. | Four live validators publish authentic timeouts below quorum. The quorum becomes reachable and the next proposer reaches round-one finality. The original proposer joins later and installs the same certified block. |
| Split lock and restart | Controlled message delivery produces distinct valid locks in rounds zero and one. One validator is excluded during recovery. The three remaining validators certify the later value in round two. | The same delivery schedule produces distinct valid locks. Two validators are excluded during recovery. The five remaining validators certify the later value in round two. |
| Native fixed-lock control | Per-proposal runs use separate native stores initialized with the same two conflicting locks and three available identities. Either candidate can obtain two votes. | Each valid candidate can obtain four votes with the same split and five available identities. |
| Interrupted SQLite write | The signer is killed after inserting a precommit and before its commit statement executes. Recovery shows no durable vote from the interrupted transaction. The retried vote remains byte-identical after reopen. | Same transaction-boundary exercise. |

In the split-lock exercise, the first lock holder also undergoes a separate SIGKILL after publishing its committed precommit. Its replacement process reauthenticates the exact durable vote and later participates in the proof-backed quorum. All reachable validators commit the same body and balances of 977 for Alice and 23 for Bob. Independently verifying the public evidence checks the signed proposer sequence, timeout thresholds, both lock witnesses and their justification, round finality and native certificate. Run the live exercise to reproduce process schedules and SQLite observations.

An initial rehearsal finalized the block and stalled during harness teardown after the SIGKILL. The harness now uses one-way shared-memory flags for startup and shutdown, keeping the killed process outside shared synchronization locks. Replay pins the disposable genesis carried in the bundle.

The pinned [CometBFT ordering qualification](SOVEREIGN-COMET-ORDERER.md) is the mature reference for proposer loss and static-roster progress. Its ordering records use ML-DSA-65 and its application independently consumes native quorum certificates. This exercise uses both post-quantum families in the round protocol itself, and the fixed-lock control executes the same two candidate blocks through the incumbent native signer. Production consensus still needs repeated-height progress, authenticated roster and policy transition, independent bootstrap and checkpoint distribution, transport hardening, power-loss and storage rollback tests, and broader network and Byzantine qualification. [CometBFT consensus specification](https://github.com/cometbft/cometbft/blob/main/spec/consensus/consensus.md)

## Reproduce

```sh
python -m qualification.distributed_round --output runs/distributed-round
python -m qualification.distributed_round --verify runs/distributed-round/7-split-lock/rounds.json
python -m unittest -v tests.test_distributed_round tests.test_round_transcript tests.test_round_handover
```

The live command accepts individual `--validators 4|7` and `--scenario proposer-loss|split-lock` selections. It writes a public `rounds.json`, ordinary `ledger.jsonl`, and `report.json` per scenario. Private wallets and process journals live in temporary fixture directories.

## Français

Cette qualification sans valeur financière fait fonctionner quatre ou sept processus de validation sur une seule hauteur. Les validateurs consultent directement leurs pairs en boucle locale. Les messages de proposition, de délai et de vote sont authentifiés par ML-DSA-65 et SLH-DSA-SHA2-128f. Un quorum de délais fait avancer le tour et le proposant change selon l’ordre canonique des identités.

Les cohortes reprennent après la perte du premier proposant. Un second essai crée deux verrous concurrents par livraison sélective de messages signés. Le quorum du tour suivant permet la reprise après redémarrage du valideur verrouillé. Le contrôle à verrous fixes recueille deux voix sur trois ou quatre sur cinq. Un essai séparé interrompt une transaction SQLite avant sa validation et vérifie la reprise de l’écriture. Le registre natif certifie et rejoue le bloc retenu avec les soldes de 977 et 23.

Les essais couvrent un parent et une liste de validateurs fixes. La progression sur plusieurs hauteurs, les changements de politique et de validateurs, l’amorçage indépendant, la protection contre le retour d’état, le transport de production et les essais byzantins élargis restent à qualifier.
