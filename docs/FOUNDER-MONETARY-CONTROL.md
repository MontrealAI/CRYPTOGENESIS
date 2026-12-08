# SOVEREIGN Ω monetary constitution and Founder Authority

**Status: proposed constitutional terms and executable native TEST qualification.** The code in this change admits only the sustained `TEST` denomination and this specific rehearsal profile. Independent production review and protected adoption are outstanding.

## Proposed monetary terms

| Allocation | Share | Units | Atoms | Control |
| --- | ---: | ---: | ---: | --- |
| FRONTIER reserve | 50.00% | 500,000,000 | 500000000000000000 | Productive capital under institutional custody |
| Network security | 20.00% | 200,000,000 | 200000000000000000 | Finite security funding under institutional custody |
| Ecosystem | 15.00% | 150,000,000 | 150000000000000000 | Programme capital under institutional custody |
| Treasury | 9.78% | 97,800,000 | 97800000000000000 | Institutional obligations and continuity |
| Founder | 5.22% | 52,200,000 | 52200000000000000 | Dedicated personally controlled custody |
| **Total** | **100%** | **1,000,000,000** | **1000000000000000000** | **9 decimals, zero issuance after Genesis** |

The proposed native asset is SOV, with one canonical monetary history. Native supply constrains simultaneous balances and funded liabilities. The same units can settle repeatedly. Economic turnover and valuation require separate measurements.

Vincent Boucher holds the proposed permanent Founder Authority independently of his personal SOV, his operational role and his devices. Institutional discretion falls under that Authority by default. A valid veto binds the actual execution mechanism and ordinary governance cannot reverse it. Constitutional amendments touching the Authority require separately authenticated, explicit Founder consent to the exact change. Recovery restores legitimate control, and succession requires the separately established Founder designation and applicable independent constitutional and legal acceptance. Finalized transfers and binding obligations remain effective. Ordinary deterministic execution continues under adopted policies during Founder unavailability.

## What the native TEST profile enforces

| Class | Scope | Execution boundary |
| --- | --- | --- |
| A | Ordinary transfers, their configured fees and personal custody operations | The existing signed native ledger rules apply |
| B | Payments by any of the four reserves, plus validator payee changes | Previously certified exact Founder approval, current governor quorum and applicable separate custody or payee proof |
| C | Founder credential renewal and admitted governor and validator policy or roster changes | Previously certified exact Founder approval, current governor quorum and new credential proof |
| Unenrolled | Compute, reserve commissions, external commitments, cross-domain settlement, adoption of new profiles and other capabilities outside the TEST taxonomy | Refused by profile admission or at the transaction boundary |

The ledger commits the action, disclosure digest, expiry, proposing account and Founder generation in the proposal ID. A signed decision targets that ID under the current Authority. A block must certify an approval before a later block can execute it. Within a candidate, transactions use their ledger order. If a veto precedes a disbursement, the disbursement is refused. A veto submitted after certified execution cannot change the transaction. Expiry is inclusive at execution height. Key renewal invalidates earlier approvals and preserves vetoes.

The obligation digest is shared by all four reserves. Altering its amount, reserve or disclosure cannot displace a recorded veto or duplicate a settled obligation. A different action or obligation needs new explicit approval. Reviewers must reconcile each obligation digest with the authentic external agreement and check for the same business obligation represented by different documents. The ledger cannot infer the legal equivalence of two documents.

Disbursement moves exact atoms in one native transition. TEST caps measure cumulative gross disbursements. Approvals reserve no funds and create no off-ledger obligation. The ledger rechecks balance, remaining cap and recipient policy during execution. Founder, proposer, custody, governance, validator and fee roles use distinct enrolled keys where applicable. Key separation can be verified in software. Organizational independence and custody require separate evidence.

This rehearsal has 128 decision slots and a maximum review period of 10,000 blocks. Production requires scalable authenticated decision storage and preservation of permanent vetoes through migrations. The rehearsal supports explicit credential renewal for the same Authority. Loss recovery, Founder-designated succession, institutional custody transitions and protected production upgrades require separate qualified paths. The TEST profile does not claim third-family custody qualification beyond its dual-family native certificate route.

## Operator workflow

1. Authenticate the TEST genesis commitment and the retained tip through the separate observation channel. Use the exact public replay archive with that pair.
2. Read the allocation, authority generation, budget and decision readback. Add `--decision-key` to inspect the exact proposal.
3. Use `cryptogenesis.custody prepare --kind founder_propose` with the enrolled proposer and a payload containing `kind`, `payload`, `evidence` and `review_until`. Certify the signed proposal before preparing a Founder decision.
4. Use `cryptogenesis.custody prepare --kind founder_decide` with the enrolled Authority and the `decision_key`, exact `proposal_id` and `decision`. Choices are `approve`, `veto`, `defer` and `withdraw_veto`. Review the disclosure against its digest before offline signing. The existing `inspect`, `sign` and `combine` commands bind each family signature to the reviewed request. Keep key material in the signing environment.
5. After certified approval, use `cryptogenesis.governance prepare` with `institutional_disbursement` and the exact `institution`, `recipient`, integer atom `amount` and `obligation`. Collect the governor quorum and the designated custody proof through the existing detached signing workflow. After execution, reconcile the transaction digest, allocation balances and supply against the independently pinned history.

```sh
python -m cryptogenesis.custody founder-status \
  --archive "$ARCHIVE" --expected-chain-id "$CHAIN_ID" --expected-tip "$TIP"
python -m unittest -v tests.test_founder_control
```

The signing packages require independently retained context. Certification establishes the order of on-chain events. For a production action that creates an external binding obligation, counterparties and operators must establish an enforceable commitment boundary, authenticated delivery and reconciliation. The [BIS principles for financial market infrastructures](https://www.bis.org/committees/cpmi/pfmi/overview) provide a reference for precise finality. Counsel must review the actual allocation ownership, terms and contemplated distribution. The [CSA notice on offerings of tokens](https://lautorite.qc.ca/fileadmin/lautorite/reglementation/valeurs-mobilieres/0-avis-acvm-staff/2018/2018juin11-46-308-avis-acvm-en.pdf) is a starting point for relevant Canadian analysis.

For production adoption, independently qualify the exact production software and all economic entry points, enroll actual personal and institutional custody, and obtain the remaining governance, financial, legal and operational acceptance. The Founder then reviews two exact and separate protected decisions, **Adopt the monetary constitution** and **Authorize native SOV Genesis**. Commission and independently witness the first certified production block only after those authorizations and the applicable independent conditions are met.

## Constitution monétaire proposée et Autorité fondatrice

**Statut.** Proposition constitutionnelle et qualification exécutable sur le réseau natif TEST, sans valeur. L'adoption et l'acceptation indépendante de la configuration de production restent à effectuer.

La proposition fixe l'offre initiale à **1 000 000 000 SOV**, soit **1 000 000 000 000 000 000 atomes** avec neuf décimales et aucune émission après la genèse. Les affectations proposées sont de 500 000 000 SOV pour FRONTIER, 200 000 000 pour la sécurité, 150 000 000 pour l'écosystème, 97 800 000 pour la trésorerie et 52 200 000 pour le compte personnel du Fondateur.

Vincent Boucher exerce l'Autorité fondatrice proposée indépendamment de son portefeuille personnel et de ses fonctions opérationnelles. Les décisions institutionnelles discrétionnaires demeurent soumises à cette autorité. La modification de celle-ci exige son consentement explicite et authentifié à l'amendement précis. Les décisions déjà définitives et les obligations valablement contractées subsistent. En cas d'indisponibilité, les opérations déterministes se poursuivent selon les règles adoptées, tandis que les décisions nécessitant l'Autorité restent en attente. La succession exige une désignation expresse du Fondateur et la validation indépendante applicable.

Sur TEST, les transferts ordinaires et la distribution des frais suivent les règles natives. Un décaissement institutionnel exige une approbation du Fondateur certifiée dans un bloc antérieur, le quorum des gouverneurs et la signature de la garde désignée. Le registre vérifie le solde, le plafond cumulé et l'obligation. Un veto valide empêche l'exécution et demeure effectif après un renouvellement des clés. Une approbation provenant de l'ancienne génération des clés devient caduque. Les étiquettes du portefeuille personnel, du compte d'autorité et des quatre réserves renvoient à des politiques cryptographiques distinctes dans les essais.

### Parcours de vérification et de décision

1. Obtenez les identifiants de genèse et de tête par un canal indépendant. Vérifiez l'archive avec `cryptogenesis.custody founder-status`, puis consultez la décision exacte avec `--decision-key`.
2. Préparez et faites certifier une proposition avec `founder_propose`. Vérifiez la divulgation complète, son empreinte, le montant, le bénéficiaire, l'obligation et l'échéance.
3. Préparez la décision avec `founder_decide`. Les options sont `approve` (approuver), `veto` (opposer un veto), `defer` (reporter) et `withdraw_veto` (retirer le veto). Signez la demande exacte hors ligne. Le retrait d'un veto remet la décision en attente.
4. Après certification de l'approbation, préparez le décaissement `institutional_disbursement` avec le quorum et la preuve de garde prévus. Vérifiez le résultat, les soldes, les plafonds et la conservation de l'offre dans l'historique certifié.

Le périmètre d'essai comprend 128 décisions et des périodes d'examen d'au plus 10 000 blocs. La récupération en cas de perte complète, la succession, les transitions de garde institutionnelle et la qualification des extensions de production restent à établir. Avant la mise en service, présentez séparément **Adopter la constitution monétaire** et **Autoriser la genèse du SOV natif**, après vérification indépendante du dossier exact et des autorités habilitées.
