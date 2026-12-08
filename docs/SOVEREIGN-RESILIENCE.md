# SOVEREIGN RESILIENCE Ω

The resilience register extends the [existing dependency inventory](sovereign-continuity-dependencies.json) and the [authenticated continuity reader](SOVEREIGN-OPERATIONAL-CONTROL.md). It contains 12 business-impact services, 9 material risk records and 14 synthetic scenarios. It binds the dependency inventory by its domain-separated commitment. The published proposal is TEST planning. Responsible roles, recovery targets, model topology and funding assumptions require acceptance before use as production policy.

## Review the register

Retain the following TEST register commitment independently of the source serving the JSON. The reviewer should confirm the source revision and review changes to the register before retaining a successor commitment.

```text
38fc15f3cd49508ec37bbd846d0564f001700ffd0a2c23a13bc40b5d3009e701b19caf7cf474f3b912333623b048095c:a216f96895cea3906e4ca6d41ad249bd8f313bb84ddbbdf5adca67d80863ea636844e4a373ef8a8892cdbcf15530b816
```

With that value in `REGISTER_PIN`, run the deterministic model from the repository:

```sh
python -m qualification.resilience \
  --register docs/sovereign-resilience-register.json \
  --dependencies docs/sovereign-continuity-dependencies.json \
  --pin "$REGISTER_PIN"
```

After restoring the public control journal and checking the retained control floor, add resilience to its offline readback:

```sh
python -m qualification.operational_sync --bootstrap continuity.recovery \
  --pin "$CONTROL_PIN" --journal restored.jsonl --floor "$RETAINED_HEAD" \
  status --resilience-register docs/sovereign-resilience-register.json \
  --continuity-dependencies docs/sovereign-continuity-dependencies.json \
  --resilience-pin "$REGISTER_PIN" --format html --lang en > resilience-en.html
```

Use `--lang fr` for French and omit `--format html` for JSON. The tool verifies the historical journal before displaying it. A successful verification supplies a control head and task result. Live service health, backup freshness, available recovery infrastructure, current custody, funding, incidents and residual-risk acceptance require independently obtained evidence. The report leaves their values unknown. The optional assessment adds no signing, publication, payment, activation or remediation action.

Use the same register in GENESIS CONTROL review for founding evidence, the protected Founder Control review for authority and spending disposition, and the continuity journal readback for TEST operation. The two protected reviews retain their existing authorization paths. The interactive integration in this candidate is the Continuity Control readback.

## Interpreting the model

Each modeled role can depend on multiple failure domains. Losing either of two domains that share a role removes it once. A shared domain can remove multiple roles. A surviving capacity below the service minimum or a withheld trust assumption suspends the affected modeled function. The dependency order propagates that result to downstream functions. Loss of Founder access holds protected decisions and institutional disbursement. It leaves native finality and existing obligations in their own validity scope. AI inference has no modeled dependency path to native finality.

The existing dependency inventory also enumerates longer-term governance, replacement and provenance relationships. The register's immediate operating dependencies determine the outage cascade. Neither the example placement nor its role labels establish separate operators, providers, connectivity or custody.

The cash model deducts protected principal and immediate CAD liabilities before counting full months of coverage at the assumed recurring net draw. It uses integer CAD cents and takes no native SOV price, token balance or future speculative appreciation as input. A null runway means the modeled recurring income covers the modeled costs and immediate cash is sufficient. Actual commitments, liquidity, operating costs, settlement currencies, collection timing and wind-down costs require independent reconciliation. The illustrative budget threshold holds new commitments when coverage is too low and gives no authority to spend reserves.

## Operational modes and incident handoff

These transition criteria are review inputs for the existing operators, validator roster, custody authorities and Founder. The model computes immediate normal, degraded and safely suspended outcomes. Recovering and restored require operational evidence and authorized decisions.

| Mode | Entry evidence and authority | Continuing action |
| --- | --- | --- |
| Normal | Enrolled operator verifies current scope, quorum, dependencies and capacity against the retained floor. | Run authorized routine work and preserve observations. |
| Degraded | Enrolled operator confirms reduced capacity with intact safety assumptions and approved minimum capacity. | Record the disruption, switch only to preapproved alternates and notify responsible roles. |
| Safely suspended | The applicable protocol or enrolled operator determines that quorum, trust, custody or exact authority is missing. | Preserve the last authenticated state, outstanding liabilities and evidence. Hold only affected operations. |
| Recovering | An enrolled incident owner and relevant role holders approve the recovery scope, fence any old signing identity and authenticate the restore inputs. | Restore cleanly, verify the retained floor, reconstruct obligations and obtain independent readback. |
| Restored | Independent observer reproduces the relevant records. The authorized role holder accepts the recovery and any required Founder decision is in force. | Resume qualified operations, confirm the first certified progression and retain the before-and-after evidence. |

When an alert fires, record observation time, services affected, suspected common causes and the evidence reference. Escalate immediately to the incident owner and enrolled observer when control of funds, signer exclusivity, independent verification or safety assumptions are in doubt. Notify the relevant constitutional authority and custodian for protected matters. Record decisions, exact signatory scope, accepted stakeholder notices and verification inputs in the existing incident and acceptance records. For actual recovery record elapsed time, lost or replayed data, pending settlements, liabilities, external costs and deviations from targets. Retain failed attempts and unresolved findings. The incident owner assigns corrective actions and the authorized risk owner reassesses residual risk after significant changes. Use the [bilingual disaster-recovery runbooks](worldwide/DISASTER-RECOVERY-EN.md) and [the existing continuity scope](SOVEREIGN-CONTINUITY.md).

## Acceptance references

| Reference | Application here | Independent acceptance evidence |
| --- | --- | --- |
| [ISO 31000:2018](https://www.iso.org/standard/31000) | Material risks, shared causes, owners, uncertainty, residual risk and acceptance authority. | Review the scope against actual dependencies and approve residual risk. |
| [ISO 22301:2019](https://www.iso.org/standard/75106.html) and [NIST SP 800-34 Rev. 1](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final) | Business impact, tolerated disruption, recovery priorities, RTO, RPO and clean-restoration exercises. NIST's federal guide is a technical reference. | Verify all proposed tolerances and actual recorded recovery and minimum operating capacity. |
| [ISO/IEC 27001:2022](https://www.iso.org/standard/27001) | Scope information-security controls for keys, software, evidence retention and supplier succession. | Approve a scoped applicability statement, evaluate selected controls and obtain independent review. |
| [NIST CSF 2.0](https://doi.org/10.6028/NIST.CSWP.29) and [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) | Governance and prevention, observation, incident response, recovery and lessons. | Externally observed, end-to-end traces from detection to verified restoration and assigned improvement. |
| [CPMI–IOSCO PFMI](https://www.bis.org/committees/cpmi/pfmi/overview) and [cyber resilience guidance](https://www.bis.org/publications/guidance-cyber-resilience-financial-market-infrastructures) | Benchmark for applicable governance, risk, settlement finality, business risk, custody and operations. Principle 17 refers to resumption of critical IT within two hours and end-of-day settlement in its applicable FMI context. | Establish entity, jurisdiction and market-function applicability, then review recovery, liquidity, custody and obligations against the applicable requirements. |

These are engineering mappings. Applicability determinations, accepted conformity findings and any regulatory status must come from the enrolled authorities and independent reviewers.

## Genesis and continuous assurance

Keep immutable RC.13 and the frozen founding source pinned. Use an independently qualified successor when production Founder Authority or monetary governance requires source changes. Preserve the five proposed allocation balances, one billion SOV opening supply at nine decimals, protected veto and enforceable finalized obligations in the exact candidate's review. Keep scale-dependent expansion and prolonged civilization-scale scenarios in the already governed follow-on programme.

Record hardware and custody enrollment, administrative separation, operator succession, monitoring and rollback measurements in the existing acceptance register using authenticated evidence on the exact candidate. Independently exercise restoration and continuity after each material topology, authority, custody or build change, and on a schedule approved by the accountable operators and authorities. Until separate production dispositions are authenticated, treat the pinned register and readback as TEST evidence and keep native SOV financial activation withheld.

## Français

Le registre rassemble l’analyse d’impact, les risques, les critères de reprise et les scénarios de crise TEST. L’empreinte conservée séparément lie ce registre à l’inventaire existant des dépendances. Le lecteur affiche l’historique certifié du journal restauré. Les vérifications de santé, de garde, de financement et de relève exigent des preuves indépendantes et actuelles. Les scénarios ne supposent aucune appréciation de SOV. Ils réservent le capital protégé avant de calculer la durée de couverture des dépenses.

L’exploitant inscrit observe, confirme la capacité minimale et conserve les preuves. En cas de perte de quorum ou de confiance, suspendez les opérations touchées et conservez les obligations certifiées. Le responsable de l’incident coordonne la relève. Le rôle habilité valide le rétablissement à partir d’une restauration propre et d’un contrôle indépendant. Toute nouvelle décision protégée reste en attente si l’autorité du Fondateur ne peut être établie. La validation de production et l’activation financière restent soumises aux approbations protégées prévues.
