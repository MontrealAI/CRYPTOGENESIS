# TOKENOGENESIS Ω · Productive construction

[Français](#construction-productive-en-français) · [Issue #87](https://github.com/MontrealAI/CRYPTOGENESIS/issues/87) · [Qualification runs](https://github.com/MontrealAI/CRYPTOGENESIS/actions/workflows/tokenogenesis-productive.yml)

This increment tests whether a group can fund a shared capability before the bills come due. It preserves the full cash schedule, participation assumptions, rights restrictions, downside and comparator for each selected plan. The work is isolated from release qualification and site commissioning.

## Results

| Evidence | Result |
|---|---|
| *Invent the Economy*, sections 5.1–5.5 | The four-buyer example yields an expected USD 120,000, a gain of USD 300,000 on success, a loss of USD 600,000 on failure and USD 900,000 in required prefunding. |
| Strong conventional comparator | Exhaustive conventional procurement evaluated the same 60 plans and selected the same one. It also tied both viable plans in the seven new synthetic cases. |
| Strict routing-price threshold | The base venture breaks even at USD 37,500 per delivery. At USD 40,000, expected contribution is negative USD 8,000. |
| Funding before receipts | With USD 700,000 opening cash, batch delivery is short by USD 200,000. With earned invoices settled before the next delivery, required cash falls to USD 675,000. |
| Heterogeneous cohort | One plan across 124 alternatives uses USD 391,000 of working cash and yields expected USD 32,310 after modeled preparation, finance, delivery, support and dispute costs. Shared-use restrictions, an expensive dispute and a buyer declining each remove eligibility in separate controls. |
| Protected surplus, section 6.1 | A second project needs USD 450,000 at the higher setup cost, beyond the USD 300,000 earned cash above the protected reserve. A supplied lower setup cost makes prefunding exactly USD 300,000 and raises exact modeled joint expectation to USD 288,000. |
| Reference sensitivity and arithmetic | 2,240 exact cases, with 540 passing and 1,700 rejected. Five SMT checks independently reproduce the threshold, cash timing, restricted-deposit and reserve identities. |

All dollar amounts are modeled in USD. Buyer consent, licenses, success probabilities, payment timing and reuse costs are supplied assumptions. The complete-path model counts only declared costs and outcomes. A buyer’s deposit stays in restricted cash until its invoice is earned or the deposit is returned. Staged terms count an invoice only after delivery costs and the designated support provision are funded. Accepted paths remain solvent across every declared outcome. The research search evaluates up to eight ordered buyers and 16 explicit outcomes with exact integer amounts and 10,000 probability units.

The financier receives the full route and registration evidence in the machine report: the opening conditions, every outcome branch, cash per prefix and terminal contribution, specified risk limit, exact conventional choices, and reasons for ineligibility. The funding challenge moves the decision from abstain to modeled viability only when the alternative invoice terms are stipulated. The report preserves five abstentions, the conventional ties, and the distinction between a useful modeled plan and any measured advantage in constructing or learning from successors. This exercise follows Vincent Boucher’s *Invent the Economy* for the original reference and draws on *Learning to Build* and *Surf the Exponential: The Missing Move* for matched alternatives and material challenge accounting. Related established work includes Bagnoli and Lipman on participation-dependent provision and Tabarrok on assurance contracts. [Bagnoli and Lipman](https://doi.org/10.2307/2297502) · [Tabarrok](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=4682)

## Certified TEST Job execution

The fixture uses the existing strict valueless Compute and sponsor-bound ordinary Job profiles. It creates a fresh 240 TEST genesis with four fixture validator identities and quorum three. Distinct signed payer, worker, reviewer and arbiter identities exercise the actual Job state machine. The fixture binds its requested evidence to the construction freeze and the heterogeneous case digest. The reviewing decisions are scripted and the native ledger verifies role signatures and evidence commitments.

At peak, 110 TEST sat in prepaid Job escrow. One Job expired and returned 45 TEST. The other proceeded through rejection, dispute, adjudication and sponsor acceptance, then paid the worker 65 TEST once. The sponsor retired both terminal records. All 13 blocks conserve exactly 240 TEST including 39 TEST in native fees. Seven refused attempts preserve the certified state. A separate keyless verification process restores the archive to the independently supplied trusted pin and checks the state root, balances and terminal Job commitment. These certificates come from one isolated test process. Independent site administration, live validator compensation and governed policy migration remain separate work.

## Run it

Download the `tokenogenesis-productive-r2` artifact from a successful research run. It contains the exact source ID, application wheel, pinned Wasmtime wheel for Linux x86-64, bilingual Foundry, model, native archive and recovery receipts. Use `foundry-en.html` or `foundry-fr.html` offline. The interactive calculator exposes the original four-buyer assumptions. The installed CLI accepts complete heterogeneous case documents with the schema shown in [productive-cases.json](../qualification/tokenogenesis/productive-cases.json).

From the artifact directory, set `REVISION` to the successful run’s full source commit. Verify `SHA256SUMS` against the enrolled workflow and then all files against the manifest. [Research workflow](https://github.com/MontrealAI/CRYPTOGENESIS/actions/workflows/tokenogenesis-productive.yml)

```sh
gh attestation verify SHA256SUMS --repo MontrealAI/CRYPTOGENESIS \
  --signer-workflow MontrealAI/CRYPTOGENESIS/.github/workflows/tokenogenesis-productive.yml \
  --source-ref refs/heads/research/tokenogenesis-productive-r2 --source-digest "$REVISION" \
  --deny-self-hosted-runners
sha256sum -c SHA256SUMS
python3.14 -m venv ~/.venvs/sovereign-productivity-r2
. ~/.venvs/sovereign-productivity-r2/bin/activate
python -m pip install --no-index --no-deps --require-hashes --find-links wheels -r wasmtime-lock.txt
python -m pip install --no-index --no-deps wheels/cryptogenesis_omega-*.whl
sovereign-tokenogenesis-construct report --freeze receipts/freeze.json
python -I -m qualification.tokenogenesis.productive_native verify native \
  --pin receipts/trusted-pin.json --restore ./recovered-test-history
```

The native replay uses OpenSSL 3.5 or newer with ML-DSA and SLH-DSA support. Provide an absent destination path for a fresh keyless restore. The simulator and offline Foundry have no cryptographic runtime dependency.

## Construction productive en français

Cette expérience détermine si des acheteurs peuvent financer la construction commune d’une capacité et payer chaque obligation à son échéance. Le scénario de référence donne une contribution attendue de 120 000 USD, avec un besoin de financement initial de 900 000 USD. Si les clients règlent chaque facture acquise avant la livraison suivante, le besoin baisse à 675 000 USD dans le scénario étudié. Les dépôts sous séquestre ne servent jamais de trésorerie de construction. L’optimiseur conventionnel trouve les mêmes plans et les mêmes refus.

Ouvrez `foundry-fr.html` dans l’archive pour modifier les hypothèses du cas à quatre acheteurs, comparer les modes de facturation et exporter les preuves. `sovereign-tokenogenesis-construct evaluate projet.json` accepte des conditions propres à chaque acheteur, des issues partielles et des coûts de soutien ou de litige. La procédure d’installation et de restauration ci-dessus utilise la roue Linux vérifiée.

La chaîne de démonstration certifie 13 blocs. Elle paie 65 TEST une seule fois, rembourse 45 TEST à l’échéance et retire les deux contrats de service de l’ensemble actif. La restauration sans clés retrouve les 240 TEST. Les décisions de revue sont scénarisées. Les hypothèses d’acceptation réelle des clients, de déploiement sur le site et de politique financière restent à vérifier.
