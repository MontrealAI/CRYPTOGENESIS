# 🌌♾️ CRYPTOGENESIS Ω

**Beyond Quantum Resistance. Toward Superintelligent Cryptographic Resilience.**

The cryptographic survival infrastructure for the age of superintelligence.

**English** · [Français](README.fr.md)

## The mission

Build blockchain infrastructure that can adapt as cryptographic assumptions change: preserve legitimate ownership, replace vulnerable defenses, and restore defensive redundancy.

The engineering begins with explicit assumptions, reproducible experiments, and independently reviewable evidence.

**Anticipate the breakthrough. Out-evolve the threat. Secure the future.**

## GENESIS local testnet

Four validator processes produce quorum certificates and persist a ledger over loopback. Every transaction, consensus proposal and validator vote uses the active signature policy. GENESIS starts with Ed25519, ML-DSA-44 and SLH-DSA-SHA2-128s. Ownership authorization requires two distinct families. Creation and replacement-key enrollment prove possession of every newly enrolled key.

Requirements are Python 3.11+, OpenSSL 3.5+, libsodium, Git and Make.

```sh
make bootstrap
make test
make testnet
```

Open [the local console](http://127.0.0.1:8080). Create a wallet, request 100 valueless test units, send a transfer to `bob`, inspect its block and prepare and exercise recovery. The console runs an independent set of disposable chains for the survival experiment. It distinguishes live node readings from experiment results. Stop local services with Ctrl+C.

Run the experiments separately and replay their public certificates offline.

```sh
make catastrophe
make verify
make benchmark
make research
make integration
make release
```

`make catastrophe` writes the three independent sets of public certificates and live observations to `.genesis/survival.json`. `make verify` authenticates their certificates from genesis and recomputes state. Repeat the live run to reproduce negative decisions and follower catch-up. Research uses a bounded offline cycle, and `make integration` demonstrates a Git approval consumer of the portable policy. `make release` requires a clean Git checkout and builds a commit-derived tarball with a SHA-256 checksum. For container qualification, build with `docker build -t cryptogenesis-genesis .` and run `docker run --rm --network none cryptogenesis-genesis make bootstrap test catastrophe verify research integration`.

The working directory `.genesis/` includes local test secrets. Keep it private. Preserve each validator database alongside its keys and never start two processes sharing one validator key or roll its database back. A fresh directory creates a separate network with independent keys. The default topology is fixed-membership and fixed-leader. If the leader or quorum cannot progress safely, the network halts. Prepared recovery requires two surviving recovery credentials. The release currently demonstrates continued operation with two intact families after retirement. A qualified independent replacement and mainnet readiness remain open.

See the [release verdict and operator runbook](docs/RELEASE.md), [protocol and threat assumptions](docs/PROTOCOL.md), and [runtime inventory](docs/DEPENDENCIES.md).

## Design priorities

- **Cryptographic diversity:** evaluate distinct signature families and authorization policies that tolerate a modeled family failure.
- **Cryptographic agility:** make algorithms, keys, and security policies replaceable through explicit, authenticated transitions.
- **Prepared migration:** establish recovery credentials and ownership rules before existing authorization signatures become forgeable.
- **Verified upgrades:** require reproducible evaluation, independent review, and authorized governance before activation.
- **AI-assisted research:** use AI to investigate weaknesses and propose improvements, with no unrestricted access to private keys or production authority.

## First acceptance target: survive, migrate, restore

Under a published threat model, simulate the complete compromise of one signature family.

The experiment must demonstrate that:

1. An attacker able to forge signatures from that family cannot authorize an unauthorized transfer or policy change.
2. Legitimate owners can migrate using the surviving authorization rules.
3. The migration rejects replay, downgrade, and substituted recovery keys.
4. The system retires the compromised family and restores the intended defensive redundancy.
5. Failure controls expose the configurations in which ownership protection or migration availability no longer holds.

GENESIS exercises survival and migration, with the redundancy restoration target still open. The protocol specifies the key custody, implementation and consensus assumptions.

## Initial milestones

- [x] Specify the threat model, authorization policy, and migration state machine.
- [x] Build a minimal executable ledger and isolated compromise simulator.
- [x] Publish reproducible results, counterexamples, and limitations.
- [x] Extend the experiment to distributed consensus and network-wide upgrades.
- [ ] Commission independent review before considering deployment with real assets.

**Build now. Verify relentlessly. Evolve continuously.**
