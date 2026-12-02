# Signed round transcript qualification

A local, valueless fixture exercises the [round handover model](ROUND-HANDOVER.md) with four disposable validator identities. Each vote requires both ML-DSA-65 and SLH-DSA-SHA2-128f. Two candidate blocks contain different valid transfers from the same fresh PQ-only genesis. The fixture uses the ledger’s proposal verifier and enrolled signature policies. [Signature qualification](SOVEREIGN-SIGNATURE-INTEROP.md)

The signed message is the research domain `CRYPTOGENESIS/round-transcript/research/v1`, followed by a zero byte and canonical JSON. It binds `chain_id`, `height`, `parent`, `epoch`, `roster`, `round`, `phase` and `proposal`. The roster commitment includes validator identities and policies plus retired families. The proposal commitment covers the full valid block body. The proof maps three distinct enrolled validators to their signature pairs. The native finality domain remains a separate verifier input.

A private SQLite journal commits each vote before returning its signatures. A precommit locks the proposal after a same-round prevote quorum. When a validator with a lock prevotes for a different proposal, the signer requires a quorum proof for that proposal from at least its locked round and before the new vote’s round. Closing and reopening the journal reauthenticates prior votes. The exercise checks exact signature retention, refusal of a conflicting prevote when its proof is unavailable, success after the later proof, and refusal of an earlier round after a second reopen.

The saved public transcript validates four quorums with 24 post-quantum signatures. Replay verifies the two proposals and the signed quorum sequence against the included disposable genesis. Rerun the experiment to observe SQLite behavior. Qualification covers a fixed roster and parent, ordinary journal reopen, and a deterministic fixture schedule. Crash recovery during a write, protection against storage rollback, peer scheduling, policy and roster transitions, and end-to-end native finality remain engineering gates.

```sh
python -m qualification.round_transcript --output runs/round-transcript.json
python -m qualification.round_transcript --verify runs/round-transcript.json
python -m unittest -v tests.test_round_transcript
```

## Français

Un scénario local sans valeur financière exerce le changement de tour avec quatre identités de validation jetables. Chaque vote exige une signature ML-DSA-65 et une signature SLH-DSA-SHA2-128f. Le message signé engage la chaîne, la hauteur, le parent, l’époque, les politiques des validateurs, le tour, la phase et la proposition.

Le test ferme puis rouvre le journal SQLite, vérifie la conservation de la signature d’origine et observe le refus de changer de proposition avant réception du quorum de prévotes requis. La preuve du tour suivant permet la reprise. Après une seconde réouverture, le validateur refuse de remonter à un tour antérieur. Le document public permet de rejouer quatre preuves de quorum et de vérifier 24 signatures avec les clés publiques de la genèse du scénario. Les essais couvrent une liste fixe de validateurs et un parent fixe. La reprise après panne pendant une écriture, les changements de politique ou de validateurs et la finalité de bout en bout restent à qualifier.
