# CONTINUUM · Unification

The isolated `unified-pq-research-v1` profile combines the restored-reserve rules with native phase and ledger certificates. Each peer derives the exact two-family signing pair from the certified parent and the proposed block. The parent pins the chain, slot, epoch, roster, retired families and admitted reserves. Prevoting and precommitting share one durable journal across both candidates at a height. The ledger also checks the native certificate under the pre-block roster. Reserve admission and every enrollment require their existing authenticated approvals and possession proofs. Standard ledger entry points reject this research genesis.

The controller supplies disposable wallets, transaction envelopes and delivery schedules. Independent peer processes exchange signed messages over loopback, assemble quorum certificates and install a verified prefix. At retirement the fixture disables new signing with the outaged suite and retains verification for historical signatures. The two-candidate schedule includes an ordinary spend signed before the loss. In the absence of a prior authenticated prevote proof, a new proposer may choose another eligible candidate whose authorized pair is available. An existing proof keeps its candidate binding, even if its signing pair becomes unavailable.

The trusted model requires at most one equivocating validator in four or two in seven, a stable single certified parent and durable independent journals. Within the bound, the intersection of two same-parent quorums contains an honest validator across signing routes. Both suites on the route must still be available for a clean vote. Shared cryptographic or administrative compromise can invalidate these assumptions. The experiment provides a controlled exit, with a bounded safe halt if suitable signers or quorum are unavailable. It covers authenticated one-seat membership replacement, not arbitrary membership resizing or concurrent reconfigurations.

| Gate | Boundary |
| --- | --- |
| Native regeneration | Two successive changes of signing families with preauthorized valueless transaction envelopes. Unbounded admission, transport security, cross-provider operation and a proof covering general adversarial schedules require separate qualification. |
| Reserve assurance | The pinned SQIsign and FAEST variants carry lab evidence. Physical Arm64, side-channel and fault testing, independent FAEST v3 implementation provenance and external cryptographic approval remain open. |
| Sovereign operation | Signed deployment evidence and current trust mechanisms support operator staging. Durable operation requires separately administered compute, validators, witnesses, checkpoint custodians, peer connectivity and physical signing. A shared hosting dependency failed the provider-loss control. |
| Bounded research construction | The worker identifies an admissible diagnostic obstruction, tests candidates via the exact conventional constructor and submits the compiled artifact to a separately pinned verifier. The exact specialist stays preferred on measured end-to-end costs. |
| Proof replay | Two local statements replayed in Lean and nanoda. The publisher's 385-statement qualification still requires a suitably resourced, authorized executor. |

[Reserve qualification](SOVEREIGN-FAEST.md) · [Deployment preflight](SOVEREIGN-DEPLOYMENT-PREFLIGHT.md) · [Diagnostics](CONTINUUM-DIAGNOSTICS.md) · [Kernel replay](CONTINUUM-KERNEL-REPLAY.md)

## Reproduce

Use a fresh output directory and the pinned public SQIsign and FAEST archives. The providers run in separate socket-denying runtime sandboxes. Peer messages use local loopback. Keep the private fixture directory separate from public evidence exports.

```sh
make unified-campaign CONTINUUM_PQ_DIR=runs/unified-four CONTINUUM_VALIDATORS=4 \
  CONTINUUM_RETIRED_FAMILY=lattice CONTINUUM_SECOND_FAMILY=hash-based
make unified-campaign CONTINUUM_PQ_DIR=runs/unified-seven CONTINUUM_VALIDATORS=7 \
  CONTINUUM_RETIRED_FAMILY=hash-based CONTINUUM_SECOND_FAMILY=isogeny-research
python -m qualification.unified_campaign --sqisign-archive runs/pq-submissions/sqisign.zip \
  --faest-archive runs/pq-submissions/faest.zip --verify runs/unified-four \
  --chain-id "$TRUSTED_CHAIN_ID" --tip "$TRUSTED_TIP"
```

For public replay, supply commitments independently of the files being checked. Replay verifies genesis possession, every round seal and its native certificate, all expected transitions, the competing spend proof, and terminal ownership. Disconnection, provider availability and process interruption markers are observations of the live schedule. Cryptographic replay rechecks the resulting certificates.

## Français

Le profil d’essai combine les retraits postquantiques avec la finalité native. Chaque proposition détermine la paire de signatures requise au même parent certifié. Un même journal durable protège les votes pour les propositions concurrentes. Le rejeu public vérifie la possession des clés de genèse, les changements de politique, les certificats de ronde et les soldes. L’exploitation permanente, la garde matérielle et la qualification externe nécessitent des preuves distinctes.
