# Separate Constitutional TEST experiment

This opt-in Linux AMD64 candidate runs a finite, valueless exercise in its
own namespace. No dependency on a personal machine or earlier network.
Each blank project makes a random 128-bit experiment name. A native chain
identifier commits the name, public policies, protected proposal commitment,
TEST authority scope, software inputs, execution configuration and allocations.
The name never represents continuity, authorization of an official origin,
adoption or a claim that an earlier history is absent.

## Reproduce

Use a clean checkout of this revision with Git, Bash, Docker Engine with
Compose v2, Python 3.12.16 and a disposable Python environment. From the
repository root run

```sh
python3 -Im pip install --only-binary=:all: --no-deps --require-hashes -r research/genesis_test/constitutional_testnet/requirements-build.txt
bash research/genesis_test/constitutional_experiment/check.sh
```

This builds the **unsigned** RC9 TEST wheel
from the unchanged inputs, checks its digest and constructs a distinct derived
runtime outside the checkout. It runs unit tests, four containers, a restart
of the same four stores and a fresh offline reader. Only disposable CI
volumes in the new random Compose project are removed at the end. Never
point it at existing signers, data, cloud accounts or custody. No host ports
are published. The HTTPS test connects to a loopback reader with an ephemeral
test trust anchor. TLS keys have no native ledger role.

For a process-interruption test with the same installed Linux dependencies,
place the newnet directory beside a fresh derived cryptogenesis package.
Run `python3 -B -m newnet.exercise /path/to/absent-test-directory` from its
parent. This version uses private loopback sockets and **retains** generated
TEST directories. Keep them private. Node 3 stops after H2. The other
validators and witnesses continue and it replays the original history on
restart. Do not copy a signer to another host.

For a keyless replay, export only genesis.json, block-1 through block-12 and
witness-1 through witness-12 from the same history. Pass independently
trusted file digests to `python3 -B -m newnet.readback DIRECTORY GENESIS_SHA256
FINAL_WITNESS_SHA256`. Sources within one test administration only cross-check
consistency. The program verifies native certificates, renewed checkpoints,
state roots, execution receipts, balances and total supply. Never publish
the exercise stores. Keep any private proposal archive separate. The offline
`mandate.verify_edition(path)` checks the exact proposed edition against a
domain-separated commitment. No archive or private proof is used in CI.

## What the run means

- At H1, a distinct dual-PQ TEST holder nominates a compatibility review.
  This carries zero spending authority and zero Governor votes. Separate
  tests require the nominee's consent, review and functioning seat quorum
  before irreversible transition to ordinary governance. No vacancy
  restores founding powers. The mandate cannot adopt, spend, transfer
  another owner's assets or grant itself additional powers.
- H2 and H3 fund a TEST account from a separate exercise owner and pay a
  visitor. H4 and H5 deploy and call the pinned Osaka TEST register. H6
  through H12 deploy the Wasm collection, define and issue a lot and a
  unique item, and transfer both. These examples establish limited
  interoperability. EVM selection applies only at a new experimental origin.
- Validators use individual encrypted vaults, separate local wrapping volumes,
  single-store locks and persistent per-height intent records. Native direct
  certificates require three of four votes. Each checkpoint requires two
  of three witnesses. All roles use newly generated disposable keys under
  common administration. Distinct keys alone cannot prove independence.
- Four private peer addresses are fixed in Compose. Signed ledger objects
  and checkpoint proofs authenticate effects. Initial membership uses the
  isolated lab network. Node 1 coordinates proposals. Loss of this driver
  or its storage can stall the exercise. A local lock cannot fence cloned
  volumes across hosts. This build supplies neither cross-host custody nor
  public TLS or a standing wallet service. No live opening or release.

## Français

Essai constitutionnel isolé et sans valeur. Chaque projet vierge reçoit sa
propre identité, ses clés et ses volumes. Un redémarrage conserve la même
origine. Aucune reprise de l'historique d'un autre réseau. Le mandat initial
est limité et ne crée aucun vote fictif. Les quatre validateurs et les trois
témoins de cet essai technique relèvent d'une administration commune. La
lecture HTTPS locale en français et en anglais ne vaut pas ouverture publique.
