# GENESIS CONTROL Ω · Operating qualification

**R3.18 · Unsigned proposal · Experimental TEST only**  
[Français](README.fr.md) · [Browser and quickstart](control/README.md) · [Ledger and receipts](engine/README.md) · [Decision prerequisites](engine/PREREQUISITES.md) · [NODE and WALLET](installation/README.md)

Start with the decision, the people it affects and the original evidence. Use the same offline view to examine a proposed action, compare roles or look up an outcome. A draft records a preference. Only an authenticated history can show a certified effect. Hold a missing or disputed response and look up its original reference before taking any further action.

This extends the private review mode introduced in [#434](https://github.com/MontrealAI/CRYPTOGENESIS/pull/434). Do not commit protected inputs, private builds, observations or receipts. No hosted service, deployment, transaction submission or change to existing chains is involved. A role choice in the interface cannot authenticate a person.

## Public checks

From the repository root with Python 3.12, pip and Node 24, use these offline tests. The public build omits the review and evidence.

```sh
LAB=research/operational_sovereignty
BOX="$(mktemp -d)"
node --test "$LAB"/engine/*.test.cjs
python3 -B -m unittest discover -s tests -p 'test_operating_*.py'
python3 -B -m unittest discover -s tests -p test_operational_sovereignty.py
python3 -IB "$LAB/installation/test_install_test.py"
python3 -IB "$LAB/control/build.py" "$BOX/control.html"
```

## Independent review

- The two pinned RC9 packages are inputs. Rebuild the experimental derivative locally. Neither public kit includes the new extension. Check the independent origin and finality pins before replay. The derivative refuses unsupported legacy mandate replacements. No financial release equivalence is asserted.
- The native TEST transition and browser consult the same rule module. The verifier derives the context again at execution. A budget alone permits no debit. An existing assent covers only its matching component. Check the outstanding principal and available fee allowance separately after every installment.
- For a workload comparison use the same four services and aggregate budget on three isolated origins. Count setup, authorizations, renewal, applications and all signers. The full lifecycle exercise separately covers loss and recovery. Count people, time, assistance and any adverse outcomes independently before choosing a method.
- Keep [#431](https://github.com/MontrealAI/CRYPTOGENESIS/pull/431), [#432](https://github.com/MontrealAI/CRYPTOGENESIS/pull/432), [#433](https://github.com/MontrealAI/CRYPTOGENESIS/pull/433) and [the earlier study](../operational_continuity/README.md) with their own sources, origins and scopes. None resolves a successor case by inheritance.

For the following private checks set MANIFEST to the verified four-source manifest, FIELD to the review fieldwork directory and INVENTORY to an independent working copy in the format checked by selection.py. Only the first command creates fresh, throwaway TEST actors. Retain the pins separately for later verification.

```sh
export PYTHONPATH="$PWD"
M=research.operational_sovereignty
python3 -BP -m "$M.compare_methods" "$BOX/matched" "$MANIFEST" --generate
python3 -BP -m "$M.compare_methods" "$BOX/matched" "$MANIFEST"
python3 -IB "$LAB/observations.py" "$FIELD"
python3 -IB "$LAB/selection.py" "$FIELD/Founding-selection-review.json" "$INVENTORY"
```

A successful check cannot supply independent people, custody, physical trials, notice or operating authority. Keep engineering acceptance, protected publication, Charter adoption, constitutional adoption, Financial Genesis authorization, commissioning and public opening separate.

### Additional isolated exercises

The [protective hold](engine/HOLDS.md) attaches to one effect and reservation. Test filing, independent protection, recovery, hearing and appeal separately. The control is read-only and cannot file a real challenge. Delayed status or disposition escalates the trial and cannot release money.

From the same private shell, use the next checks for all four reserves plus the separate owner, and for voluntary termination under exact and recurring authority. The last command verifies an authenticated checkpoint. Obtain the original reference through a separate channel before using it as an anchor.

```sh
python3 -BP -m "$M.allocation_checks" "$BOX/policies" "$MANIFEST" --generate
python3 -BP -m "$M.termination" "$BOX/termination" "$MANIFEST" --generate
python3 -BP -m "$M.termination" "$BOX/termination" "$MANIFEST" --checkpoints "$CHECKPOINTS"
```

## Complete the R3.18 review

[Opening and continuity exercises](engine/CONTINUITY.md) · [Payment dispute review](engine/HOLDS.md) · [Decision prerequisites](engine/PREREQUISITES.md)

Preserve [#436](https://github.com/MontrealAI/CRYPTOGENESIS/pull/436), [#435](https://github.com/MontrealAI/CRYPTOGENESIS/pull/435) and every older record under its tested version and original history. An R3.18 run needs its own binding and results. The installer checks the protected inputs locally, including the 163 inherited cases and bilingual workflow inventory. A successful comparison does not establish an accepted release.

The workload reader separates the interface from the approval method, retains the first attempt, counts eligible assignments that nobody attempts and reports costs by unit and period. Use opaque references. Keep the source records private. An unobserved value is unknown. A zero denominator has no ratio.

### When an independent review cannot proceed

Use [the existing continuity exercise](engine/CONTINUITY.md#review) and the same task in GENESIS CONTROL. Check the actual roster, the reason capacity is missing, and the independently verified result. A refusal by an eligible reviewer stays a refusal. Do not start a seat change to obtain a different answer. Complete a pending decision only with valid current approvals. The operating reader records no votes or petitions.

Keep evidence for the intended TEST origin separate from alternatives and prior versions. Compare each denial and its effect on balances, rights and pending business. A demonstration with synthetic evidence under one administrator cannot establish independent control, replacement of a provider or field acceptance.

### Check the seat count and the vote separately

After ordinary alternates have been applied, use the whole roster and the unchanged applicable threshold. Subtract only proven permanent vacancies from that roster. Fill exactly the remaining structural deficit when the exception applies and the required approvals survive. A temporary absence or recusal affects who can act. A disagreement records a choice. None increases the number of replacements.

For example, two permanent vacancies on four seats with three votes required allow one replacement. If a remaining incumbent is absent, only two can act after that repair. When the incumbent returns, three may be able to act. Count the actual fresh votes and check the other requirements before any decision. The preview neither votes nor certifies. Earlier #436 previews could have proposed two replacements here. Keep those results under their original versions.

### Reuse an observation

Run `python3 observations.py --events /path/to/redacted.json` locally on an optional view or service export from the existing recorder. The reader reports visibility separately from service outcomes. It counts identical event replays once, retains unstarted assignments, preserves a failed first attempt, and keeps time, contacts and costs distinct. Missing coverage leaves total effort unknown. The result is unverified and cannot grant authority. Never publish the underlying records.

The original `R318-service-v1` format has one disposition per assignment. For exports recording each retry separately, use `R318-service-v2` with the same fields. Each attempt has at most one outcome. First attempts remain visible. A timely or late completion closes the assignment once. Otherwise the most recent start determines its current disposition. An unfinished retry has no disposition. Replayed event IDs must match exactly.
