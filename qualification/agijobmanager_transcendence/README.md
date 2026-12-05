# AGIJobManager Transcendence · Qualification

This suite implements the valueless campaigns enrolled in [issue #72](https://github.com/MontrealAI/CRYPTOGENESIS/issues/72). The frozen subject is AGIJobManager v1.20.2 at `5d5670df9dbbc79da115e0a44b71989f34df58c1`. The native ledger reference is [immutable RC.9](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.9) at `055de3aea48d240a2f9cda152abfc3b7a31acbed`. Geth Osaka uses the unchanged application. The V5 fixture uses the separately recorded valueless constructor adaptation, with exact compiler, ABI, linked dependencies and deployed-runtime checks. The earlier unchanged-contract portability result remains in the [frozen comparison](https://github.com/MontrealAI/CRYPTOGENESIS/tree/45009e6d1cec715566282e60a97d2e3426212fa9/qualification/agijobmanager_head_to_head).

## Freeze the workload

```sh
python -m qualification.agijobmanager_transcendence freeze 1000 workload.json
sha256sum workload.json
python -m qualification.agijobmanager_transcendence jobs workload.json > jobs.jsonl
```

Retain the plan digest before starting either lane. The workload funds a distinct sequence of Jobs on one Manager and reads every outstanding obligation at one certified state. It cancels every fourth Job. Each remaining Job goes through assignment, submission, three votes and explicit employer acceptance under the existing maximum of three active assignments per agent. The application keeps the existing review and challenge periods. This particular terminal workload exercises explicit acceptance and cancellation. Physical automatic finalization has its own authority, evidence and schedule.

A larger funded-only arm requires its own prospective capitalization and authorization record. For example, `freeze 10000 funded-only.json --funded-only` commits the minimal mock-token increase and allowance needed with the exact original Geth opening. It leaves every obligation outstanding. A funded checkpoint and a terminal economic checkpoint have distinct receipts.

## Execute and verify

- [Geth developer lane](GETH.md) provides bounded signing windows, durable intent and receipt files, an exact recovery procedure, and a cold signed-history verifier. Use the pinned assets and set `SOVEREIGN_LAB_PLAN_SHA256` before invoking the launcher.
- `python -m qualification.agijobmanager_transcendence.native_adapter run --help` lists the certified V5 lane's inputs. Run with a clean checkout of the retained fixture source printed by the adapter, the exact source/compiler materials, a fresh output directory, and an enrolled certificate and disk budget. The default stock path uses the RC.9 ledger, dual-PQ authorization and V5 execution. The supervised Prague worker is a separate opt-in local candidate. A larger disposable native fee endowment or a finite application allowance requires its own pinned envelope before submission.
- `native_adapter verify-funding-prefix` uses a frozen trace and matching finite certificate interval. `native_adapter verify` independently reconstructs the application using stock V5 from genesis and the exact signed history. Reconcile the last certified seal if interruption occurs between certificate persistence and trace append. The disposable Native producer keeps keys in memory. Its evidence supports keyless restoration and accounting. Resuming signing after producer loss requires an enrolled durable signer and a reconciled submission journal.
- [Resource guard](RESOURCE-GUARD.md) checks time, bytes and inodes after the previous reconciled batch. The normal test suite discovers deterministic regression tests. Run expensive workloads only on explicit local valueless resources with separate budgets and output directories.

The independent arithmetic checks stream ordered Job reads and require the opening, funding and terminal anchors, nine role balances, all five liabilities, conserved mock supply, actual payouts and completion NFT owners. Their input is a verified historical readback. The arithmetic verifies that readback and reports both scope and hashes. Always authenticate blocks or certificates with the lane's fresh stock replay first.

```sh
score=qualification.agijobmanager_transcendence
python -m "$score" normalize workload.json ethereum "$GETH_PUBLIC_DIR" geth-reads --terminal
python -m "$score" audit workload.json geth-reads/evidence.json geth-reads/funded.jsonl \
  --terminal-jobs geth-reads/terminal.jsonl > geth-audit.json
python -m "$score" normalize workload.json native "$NATIVE_READBACK_DIR" native-reads \
  --terminal --native-employer "$VERIFIED_NATIVE_EVM_EMPLOYER"
python -m "$score" audit workload.json native-reads/evidence.json native-reads/funded.jsonl \
  --terminal-jobs native-reads/terminal.jsonl > native-audit.json
python -m "$score" compare native-audit.json geth-audit.json
```

For funded-only evidence omit both terminal arguments. Read the verified opening allowance and balances through `allowance` before enrolling a terminal run. An ERC-20 bond refund restores the account balance. Each subsequent `transferFrom` still spends its cumulative allowance.

## Interpret the evidence

Report signed funding, accepted terminal outcomes, expected refusals, recovery and consensus finality separately. Keep token micro-units, valueless native fees, Ethereum gas and valueless wei in their original units. Numerical superiority requires matched service and security assumptions, equivalent accepted outcomes, and complete cost and latency evidence. Development sealer latency measures local execution and receipt acquisition. The prior Geth and Lighthouse paired-consensus run remains the qualified local consensus reference.

The [employer batching prototype](../agijobmanager_employer_batch/README.md) uses a different on-chain employer identity and is a separate architecture comparison. The [cost audit](../../docs/AGIJOBMANAGER-COST-AUDIT.md) compares reusable evidence indexing against warmed conventional audit methods. Publish only explicit public extracts and verified signed archives. Retain mutable stores, intent journals and disposable keys inside their enrolled local boundaries.

## Français

Cette suite exécute des campagnes comparables sans valeur sur le gestionnaire AGIJobManager v1.20.2. Geth Osaka exécute le contrat d'origine. Le volet SOVEREIGN Ω V5 conserve l'adaptation de constructeur autorisée pour le jeton d'essai. La RC.9 publique demeure la référence native. Conservez l'empreinte SHA-256 du scénario avant le premier envoi. Chaque preuve de financement associe les Jobs distincts au même état certifié. Le parcours terminal vérifie les affectations, les dépôts, les trois votes, les acceptations explicites, les remboursements et les droits associés aux NFT.

Exécutez les commandes ci-dessus dans des répertoires neufs, sur une infrastructure d'essai autorisée, avec les plafonds de ressources enregistrés. Les trois opérations `normalize`, `audit` et `compare` contrôlent les lectures historiques, les soldes des neuf rôles et les cinq passifs après le rejeu cryptographique sur un stockage séparé. Un volet limité au financement conserve tous les engagements ouverts. Un remboursement de caution reconstitue le solde, tandis que l'autorisation ERC-20 doit couvrir toutes les utilisations successives.

Rapportez séparément les obligations financées, les résultats économiques, les refus, la récupération et la finalité de consensus. Une comparaison de supériorité exige des garanties de service comparables et des coûts complets. Les calendriers des campagnes en temps réel, les décisions de mise en service et l'autorisation financière demeurent distincts.
