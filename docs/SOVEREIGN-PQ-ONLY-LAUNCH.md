# SOVEREIGN PQ-only valueless launch profile

`pq-only-valueless-v1` is an opt-in genesis for the independent testnet. Each account, recovery policy, validator identity, governance approval and finality vote requires both ML-DSA-65 and SLH-DSA-SHA2-128f. Its native state begins with the elliptic-curve family retired. RSA-PSS reserve admission and experimental algorithms are ineligible throughout its history. The existing GENESIS and REGENESIS genesis configurations and their certified histories keep their original interpretation. [ML-DSA standard](https://csrc.nist.gov/pubs/fips/204/final) · [SLH-DSA standard](https://csrc.nist.gov/pubs/fips/205/final)

## Policy invariant

- The genesis hash commits to the exact launch profile. The validator and account key sets at genesis must contain exactly the lattice and hash suites with threshold two.
- All later registration, rotation and prepared recovery policies use the same allowlist. The minimum threshold is two and there are exactly two eligible keys. Every new-key proof and each authorization require both, under their registered role and transcript domain. There is no branch that can change the profile after genesis.
- Each irrevocable certificate validates the signatures of a quorum against the pinned pre-block validator policies. Every submitted governance approval also needs the two signatures of its registered validator identity. The existing quorums are three of four or five of seven.
- Retirement of either eligible family would breach the floor and is rejected. The classical research-reserve option is a different genesis profile, which cannot be combined with PQ-only.
- Optional genesis metadata `native_asset` contains `symbol` and `decimals`. It changes the genesis commitment and gives clients a stable denomination for display. Balances remain conserved integer units from the initial allocation. An omitted field preserves the historical genesis format.

The floor requires both signature families for the whole history. Within the isolated single-family signing model, one family alone cannot authorize an operation or form a validator vote. If a legitimate signer loses an entire family, that signer loses its ability to authorize. A funded account can still recover if its prepared policy has both surviving credentials and the algorithms still verify. If fewer than three of four validators have both keys available, advancing the chain requires restoring quorum or ending the experiment. Shared host, entropy, crypto implementation, custody and hash dependencies remain within the threat assumptions. The profile does not change network transport. Pinned OpenSSH authentication has its own classical key and transport assumptions. Checkpoint provenance and freshness require separate trust.

## Reproduce

    python -m qualification.pq_only_gate --directory runs/pq-only-proof

Use a new run directory. The gate executes signed transfers, account registration, account key rotation, prepared recovery, detached validator rotation, and a quorum outage and exact resume on four local validator processes. It independently verifies the public archive using the run's recorded genesis and terminal commitment. Its denial tests cover threshold-one policies, classical signatures, incomplete governance, deficient certificates and removal of either required family.

The tested run had 20 passing checks across seven certified blocks. The final balances were Alice 978, Bob 22 and Carol 0. The four executables ran on one host. [Public run report](../evidence/sovereign-pq-only-launch.json)

## Operate a disposable network

Create a fresh genesis and start the existing local operator:

    python -m cryptogenesis init --directory runs/pq-only-operator --pq-only
    python -m cryptogenesis.operator --directory runs/pq-only-operator \
      --start-network --faucet-account alice --port 8788

Open [the local console](http://127.0.0.1:8788). Both `status` and pinned archive `verify` report the launch profile and active suites. The genesis document exposes no private credentials.

For the separately hosted ceremony, use `--pq-only` on every `cryptogenesis.multihost prepare-validator`, and also on `cryptogenesis.multihost assemble`. Leave `--research-reserve` absent. Assembly rejects a registration with keys outside the required pair. Each validator keeps its role-specific private wallet. Complete pinned genesis installation and OpenSSH setup using the [deployment runbook](REGENESIS-DEPLOYMENT.md).

This profile is qualified for valueless testing of the native dual-PQ floor. Independent third-family admission, recovery after complete loss of either eligible family, operation over independently administered PQ-only hosts and financial-mainnet qualification remain open.

## Résumé

Le profil de genèse `pq-only-valueless-v1` exige deux signatures, ML-DSA-65 et SLH-DSA-SHA2-128f, pour les comptes, la récupération, la gouvernance et les certificats des validateurs. Le retrait de l’une des deux familles est refusé. L’essai local a vérifié les migrations, la reprise après une perte de quorum et le rejeu intégral. Une troisième famille indépendante et la qualification pour des actifs réels restent ouvertes.
