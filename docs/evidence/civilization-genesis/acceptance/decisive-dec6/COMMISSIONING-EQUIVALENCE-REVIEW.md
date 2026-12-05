# Operational commissioning change review / Révision de la mise en service

Vincent Boucher authorized the development team on December 5, 2026, to design and validate a prospective, risk-based replacement for the 72-hour stress and 30-day sustained-operation prelaunch requirements. The owner retained the December 6 Montréal delivery target, essential safety and economic safeguards, contractually required elapsed time and separate real-value authority. This records the owner’s direction. Acceptance of a specific replacement still requires independently reviewed evidence and the authorized decision for the exact deployment.

**Current decision · BLOCKED.** Initial test evidence exists for several failure mechanisms. There is no verified start on an enrolled production topology, no independent acceptance of equivalence and no approved replacement for either requirement. The separate 24-hour procedure is archived.

## What to freeze and measure

Before any campaign used for acceptance, retain the exact source, tree, installed package, chain, checkpoint, enrolled topology, workload, evidence procedure and criteria through the existing approval and observer channels. Use the declared production budgets and service requirements when setting thresholds. Record the reference data and the rationale for considering each alternative at least as strong. Treat the two legacy requirements separately and retain any uncovered element.

| Risk mechanism | Candidate procedure | Evidence required for equivalence |
| --- | --- | --- |
| Quorum and recovery | Repeat controlled loss of allowed peers, process restarts and restoration under representative load on enrolled failure domains. | Certify the accepted work and independently replay the exact checkpoints, loss intervals and recovery boundaries. Preserve safety when quorum is absent. |
| Saturation and growth | Drive the frozen workload through increasing state, concurrent Jobs and peaks while measuring accepted, deferred and refused work. | Use tail finality latency, CPU, memory, disk, network, supply and restart behavior under the agreed budgets. Preserve outliers and failed attempts. |
| Interrupted cold restore | Interrupt archival writes at publication boundaries and restore each required profile into a fresh observer. | Confirm the last committed checkpoint survived, prove ancestry and state after recovery, and record loss bounds, elapsed restoration and temporary storage. |
| Backup and retention | Exercise data growth, the actual timer, retention, volume capacity, archive transfer and restore from the independent copy. | Observe scheduler and storage behavior on the enrolled site. Bind all kept and discarded intervals to the criterion. |
| Clock and credential lifecycle | Test renewal, expiry, clock correction and service restart under selected operating conditions. | Distinguish controlled transitions from physical observations. Verify certified time and signer identity, and retain genuine contractual deadlines. |
| Dependency lifecycle | Qualify exact dependency changes and rehearsed version recovery with stock fallback and interrupted changes. | Bind actual installed hashes and establish repeatable recovery and service continuity for the qualified versions. |
| Operator continuity | Obtain actual observation of the enrolled service, incident response, independent checkpoint retention and handover. | An independent observer signs the observed interval, gaps and limitations. Use only intervals actually observed. |

Load repetition, deterministic replay and controlled lifecycle tests can add failure coverage quickly. They cannot attest to operation through an unobserved physical interval. If residual failure mechanisms need longer observation, the reviewers must retain them as prelaunch requirements or explicitly accept bounded exposure and continuing monitoring. Any such decision records the actual interval, stop conditions, rollback readiness and follow-up ownership. Financial and contractual authority remains governed by the existing separate procedures.

## Executable evidence verification

The [reviewer verifier patch](operations-equivalence.patch) adds a read-only `qualification.operations_equivalence` command to the exact #70 checkout from which it was tested. It requires an independently retained plan fingerprint and separately supplied source, tree, topology, history and reviewer-policy pins. It replays the pinned history and verifies role signatures and all four evidence commitments. It checks that each recorded decision uses its frozen method, bounds and a measurement interval strictly after the freeze and completed before the endorsement. The operations continuity case demands observed-live evidence. The verifier establishes consistency of the signed evidence. Reviewer eligibility, independence, accuracy of the measurements and the actual equivalence decision must be established by the applicable commissioning authorities.

```sh
git apply operations-equivalence.patch
python -m unittest -v tests.test_operations_equivalence tests.test_production_profile_dossier
python -m qualification.operations_equivalence --request review.json --trust independently-held-pins.json
```

The test signatures are local fixtures. The recovery and ceremony receipts in this directory support specific procedures in the table and keep their reported scope. They do not represent a result on the prospective enrolled profile. The next acceptance action is to freeze the real deployment and measurement criteria through [operator enrollment](https://github.com/MontrealAI/CRYPTOGENESIS/issues/13) and obtain an exact independent decision through [review enrollment](https://github.com/MontrealAI/CRYPTOGENESIS/issues/69).

## Français

Le 5 décembre 2026, Vincent Boucher a autorisé l’équipe à concevoir et valider une procédure prospective fondée sur les risques qui pourrait remplacer les exigences d’essai de charge de 72 heures et d’exploitation soutenue de 30 jours avant la mise en service. La cible demeure le 6 décembre, heure de Montréal. Les garanties essentielles, le temps réellement exigé par les contrats et l’autorisation distincte à valeur réelle sont maintenus. L’application de la nouvelle procédure dépend de preuves techniques examinées de façon indépendante et d’une décision autorisée portant sur le déploiement exact.

**Décision actuelle · BLOCKED.** Certains mécanismes ont été éprouvés en laboratoire. Le début de l’observation sur le réseau inscrit et l’acceptation indépendante de l’équivalence restent à établir. L’essai distinct de 24 heures est archivé.

Avant toute campagne utilisée pour l’acceptation, figer la révision, l’arbre, le paquet installé, la chaîne, le point de contrôle, la topologie inscrite, la charge et les critères de mesure. Évaluer séparément les deux exigences initiales. Vérifier le quorum et la reprise sous charge, la saturation et la croissance, la restauration à froid interrompue, les sauvegardes et leur conservation, les cycles de renouvellement des identifiants et de l’heure, la continuité des dépendances et la continuité des équipes d’exploitation. Conserver les échecs, les lacunes observées et les limites du profil. Les mesures de durée se limitent aux intervalles réellement observés.

Le [correctif du vérificateur](operations-equivalence.patch) rejoue l’historique du point de contrôle, vérifie les signatures des rôles et lit les preuves dont les empreintes sont signées. La vérification exige le plan et les paramètres de confiance conservés séparément. Le rapport doit respecter la méthode, les seuils et l’intervalle prédéfinis. Les signatures des essais sont des données locales. Pour décider de l’équivalence, faire inscrire le [site et son observateur](https://github.com/MontrealAI/CRYPTOGENESIS/issues/13) puis obtenir la décision des [examinateurs indépendants](https://github.com/MontrealAI/CRYPTOGENESIS/issues/69) sur la campagne exacte. Toute poursuite d’observation après la mise en service demeure soumise à l’acceptation explicite des risques ainsi qu’à des critères d’arrêt et à une reprise vérifiée.
