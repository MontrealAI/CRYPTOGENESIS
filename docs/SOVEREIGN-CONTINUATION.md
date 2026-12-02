# SOVEREIGN coordinator continuation

A standby can continue an already voted proposal after the active coordinator disappears. The signer protocol is unchanged. Validators retain one exact signed vote per height, validate the certificate under the current authorized families, and keep their original signing databases. Chain, vote and archive formats replay under the original rules.

## Operator procedure

Provision separate primary and standby coordinator directories. Install the same trusted genesis, peer pins, and authorized per-validator transport credentials in both directories. Give each an independent SSH client identity. Keep spending, recovery, governance and validator signing wallets off the standby. The standby needs RPC transport authorization for the configured validators.

Start the pinned SSH transport on the standby. The default startup requires every configured validator. Pass `--allow-quorum-start` when only the available quorum needs to participate.

```sh
python -m cryptogenesis.multihost tunnel --directory standby \
  --identity standby-ssh-key --allow-quorum-start
```

From another terminal, run either one continuation check or periodic continuation.

```sh
python -m cryptogenesis.continuation --directory standby
python -m cryptogenesis.continuation --directory standby --follow --interval 2
```

A standby first verifies certified history from pinned genesis and forwards that history to lagging reachable validators. It then asks each synchronized peer for its next durable vote at the exact parent. The authenticated query reads only existing signer records. The standby verifies the proposal, expected peer identity, block commitment and every vote signature under the same policy used by ordinary finality.

| Observation | Outcome |
|---|---|
| A quorum of valid votes for one exact block | Assemble a certificate from the retained votes and deliver it. |
| One observed pending proposal, at least quorum minus the tolerated fault count of native signed votes, and a responsive quorum | Resume the exact proposal and collect any missing votes through the ordinary certified path. |
| Fewer than the required distinct signed supporters or fewer than a responsive quorum | Wait and retain all locks. |
| Multiple observed candidates without a full certificate | Hold for operator review. |
| Already certified progress | Synchronize reachable lagging validators to that verified history. |

A four-validator configuration has quorum three and assumes at most one Byzantine signer. Continuation may retry from two matching votes. A seven-validator configuration has quorum five and assumes at most two Byzantine signers. Continuation may retry from three matching votes. In each case, quorum-minus-faults includes at least one honest signer under the assumed fault limit. That rule decides when to retry. Full quorum is still mandatory for finality. An observed lock indicates a commitment at a particular height and parent. It does not establish timely availability of the other validators.

Two certificates at one height from the same parent would intersect in at least two signers with four validators or three with seven. Within the stated fault limits each intersection includes an honest signer whose durable lock prevents signing competing body identifiers. This safety reasoning assumes uncompromised surviving cryptographic authorization and intact non-rollback signer storage. The continuation path neither removes nor changes a lock. A missing peer, a timeout, and a relay replacement confer no authority to change a locked proposal.

When an operator has independently bootstrapped [protected history state](HISTORY.md), add `--history-state standby-history` to the continuation command. The relay reloads and reauthenticates that checkpoint at every iteration, and checks again before synchronizing peers or resuming a proposal. It excludes peer histories below the checkpoint or conflicting with it. A lagging peer can still catch up from a reachable verified peer. Missing, expired, or mismatched checkpoints stop network mutations. A relay still requires a trustworthy genesis and verifier. The standby preflight proves configured pin possession and node role. SSH availability and authentication remain separate assumptions from the chain's native family signatures.

## Qualification scope

The local fault test kills an actual primary coordinator process after votes persist and before it retains or delivers a certificate. A clean standby completes the original block without a user wallet or the primary's proposal file. Tests exercise insufficient support, conflicting authorized proposals, and the authenticated-only inspection route.

Separate real OpenSSH rehearsals use four and seven running validator processes on one machine. Each standby has its own SSH credentials and working directory. The rehearsals withdraw enough links to lose quorum, verify that the standby waits, bring back just enough links to satisfy quorum, and synchronize the later-returned nodes. Transport processes, wallets and signer databases are genuinely separate. Physical host boundaries, independent administrators, geography, real hostile network traffic and measured cross-host latency remain outside this qualification.

Coordinator replacement cannot reconstruct a client message that never reached a signer. Active coordinators and applications must retain the exact signed transaction or proposal. A split of durable locks can halt the height permanently. The standby keeps the existing explicit/operator-authorized proposal path. It does not provide round-based view changes, automatic proposal leadership, consensus gossip, or Byzantine liveness.

## Comparison against a mature BFT stack

CometBFT implements the Tendermint round-based protocol with prevote and precommit signing, proposal selection, state-machine recovery, and a light-client design. Adopting it as an ordinary application host would leave finality signatures under that stack's own validator key rules. Application-layer verification or vote extensions alone do not qualify native multi-family finality. A production substitution would need a native multi-family signer and verifier across consensus, validator transitions, catch-up, checkpoints and light clients. It would also need compatibility and migration evidence for deployed chain history.

The implemented continuation path preserves the existing authenticated wire protocol and tests a specific crash-and-partition recovery case. A native multi-family mature BFT deployment remains a separate production gate. [CometBFT consensus specification](https://github.com/cometbft/cometbft/blob/main/spec/consensus/readme.md) · [Validator signing](https://github.com/cometbft/cometbft/blob/main/spec/consensus/signing.md) · [Tendermint safety and termination analysis](https://arxiv.org/abs/1807.04938) · [ABCI methods](https://docs.cosmos.network/cometbft/latest/spec/abci/Methods#verifyvoteextension)
