# TOKENOGENESIS Ω · Governed compensation evolution

[Français](#évolution-gouvernée-de-la-rémunération) · [Implementation mandate](https://github.com/MontrealAI/CRYPTOGENESIS/issues/87)

R3 qualifies a prospective change on a fresh isolated TEST chain. The incumbent distributes a genesis-selected portion of fees equally among enrolled seats, with a rotating remainder. The successor assigns prospective fees to the existing collector. Validator services under the successor are purchased using prepaid native Jobs. The escrow belongs to the funded contract and only resolves through its recorded terms.

## Authority and conservation

The opt-in genesis identifies both the legacy program and its separate capability reviewer. Activation binds the exact parent, state root, next height, predecessor and successor descriptors, and the original evolution constitution. Three governors, the enrolled reviewer, and every existing validator payee sign the authorized change. The consent message addresses the chain and full proposed transition, including the evidence and code pins. An open legacy fractional fee balance prevents activation. Ordinary validation and signing continue on the incumbent until a valid certificate commits the transition. Legacy genesis profiles keep their existing fee logic.

The successor uses the existing strict Compute and Job state machines. A named sponsor signs and funds each commission. Its worker must be an enrolled validator payee at commission. The Job commits the exact successor descriptor, sponsor and funded terms. Submitted evidence, reviewer or arbiter verdict and sponsor acceptance bind the specified Job. Existing ownership, validators, governors, fees already earned, and active Job terms survive the activation. The unsigned research simulation retains its 480 versus 484 credit funding refusal.

## Executable receipt

| Observation | Qualification fixture |
|---|---|
| Native activation | Height 3, four payee consents, three governor approvals and one separately keyed domain review |
| Economic execution | 17 certified blocks, 700 TEST conserved, 145 TEST peak prepaid escrow |
| Obligations | The original contract paid 55 TEST. The successor bought a reproduced checkpoint restore for 65 TEST. An expired successor Job returned 25 TEST. |
| Evidence adjudication | The worker submitted an exact recovery commitment. A scripted rejection was disputed and the arbiter approved the independently repeated checkpoint restore. The sponsor accepted before settlement. |
| Interruption | A missing seal prevented publication of a partial keyless store. The complete history restored and the producer continued after the disputed checkpoint. |
| Refusals | Unpaid fee carry, early enrollment, missing or wrong consent, insufficient quorum, wrong reviewer, stale authorization, rollback, altered terms, unenrolled worker, early refund and duplicate settlement. |
| Mixed-version boundary | Exact RC.12 source refuses the new genesis profile. The R3 binary retains the legacy fee rules for genesis configurations without the opt-in. |

The demonstration uses separate ephemeral keys on one fixture host. The Job reviewer and arbiter decisions are scripted, service assessment happens outside the ledger, and the consumed object is a verified checkpoint recovery. Real operator budgets, independent administrative domains, incentive robustness, production commissioning and financial acceptance remain open.

## Read and reproduce

Use the attested workflow artifact for the pinned source, wheel, exact activation envelope, certified archive and independent restore receipts. With Python 3.12 or later, OpenSSL 3.5 or later, and the artifact's hash-pinned Wasmtime dependency installed, the following installed command restores the full archive against the supplied pin.

```sh
python -I -m qualification.tokenogenesis.evolution_native verify native \
  --pin receipts/trusted-pin.json --restore ./recovered-test-history
```

[R1 baseline](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47607369882) · [R2 evidence](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47609577847) · [R3 qualification](https://github.com/MontrealAI/CRYPTOGENESIS/actions/workflows/tokenogenesis-evolution.yml)

## Évolution gouvernée de la rémunération

Sur une chaîne TEST isolée, quatre bénéficiaires consentent au passage prospectif du partage des frais à des contrats de service préfinancés. Trois gouverneurs et un examinateur distinct approuvent le changement lié au point de contrôle exact. Les frais acquis, la propriété, les obligations déjà financées et le solde monétaire sont préservés.

La démonstration certifie 17 blocs et conserve 700 TEST. Le contrat antérieur paie 55 TEST. Le nouveau service de restauration paie 65 TEST et un contrat expiré rembourse 25 TEST. La reprise sans clés reproduit le point de contrôle, y compris après l’interruption du flux d’archives. Il s’agit d’un exercice de qualification sans valeur financière. Les coûts réels, l’indépendance administrative et l’exploitation sur le site restent à établir.
