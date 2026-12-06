# ERC-4626 performance and recovery

The RC.11 qualification supervisor cut the full SOVEREIGN vault fixture from **179.427 s to 17.997 s** inside the registered interval, a **9.97×** improvement. All 14 operations matched the original OpenZeppelin accounting oracle. The existing adverse RC.9 comparison remains part of the record. [Original receipt and reproduction](README.md)

| Execution path | Vault lifecycle | Keyless restore | Workload boundary |
| --- | ---: | ---: | --- |
| Published RC.9 evidence | 262.077 s | 78.632 s | Native producer and 19-certificate history |
| Published Geth evidence | 0.716 s | 0.602 s | Prague transactions, receipts and block archive |
| Fresh RC.9 reproduction | 189.089 s | 55.892 s | Same pinned RC.9 and 19-certificate workload |
| Fresh Geth 1.17.11 reproduction | 0.545 s | 0.565 s | Same pinned Geth and Prague archive workflow |
| RC.11 stock | 179.427 s | 54.735 s | Signed native production and stock history replay |
| RC.11 supervised | 17.997 s | 6.585 s | Same interpreter and certificate rules. Replay uses the stock history. |
| Anvil 1.10.1, REVM-backed | 0.352 s | — | Fresh, signed local Prague transactions and receipts |

The RC.11 producer pair used the same issued Linux x86-64 wheel, dependencies, compiler output, contract inputs and admitted Prague interpreter. Both fixtures enrolled the exact RC.11 source. Fresh test keys were used separately for each producer. Both matched 13 successful operations, one expected refusal, 24 ordered logs, seven rounding previews and 104 state observations. The terminal contract state accounts for 1,000,000 valueless asset units, zero remaining shares and one unit of rounding in the vault. Each native history has 19 certificates. The stock verifier also restored the candidate's history to its exact terminal pin in **52.965 s**.

## Measurements and attribution

Of the stock producer's 185.892 s of full profiled wall time, 167.467 s occurred within 182 broker exchanges, 112 read-only and 70 transactional. Their intervals include worker startup, IPC, reads and execution. The existing qualification supervisor preloads the pinned interpreter in a separate process and forks a fresh guest for every exchange. Its 182 exchanges consumed 6.089 s. The experiment retains the stock state lookups, exchange wire protocol, resource limits, native authorization and re-execution for certification. The profile includes overlapping call times.

| Full producer process | Stock | Supervised |
| --- | ---: | ---: |
| Wall including setup and shutdown | 185.892 s | 25.045 s |
| Measured parent and reaped-child CPU combined | 179.726 s | 25.294 s |
| Highest reaped-child RSS sample | 50.1 MiB | 50.4 MiB |
| Broker exchange time | 167.467 s | 6.089 s |

Linux reports the highest reaped-child RSS as a per-process high-water mark. An earlier supervised sample recorded 557.3 MiB, so repeated simultaneous memory and PSS measurements remain open. That first sample used the authenticated RC.11 wheel with the historical RC.9 fixture's governance source identifier. The exact RC.11 pair in the table supersedes it. The readback retains the earlier timings and the higher memory sample.

The fresh Geth lifecycle remains **33.0× faster** than the supervised native lifecycle on these recorded intervals. Geth and Anvil match gas for all 14 cases. Their execution receipts exclude native dual-PQ certification, and the Anvil result excludes recovery. Distributed latency, complete service cost, sustained load and externally administered acceptance remain separate measurements.

The launcher and keyless procedure were also reused for a separate eight-operation upgrade lifecycle that preserved an exact 127-bit quantity through a native proxy upgrade. [OpenZeppelin UUPS evidence](../openzeppelin_transcendence/uups/README.md)

## Reproduce with the authenticated public package

Use the [existing ERC-4626 preparation procedure](README.md) to compile the exact fixture. Use a separate clean Python 3.12 Linux environment with the [RC.11 wheel and signed inventory](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.11) and the admitted Prague requirements. Verify the files and package bytes against that signed inventory. The profile runner also verifies the installed Python modules against the wheel. Each output directory starts empty. The producer reference is the retained comparison receipt from the existing procedure.

```sh
profile=qualification/erc4626_portability/profile_rc11.py
for launcher in stock supervised
do
  "$RC11_PYTHON" -B "$profile" native --profile "$launcher" \
    --compiled "$COMPILED" --wheel "$RC11_WHEEL" --reference "$ORIGINAL_RECEIPT" \
    --output "$WORK/$launcher"
done

"$RC11_PYTHON" -B "$profile" replay --profile stock \
  --compiled "$COMPILED" --wheel "$RC11_WHEEL" --archive "$WORK/stock" \
  --output "$WORK/replay-stock"
"$RC11_PYTHON" -B "$profile" replay --profile supervised \
  --compiled "$COMPILED" --wheel "$RC11_WHEEL" --archive "$WORK/stock" \
  --reference "$WORK/replay-stock/native-keyless.json" --output "$WORK/replay-supervised"
"$RC11_PYTHON" -B "$profile" replay --profile stock \
  --compiled "$COMPILED" --wheel "$RC11_WHEEL" --archive "$WORK/supervised" \
  --output "$WORK/replay-back-to-stock"
```

Run the pinned third engine from the same Linux host and reference receipt. Its binary SHA-256 is in the script and evidence, and its archive and build provenance are anchored in the [Anvil release](https://github.com/foundry-rs/foundry/releases/tag/v1.10.1).

```sh
"$RC11_PYTHON" -B qualification/erc4626_portability/anvil_reference.py \
  --compiled "$COMPILED" --anvil "$ANVIL" --reference "$ORIGINAL_RECEIPT" \
  --output "$WORK/anvil"
```

The [machine-readable readback](results/readback.json) records source pins, evidence digests, scope and test outcomes. The [frontier inventory](FRONTIER-ENGINEERING.md) records prospective adoption boundaries. This branch qualifies the local experiment. Production admission of either launcher or an alternative native engine remains open. Admission needs reproducible resource limits under load and a governed change that preserves replay of existing authorized histories.

## Français

Le scénario complet du coffre a pris **17,997 s** avec le superviseur, contre **179,427 s** avec le lanceur standard de RC.11. Les 14 opérations ont produit les mêmes résultats, dont un refus attendu. Un million d’unités d’essai sont conservées, toutes les parts sont fermées et une unité d’arrondi subsiste dans le coffre.

Le rejeu sans clés du même historique de 19 certificats a pris **6,585 s**, contre **54,735 s**. Le vérificateur standard a aussi rétabli l’historique produit par le superviseur jusqu’au point de contrôle exact. Les 182 échanges avec les processus d’exécution représentaient environ 90 % du temps total standard. Le superviseur précharge l’interpréteur et crée un processus par requête. Les règles d’autorisation et de certification demeurent appliquées pendant les essais.

Geth a terminé le scénario local en **0,545 s**. Anvil a reproduit les résultats et les coûts de gaz de Geth sur Prague en **0,352 s**. Cette durée exclut la restauration et la certification native. Le reçu conserve le pic de mémoire relevé dans un essai préliminaire. Les mesures locales, la qualification distribuée et la mise en service disposent de preuves distinctes.
