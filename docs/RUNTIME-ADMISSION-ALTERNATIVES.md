# Computational architecture decisions / Choix des architectures de calcul

| Option | Evidence available to a reviewer | Decision for the valueless public testnet |
| --- | --- | --- |
| Native rules | Balance transfers, Jobs and licensed operations have signed consent, explicit fees and replayable state. The public commercial example measures the direct route, delegated operation and a conventional invoice. | Retain the native paths. Compare the complete transaction, including operator cost and settlement, before introducing VM execution. [Public capability matrix](PUBLIC-TESTNET-MATRIX.md) |
| Fixed-memory Wasm and bounded interpreters | The public C variance instrument compiles to Wasm with pinned Zig. Fresh governance and reviewer approvals are required for optional runtime admission. | Exercise the approved guest within its metering, memory and authority limits. [Reproduction and contract sources](../qualification/prague/differential/README.md) |
| Prague EVM | The differential study covers six official Ethereum execution cases and representative Solidity and Vyper workloads. The signed native test covers atomic commit and rollback across the Wasm and EVM contexts. | Limit the compatibility claim to the execution profile and measured cases. Sovereign signatures authorize the enclosing native state change. [Reproduction and contract sources](../qualification/prague/differential/README.md) |
| RISC-V Linux | The same C source was compiled to a 43,696-byte static RISC-V executable. Native host and emulated invocations matched all 27 signed discrepancy calculations, including zero and negative results. This trial uses the C arithmetic interface. | Available as an off-chain computation target. Consensus admission would also require a deterministic syscall interface, memory bounds, traps, metering, persistence and a cross-implementation replay. [RISC-V specifications](https://docs.riscv.org/) |
| Move VM | Move's type abilities and resource transfer rules could help a developer express ownership and restricted movement. Mapping those rights to existing sovereign asset IDs, authorization and upgrade policy would be necessary. | A candidate for comparative development. No Move bytecode, published module, gas schedule or native admission was qualified here. [Move reference](https://move-book.com/reference/abilities.html/) |
| RISC Zero or another proof VM | A receipt may bind a program image and its public results. Admission would need an enrolled verifier, a maintained security level, explicit public inputs and measured proving, verifying and archival costs. | Research only. The RISC-V arithmetic comparison produced ordinary process output. No proof was generated or verified in that comparison. [RISC Zero receipts](https://dev.risczero.com/api/zkvm/receipts) |

Reproduce the RISC-V comparison from the source tree using Zig 0.15.2, a native C compiler and QEMU user-mode RISC-V. The command checks the executable architecture, runs both compiled programs and independently computes every expected result. Its process timings include startup and describe a single host. They do not measure network throughput or proving cost.

```sh
python -m qualification.compare_riscv --zig /path/to/zig --cc cc --emulator qemu-riscv64
```

## Français

Le calcul natif conserve les autorisations et les engagements monétaires. Les profils Wasm et Prague disposent de contrôles et de reçus reproductibles dans le périmètre indiqué. La comparaison RISC-V a compilé le même instrument en exécutable Linux et confirmé 27 résultats sur le processeur hôte et dans QEMU. Elle justifie l’utilisation hors chaîne pour ce cas. L’admission au consensus nécessiterait ses propres règles d’exécution, de mesure et de reprise.

Move présente un intérêt pour l’expression de droits sur les ressources. Les machines à preuves pourraient permettre à un tiers de vérifier certains calculs sans les reproduire intégralement. À ce stade, ces possibilités demandent une implémentation comparable, une évaluation des coûts et une décision d’admission. Les empreintes des instruments, les droits d’exploitation, l’autorisation des dépenses et l’historique monétaire restent des engagements distincts.
