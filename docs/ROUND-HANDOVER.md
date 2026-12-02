# Native consensus round handover model

An offline model qualifies one candidate rule for moving between rounds after validators lock on different proposals. It uses the native quorum sizes of three identities out of four and five out of seven. Signatures, authenticated identities, valid proposals and durable signing state are model premises. The candidate follows the Tendermint prevote and precommit pattern. [Native continuation](SOVEREIGN-CONTINUATION.md) · [Tendermint consensus specification](https://github.com/cometbft/cometbft/blob/main/spec/consensus/consensus.md)

## Contract and experiment

At one height and parent with a fixed roster, an honest validator prevotes at most once per round. It can prevote a valid proposal if its lock is empty, it already locks that proposal, or a prior-round prevote quorum for that proposal is from at least its locked round. A validator persists the current round and proposal lock before releasing its precommit. Precommit requires a current-round prevote quorum. Finality requires a quorum of precommits for the same proposal and round.

The model enumerates three rounds, two valid values and every in-bound fault count for each roster. Honest signer identities can be renamed when their locks match. For each potential prevote quorum, the model includes every subset of honest signers receiving the proof and locking. Its safety check allows all faulty identities to contribute to each quorum. The independent quorum-intersection calculation checks that at least one honest validator belongs to every pair of quorums, which justifies representing at most one prevote proof per round. The model tracks whether more than one value can reach finality in a history. A test deliberately removes the prior-proof gate and checks that the monitor detects conflicting finality in the abstract model.

For the recovery comparison, both rules begin at the same modeled split of durable locks with no value yet able to finalize. The candidate receives the latest authenticated proof from a stable proposer. All honest validators are available and faulty identities withhold support. The existing fixed-lock rule is granted any valid proposal that can assemble a quorum without moving locks. The recovery count covers states after the first, second and third explored rounds. The subsequent stable-round recovery is checked separately.

| Validators | Faults | States across three rounds | Eligible split states | Round handover recovers | Fixed locks recover |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 4 | 0 | 493 | 48 | 48 | 48 |
| 4 | 1 | 323 | 24 | 24 | 0 |
| 7 | 0 | 1,375 | 236 | 236 | 236 |
| 7 | 1 | 1,053 | 172 | 172 | 108 |
| 7 | 2 | 767 | 112 | 112 | 0 |

All **4,011** modeled states passed the conflicting-finality check. The candidate regained quorum in **200** additional split states. The result covers one height, abstract signatures and a disclosed latest proof. Native round-based consensus still requires production verification of monotone durable signing, proof transport and validation across changing rosters and cryptographic policies, peer scheduling, and restart and partition behavior. The existing ledger provides the certified history and v1 finality verifier. [Release consensus gate](SOVEREIGN-GATES.md)

```sh
python -m cryptogenesis.round_handover --output runs/round-handover.json
python -m unittest -v tests.test_round_handover
```

## Français

Le modèle hors ligne évalue une règle de changement de tour à une hauteur et pour un bloc parent donnés. Le quorum exige trois validateurs sur quatre ou cinq sur sept. Un validateur honnête émet au plus un prévote par tour. Pour voter pour une proposition différente de celle qu’il a verrouillée, il doit disposer d’une preuve de quorum en faveur de cette proposition dans un tour antérieur au tour courant, au moins aussi récent que son verrou. Le vote de préengagement exige un quorum de prévotes du tour courant et la sauvegarde préalable du verrou. La finalité exige un quorum de préengagements pour la même proposition et le même tour.

Le modèle examine **4 011 états** sur trois tours, avec deux propositions valides et tous les nombres de validateurs défaillants dans les limites déclarées. Aucun état modélisé ne permet deux décisions finales incompatibles. Avec un proposant stable, une preuve authentifiée du quorum le plus récent et tous les validateurs honnêtes disponibles, la règle de changement de tour rétablit un quorum dans **200 états** supplémentaires par rapport aux verrous fixes. Les signatures et la persistance des verrous sont des hypothèses du modèle. La validation du protocole natif exige encore des preuves sur le stockage, les changements de politique et de validateurs, les redémarrages et la reprise après partition. [Critères de qualification](SOVEREIGN-GATES.md)
