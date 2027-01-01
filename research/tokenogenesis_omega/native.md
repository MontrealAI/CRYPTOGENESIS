# Who finances the reviewer? · Qui finance la révision?

31 December 2026 • [CRYPTOGENESIS e182f87](https://github.com/MontrealAI/CRYPTOGENESIS/tree/e182f87cda44834c68e74d972fd1a9135703f575) • isolated TEST only • study plan in [native-plan.md](native-plan.md)

**Decision.** Preserve an independent reviewer's ability to publish a decision without asking a beneficiary for money. First use the reviewer's own unrestricted fee budget if available. Where a disinterested supporter volunteers funds, a small unconditional advance can cover the exact gap before work starts. An advance can still influence the reviewer through patronage or expectations of future renewals. This is a liquidity comparison. No live money, governance change, reserve, transfer authority or new office is implied. A separate check of real independence and economic participation is unresolved.

## Native evidence

One host produced six different ephemeral 3-of-4 dual-family post-quantum histories with 123 certified blocks altogether. The histories are mutually exclusive tests. Their balances must never be combined. All use the repository's unmodified native execution and certificate verification. Four controller labels do not establish four operators. The keyless reader uses the same repository's validation rules and a separately written accounting check for the five new histories. This establishes reproducibility on this host. No independent organization participated.

**Exact R6.** The existing stress fixture reached H37 and conserved 700 valueless TEST. At H3, three governor signatures, separate capability review and four payee consents supported the experimental cutover. The original 55, recovery 65 and expiry refund 25 remained intact. During H18–37, the four retrievals paid 53, 56, 51 and 47. The sponsor paid 207 plus 24 fees, the reviewer 12 and workers 24, yielding 183 worker receipts net of transaction fees. Those 60 belong to the network inside the same 700. H37 has 205 sponsor and 2 reviewer funds. Repeating the same service needs 231 and 12 respectively. **HOLD** with deficits 26 and 10, even before real labor or other expenses. No later test replenishes this ledger.

**New comparison.** Each fresh ordinary Job history has four sponsor-bound tasks to retrieve different native commission seals. Each subsequent verdict commits the contract and evidence. The reviewer recomputes each retrieval. Retrieval from local storage demonstrates no external availability or verified commercial demand. These are ordinary Jobs, separate from R6 validator compensation. Both advance and co-sign routes use the identical enrolled strict profile, 231 sponsor, 6 per worker, 15 arbiter, 0 collector, and the starting balances below. The helper represents an optional independent account. Its interest, consent and control are scenario assumptions.

| Route | Reviewer / helper at start | Paid Jobs | Blocks | Network fees | Helper debit / signed decisions | Escrow left | Seal file bytes |
|---|---:|---:|---:|---:|---:|---:|---:|
| Reviewer pays | 12 / 12 | 4 | 20 | 60 | 0 / 0 | 0 | 6,634,185 |
| Advance, 10 plus 3 fee | 2 / 13 | 4 | 21 | 63 | 13 / 1 | 0 | 6,964,950 |
| Co-sign verdict fees | 2 / 13 | 4 | 20 | 60 | 12 / 4 | 0 | 6,852,585 |
| Co-sign verdict fees | 2 / 12 | 4 | 20 | 60 | 12 / 4 | 0 | 6,852,585 |
| First co-signature withheld | 2 / 12 | 0 | 5 | 15 | 0 / 0 | 207 | 1,658,292 |

Each completed path paid 207 gross. The matched 2 / 13 comparison reduces helper decisions from four to one with an advance, at the cost of one additional block, three extra internal fees and one more unit of helper liquidity. File sizes count stored JSON seals, excluding genesis, and cannot be read as network traffic or latency. The final row intentionally stops at the first unsigned review. At that observation four commissions and one submission had already consumed 15. Missing support blocked that particular review without another fee. Prior escrow remained outstanding. The producer observed refusal. The signed prefix proves the outstanding balance, not why submission stopped. A different future review or later lawful refund remains possible. There is no claim of permanent loss.

## Exact scope of the improvement

Let r be unrestricted reviewer balance and h the helper balance after other obligations. Four verdicts require 12. The smallest unconditional transfer is x = max(0,12−r). It costs the helper zero if x=0, otherwise x+3. Necessity follows by summing the four charges and requiring an independently funded transfer. Sending exactly x before commissioning suffices for the four fees. The minimum number of decision-specific approvals is ceil(x/3) if only whole 3-unit fees may be sponsored. This is a payment constraint, not an incentive theorem.

[The executable comparison](native_report.py) enumerates r=0…15, gross helper balance 0…18, reserved 0…3, explicit consent yes/no and independent counterparty yes/no. Out of 4,864 combinations the reviewer alone covers 1,216. An optional unconditional advance expands the set to 1,600, **384 additional cases** without dependence on a later verdict co-signature. Allowing conditional sponsorship covers 1,696 in the arithmetic model but gives the payer a later refusal option. These are finite counts with repeated cash situations, not frequencies or market probabilities. No transfer is authorized by the function, including when the answer is COVERED_ONLY. If a single prior obligation reduces h=13 to 12 at r=2, the advance is refused. The calculation concerns reviewer fees only. It must be combined with separate sponsor, arbiter, worker, control, value, rights and dispute-reserve checks. The boundary fixtures intentionally leave some closing accounts empty and cannot establish continuing service.

## Incentives left open

A reviewer who receives an unrestricted advance has no marginal cash reason to perform the work. At a positive effort cost e, reviewing all four instead of retaining the funds requires at least e+12 in other incremental benefit under self-pay or advance. A helper needs benefits at least as large as its own debit relative to abstention. A voluntary donation is a transfer and creates neither measured surplus nor an obligation to continue. Sponsors still decide acceptance. For an illustrative one-period contract with immediate value revealed to the sponsor before acceptance, zero discount, no dispute costs and identical acceptance and eventual refund charges, the difference in sponsor wealth between paying a 53-unit price and recovering that amount is 53. If an observable unearned refusal ends a relationship worth g per subsequent period, the simple repeated-game discipline requires δg/(1−δ) ≥ 53. At g=20, δ ≥ 53/73. A legitimate quality dispute, hidden effort, delay or changing value alters the comparison. This is a hypothetical incentive calculation and establishes no observed behavior.

**Disposition.** PASS for fee arithmetic, accounting and the observed native paths. FAIL for the claim that a co-signature plan alone guarantees independent completion. HOLD for repeat funding, truthful independent review, cost coverage and operational deployment. An unrestricted advance removes the helper's formal transaction veto after funding. It does not eliminate sponsor hold-up, collusion or reviewer dependence. No change to vested contracts or R3.18 was made.

## Source map at the pinned revision

- [Legacy fraction and subsequent collector, ledger.py L1225–1245](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/cryptogenesis/ledger.py#L1225-L1245) and [fee sponsor restrictions L1288–1313](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/cryptogenesis/ledger.py#L1288-L1313).
- [TEST-only compensation consent, enrolled payees and funded terms L38–82](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/cryptogenesis/validator_compensation.py#L38-L82), [R6 L1–49](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/qualification/tokenogenesis/service_round.py#L1-L49) and [cash reviewer L23–111](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/research/service_cash/coverage.py#L23-L111).
- [Opt-in profile L65–68](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/sovereign_compute/native.py#L65-L68), [signed charges L496–516](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/sovereign_compute/native.py#L496-L516) and [institutional separation L626–644](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/sovereign_compute/native.py#L626-L644).
- [Native commission L51–95](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/sovereign_compute/native_jobs.py#L51-L95) and [evidence, dispute, acceptance, settlement and expiry L150–218](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/sovereign_compute/native_jobs.py#L150-L218).
- [Sealing fixture L43–86](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/qualification/wallet_journey.py#L43-L86) and [keyless replay L95–151](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e182f87cda44834c68e74d972fd1a9135703f575/qualification/native_history.py#L95-L151).

## Reproduction

Use a clean Linux x86-64 checkout of the pinned revision, Python 3.12+, OpenSSL 3.5, libsodium and Node 24 for the inherited tests. Set LAB to the absolute folder containing these scripts and PROOFS to the absolute native-public directory of the evidence bundle. Keep the virtual environment and all output outside the checkout. From that checkout run the following commands.

```sh
test "$(git rev-parse HEAD)" = e182f87cda44834c68e74d972fd1a9135703f575 || exit 1
OUT=$(mktemp -d)
python3 -m venv "$OUT/venv"
PY="$OUT/venv/bin/python"
echo "wasmtime==51.0.0 --hash=sha256:cb4a48bae3de3c0ca99a67e05debbe4bfe48bea7f25ac71ee42fb3fd681ef93c" > "$OUT/lock.txt"
"$PY" -m pip install --only-binary=:all: --no-deps --require-hashes -r "$OUT/lock.txt"
"$PY" -B -m unittest research.service_cash.test_coverage tests.test_tokenogenesis_service_round tests.test_tokenogenesis_evolution tests.test_compute_fee_sponsorship
(cd "$PROOFS" && sha256sum -c "$LAB/native-history.sha256")
PYTHONPATH="$PWD" "$PY" -B "$LAB/native_report.py" verify "$PROOFS" > "$OUT/observed.json"
cmp "$LAB/native.json" "$OUT/observed.json"
PYTHONPATH="$PWD" "$PY" -B "$LAB/native_report.py" run "$OUT/new-histories" > "$OUT/fresh.json"
```

The first inherited test run passed 13 of 14 checks. An isolated Wasm deployment subprocess could not see the dependency installed only through PYTHONPATH. Installing the identical hash-checked wheel into a disposable virtual environment resolved the error. All 14 passed on rerun with process isolation intact. Two separate keyless readbacks matched the recorded economic JSON byte for byte.

Fresh runs generate new identities, chain IDs, signatures, roots and pins. Compare economic results across newly generated histories. Their bytes will differ. The final command works without a retained proof archive. The historical verification commands require the separately retained proof files and their public checksum list.

## Conclusion en français québécois

Les six historiques d’essai totalisent 123 blocs certifiés sur un même ordinateur. Le scénario R6 conserve les 700 TEST. À la hauteur 37, il manque toujours 26 TEST au commanditaire et 10 à la personne chargée de la révision. Aucune nouvelle commande n’est autorisée.

Dans les essais distincts, une avance sans condition de 10 TEST coûte 13 TEST à la personne qui l’offre, frais compris. Elle remplace quatre signatures liées aux décisions par une seule autorisation préalable. Les quatre travaux sont payés, mais les frais du réseau passent de 60 à 63 TEST. Avec seulement 12 TEST disponibles, la prise en charge des frais au cas par cas fonctionne si les quatre signatures sont fournies. Lorsque la première est refusée, les 207 TEST restent en dépôt au moment du constat. Ces essais confirment les mouvements de fonds et les limites de la formule. L’indépendance réelle, la qualité du travail et la viabilité financière restent à démontrer.
