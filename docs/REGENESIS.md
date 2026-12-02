# CRYPTOGENESIS Ω — Operation REGENESIS

The GENESIS protocol remains the default. The new research genesis commits to a narrowly scoped reserve policy for a disposable, valueless network. A historical GENESIS chain keeps its original rules. Reserve activation requires a new network that commits to the profile at genesis. Reserve enrollment and both subsequent retirements take place on that same network and preserve its certified history.

## Run the qualification

```sh
make bootstrap
make test
make catastrophe
make regeneration
make adversarial
make history-demo
make research
make integration
make release
```

Choose a fresh `RUN_DIR`, `REGEN_DIR`, or `HISTORY_DIR` to repeat the corresponding experiment. Each regeneration scenario holds private demonstration credentials and validator journals outside its `public` folder. The folder contains the progress record, public archive and observed result. Keep the working directory private.

The English and French console loads the current `REGEN_DIR` report when launched with `make testnet`. The report is a record from the isolated experiment. The live wallet and ledger sections continue using the network launched by the console.

The witness demo uses locally generated keys and an explicitly supplied policy digest. Use the digest in `runs/history/demo-policy-digest.txt` to reproduce the demo verification within its stated time window. For operational bootstrap, obtain the trusted witness-policy digest and freshness constraints independently of the downloaded history. Pass them to `make verify-history POLICY_DIGEST=... MINIMUM_HEIGHT=...` or use the history verifier directly with an independently retained previous anchor. See the [checkpoint and snapshot workflow](HISTORY.md).

`make research` runs the existing archive study and the additional receipt reuse study. Set `FRONTIER_SOURCE` to the documented pinned upstream directory to exercise actual FRONTIER Ω retention. The reuse path remains advisory and uses only public archive evidence. In the [pinned upstream run](../evidence/regenesis-frontier-retention.json), the successor made one fresh signature check versus 58 for the complete replay with in-process memoization. The retained first cycle had already made 57 checks under the same pinned input and trust assumptions.

## Regeneration rules

1. The ledger starts with Ed25519, ML-DSA-65 and SLH-DSA-SHA2-128f. Both account and voting authorization require two eligible families in the default policy.
2. The new research profile only admits the reserve after certified Ed25519 retirement. Governance approval and block finality still use the remaining enrolled families. No existing identity gains a new key purely because the global suite becomes eligible.
3. Account owners authorize their own updates and prove possession of every newly enrolled key. Validator updates keep the same validator identities and require current governance approval plus proof of possession. Nodes use their retained signing database and load the new keys under the certified policies.
4. The new portfolio contains module-lattice, stateless-hash and factoring families. A second retirement is authorized and voted using surviving keys only. The research profile requires threshold availability for every validator policy and access through spending or prepared recovery for every funded account.
5. The experiment uses the same owner IDs and asset supply throughout. The archives are replayed from their original genesis against independently captured live outcomes. A signed witness checkpoint adds a separate operational trust anchor.

The detached governance workflow can authorize retirement, admission and rotation from separately held validator wallets. It combines fragments into an ordinary governance transaction after verifying a pinned archive. Validator identities stay fixed through key rotation.

The only reserve suite is RSA-PSS 3072 with SHA-384. RSA and Ed25519 cannot simultaneously be eligible because one scalable Shor capability couples their hardness assumptions. RSA gives classical diversity under the specified isolated-family model. It does not give a third independent post-quantum family. The primary literature comparison, implementation decisions and reserve qualification limits are in [the reserve evidence](RESERVE-EVIDENCE.md).

## Consensus and fault boundaries

Four validators require three votes and the safety argument assumes at most one Byzantine identity. Seven validators require five votes and assume at most two Byzantine identities. Any two qualifying quorums intersect in at least one honest identity under those assumptions. Honest validators must preserve durable non-equivocation and their exact genesis. The finite model records counterexamples outside the bounds and separates the intersection proof from liveness.

The current protocol uses coordinated proposals and validator-side verification. Secure transport and separate validator custody protect different roles. A coordinator can delay or withhold progress but cannot independently finalize a block or spend an owner's assets. With insufficient quorum, stop and restore access to the original durable signer state. The protocol remains unavailable if a usable quorum cannot be reached. Autonomous peer discovery, a view-change protocol and dynamic validator membership are open.

A mature round-based engine such as CometBFT is a viable comparison for the production liveness requirement. Its published consensus uses proposer rounds and lock changes, and its native wire format defines specific key and vote encodings. An application integration would need independent qualification of native vote, certificate, bootstrap and light-client enforcement under CRYPTOGENESIS policy. The release keeps the established certified state machine for the actual regeneration experiment. [Consensus specification](https://github.com/cometbft/cometbft/blob/main/spec/consensus/consensus.md) · [Cryptographic encoding](https://github.com/cometbft/cometbft/blob/main/spec/core/encoding.md)

An independent archive witness policy protects joining clients only when they obtain a fresh trusted pin and verify its continuity. A client without an independent history anchor cannot distinguish two valid-looking histories after enough historical signing authority fails. A hash, entropy, library, operator or host failure can also cross signature-family boundaries.

The multi-host packages are designed for valueless deployment through pinned OpenSSH transport, with loopback validator services and validator-local private keys. Start the validator services, complete the host-key and role ceremony, then run `make testnet-multihost MULTIHOST_DIR=coordinator-data SSH_IDENTITY=...`. Use authorized hosts and an independently verified host-key manifest. Co-located SSH testing exercises real transport and role separation. It provides no evidence of separate infrastructure failure domains. The coordinator and its configuration are availability dependencies. Its current preflight requires every declared SSH peer before starting. The rehearsals test subsequent peer loss and recovery. See [the deployment ceremony and reconnect runbook](REGENESIS-DEPLOYMENT.md).

## Interoperability and custody

The Git verifier applies current account approval policy to an exact commit served as a local object. The witness-backed custody snapshot is a second external consumer. It verifies a bounded public balance statement under a pre-pinned witness policy. An institution can use that receipt as an input to reconciliation.

For Bitcoin and Ethereum, an application or custody integration can add its own approval requirements where the host protocol already provides an applicable authorization path. Established assets, underlying signature rules and consensus finality remain governed by each host. Stablecoin issuers, wallet providers, institutional custodians and identity issuers can apply separately held approval roles for the operations they already control. The prototype demonstrates a Git gate and an external read-only snapshot verifier. Host-chain deployment and hardware-backed signer qualification remain open. See the [offline custody and backup workflow](CUSTODY.md) and [protocol extension](REGENESIS-PROTOCOL.md).

## Critically scoped release verdict

| Requirement | Verdict |
|---|---|
| Independent blockchain | **PARTIALLY VERIFIED.** Independent consensus history and real local processes. Multi-host bootstrap and transport can be exercised with managed hosts. Four and seven co-located validators used independently keyed SSH services. An independent-host deployment must be verified separately. |
| Cryptographic survival | **VERIFIED within the published isolated-family model.** GENESIS preserves authorization through any one of its three modeled family failures. |
| Regeneration | **PARTIALLY VERIFIED.** The research profile exercises a real, standardized classical reserve. An independently qualified third post-quantum defense is still required. |
| Repeatable resilience | **VERIFIED within the classical model.** Ed25519 retirement, reserve admission and enrollment, followed by a second retirement of either lattice or hash-based signatures. |
| Historical integrity | **PARTIALLY VERIFIED.** Complete archive replay plus independently pinned witness verification. Real witnesses, durable external pins and their ongoing distribution remain an operator responsibility. |
| Distributed security | **PARTIALLY VERIFIED.** Quorum bounds and local fault tests cover the stated assumptions. Full BFT liveness and independent network partitions remain open. |
| Recursive intelligence | **PARTIALLY VERIFIED.** Connected research cycles measure useful receipt reuse, with the option to exercise actual pinned FRONTIER Ω retention. Operational continuous monitoring and upstream HARNESS orchestration remain open. |
| Interoperability | **VERIFIED for the Git and custody-snapshot reference consumers.** |
| Launch infrastructure | **PARTIALLY VERIFIED.** Opt-in genesis and deployment tooling, local testnet, operator wallet, historian, explorer and release packaging. Public deployment, hardware-backed signing, and production incident exercises remain open. |
| Production qualification | **BLOCKED.** An independent security review, separately administered validator infrastructure, validated custody and incident procedures, and a qualified production reserve are required. |

## Résumé en français

REGENESIS ajoute un profil de recherche sans valeur financière. Après le retrait certifié d’Ed25519, les validateurs peuvent admettre RSA-PSS. Les propriétaires et les validateurs inscrivent ensuite leurs nouvelles clés avec preuve de possession. Le registre peut alors retirer la famille à réseaux ou la famille à hachage et poursuivre sous la politique restante. Le profil établit une capacité de régénération dans un modèle classique borné. Une troisième défense postquantique indépendante reste à qualifier.

Le vérificateur historique accepte une politique de témoins établie par un canal indépendant. Le registre d’origine et les empreintes signées sont conservés. Les archives, la console bilingue et les outils de lancement des réseaux d’essai sont utilisables pour la qualification locale. L’exploitation sur des hôtes indépendants, la garde institutionnelle et l’audit de sécurité externe restent des étapes de qualification.
