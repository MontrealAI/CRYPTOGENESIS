# TOKENOGENESIS Ω · Funded choices

31 December 2026 · Research under [#87](https://github.com/MontrealAI/CRYPTOGENESIS/issues/87), coordinated with [#184](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184) and [#188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188). Unsigned isolated research with no change to the network, economic policy, pending contracts, releases or financial authority.

**Reconsider eligible providers before declining new business. Secure unconditional review funding before the first task.** With the inherited minimum-price solver and identical conditions, flexible choice funds 428 periods instead of 352. That is one below an exact hindsight ceiling. A simpler retry rule ties the count, yields higher modeled surplus and costs more. No market sustains all 12 periods. At H37 the 700 TEST history still cannot renew. Added support has costs and does not establish honest effort.

**Pour une nouvelle commande, réexaminer les offres admissibles et financer la révision dès le départ.** La simulation passe de 352 à 428 périodes financées. Avec une connaissance parfaite de l’avenir, le plafond est de 429. Le choix le plus simple atteint lui aussi 428 et dégage un surplus supérieur à un coût plus élevé. Aucun marché ne couvre les 12 périodes. Le renouvellement à H37 reste en attente. Aucun effet financier ni changement constitutionnel.

- Download [the bilingual dashboard](Tokenogenesis-Omega.html) and open it offline. Add #fr for French. The register includes French summaries with detailed evidence in English.
- Read the [executive report](Executive.html), [audit](audit.md), [decision register](register.csv), [frozen comparison](design.md), [price proof](price-certificate.json), [Pareto analysis](pareto.md), [native trials](native.md), [committee analysis](selection.md), [FRONTIER study](frontier.md) and [supplementary terms](terms.md).
- [Supplementary results](terms.json) retain the private-cost auction, resource fees, steady coverage, review continuity, and two-right state model. [Formal binding](review.json) contains only commitments and counts. The confidential material stays outside this directory.

## What changes when the network has to stay available?

[Joint cash test](joint.md) · In 72 comparisons the operating budget is separate from buyer and reviewer cash. Under the illustrative 120-unit opening budget per market, 343 original and 426 minimum-price orders land on paths fully covering all twelve periods of readiness costs. Only two of 384 minimum-price paths need no opening funds at all. A theoretical aggregate balance cannot meet another owner’s shortfall.

[Sealed batch comparison](batch.md) · Under fixed resource costs, sealed truthful reports and a fixed roster, modeled welfare improves from 870 to 1,001. Customer utility falls and 68 of 552 pairs have a profitable joint change. The follow-up rebate increases aggregate customer utility but still leaves 36 customers worse off. The actual chain ordering game remains unmeasured. Both supplementary comparisons are reproduced below. The 32 original research dispositions remain unchanged.

## Reproduce

Set LAB to the absolute path of this research folder and ROOT to a clean CRYPTOGENESIS checkout at e182f87cda44834c68e74d972fd1a9135703f575. A clean review branch carrying only this new folder can also reproduce the economic models. The native evidence runner explicitly checks the original Git commit. Use Python 3.12, Node 24 and the pinned Wasmtime environment from [native.md](native.md). Do not run Python with optimizations that disable assertions.

```sh
set -eu
(cd "$LAB" && sha256sum -c SHA256SUMS)
python3 -B "$LAB/evolve.py" "$ROOT"
python3 -B "$LAB/replay.py" "$ROOT"
# To retain the full data rather than the temporary reproducibility stream
OUT=$(mktemp -d)
node "$LAB/dispatch.cjs" "$ROOT" "$OUT/slates.jsonl" > "$OUT/dispatch.json"
python3 -B "$LAB/check_slates.py" "$OUT/slates.jsonl" > "$OUT/verification.json"
cmp "$OUT/verification.json" "$LAB/verification.json"
```

The primary stream is reconstructed exactly by the first command after OUT is defined. Its SHA-256 is 4111258268db5524ba527dc1706ed7fddb640b9de4da9fe9c1600e5c9dea239c. Verified in the separate checker. The optional private review replay is performed only when independently authorized, with PYTHONPATH pointing to ROOT, using review.py and the approved archive as its sole argument. Native histories are separately retained. All six can also be regenerated locally, yielding fresh identifiers.

The public ledger of tests in regressions.json contains 98 distinct test identifiers that each passed at least once. The first broad run passed 83/86. Three isolated Wasm subprocesses had no dependency in the interpreter environment. The pinned disposable environment reran all three successfully. Of 53 supplementary tests, 52 passed and one required a dedicated browser run. That separate local run passed with Chromium 143 and SOV_ADDRESS_BROWSER=1. It checks address display, QR transfer into a prepared payment and unchanged height zero. It never submits a payment. Native settlement evidence comes from the separate histories. No claim of a complete repository test suite. Use the identifiers in the JSON as unittest targets from ROOT.

The optional HTML checks are dashboard_check.cjs with jsdom 27.4.0, and layout_test.py with Playwright and local headless Chromium. The 1,066 DOM assertions and 28 offline layout/interaction views include English and Canadian French on 390 and 1,280 pixel widths. No public browser, AWS user, financial wallet or production service was used.

## Repeatable discovery and review

1. Compare pinned input hashes in inputs.json to a new checkout using evolve.py. Input drift calls for a new research snapshot. Preserve all raw negative evidence and prior criteria. A clean comparison cannot certify unchanged operation.
2. Choose a concrete claim from register.csv. Before evaluation, freeze its costs, funding horizon, owner consent, controller assumptions, causal alternatives, validation rule and holdout. Keep the incumbent and strongest conventional mechanism. A new holdout after results are seen belongs in a new cohort.
3. Rebuild the experiment in a new research directory. Run replay.py, retain the exact streamed data digest, compare complete efficient frontiers and reproduce affected native effects only on disposable authorized TEST. Keep rejected candidates and counterexamples. Collect ordinary operation, actual independent control and vetted external commercial evidence separately.
4. Apply the research screen in evolve.py using independently established facts. A beneficiary or proposer may not evaluate or independently reproduce its own comparative result. Unknown or shared control means abstention for that claim. The function tests a record schema and 20 negative cases. It cannot authenticate independence or sign an approval.
5. Report evidence for protected review. Any adoption, grandfathering, funding, migration, custody or payment must be considered through applicable existing authority. Nothing in these scripts deploys a policy, appoints reviewers, creates a different monetary history or adds a launch requirement.

W28 **5 PASS / 6 HOLD**. All 163 operational cases **HOLD**. No schedule in this research can confer authority by elapsed time.
