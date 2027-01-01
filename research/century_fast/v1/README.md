# CENTURY Ω × FAST TAKEOFF Ω · 1.0

**[English report](Century-Fast-EN.pdf) · [Rapport en français](Century-Fast-FR.pdf) · [Standalone reader / Lecteur autonome](Century-Fast.html) · [Audit](Audit-EN-FR.md)**

Open the HTML in a current browser. Choose a scenario, adjust the month and compare it with the gold primary path when it is selected. The dashed line always shows the reference. All calculations and art are local. External citations open only on request. Keep the reports next to the reader. The package link points to the outer ZIP when present, which cannot contain itself. The JSON settings, raw monthly results and case-level deltas are in [data](data/) and [lineage](lineage/).

Ouvrez le fichier HTML dans un navigateur récent. Choisissez Français, puis un scénario et un mois. Le trait doré correspond à la sélection et le trait pointillé à la référence. Les calculs et les illustrations sont locaux. Les sources externes ne s’ouvrent que sur demande. Conservez les rapports près du lecteur. Le lien ZIP vise l’archive externe, qui ne peut se contenir elle-même. Les paramètres, les séries mensuelles et les écarts se trouvent dans les dossiers data et lineage.

## Reproduce · Reproduire

Use Node 24 and Python 3.12 with assertions enabled. Commands below use no network. Verify before rebuilding in a working copy. Windows users should preserve LF and all binary bytes. Native replay is separate and documented in [native/README.md](native/README.md). The optional historical experiments require the source archives identified there.

Utilisez Node 24 et Python 3.12 avec les assertions activées. Vérifiez les empreintes avant de reconstruire les résultats dans une copie de travail. Conservez les sauts de ligne LF et les octets binaires. Les commandes suivantes fonctionnent hors ligne. Le rejeu natif suit une procédure distincte. Les anciens historiques exigent leurs archives d’origine.

```sh
sha256sum -c SHA256SUMS.txt
node build.js
node contest.js
python3 -B constitution/reconcile.py
python3 -IB games/audit.py
python3 -IB games/paths.py
(cd lineage && python3 -B replay.py && python3 -B rebuild.py && python3 -B check_coupling.py && python3 -B check_extension.py)
sha256sum -c SHA256SUMS.txt
```

[model.js](model.js) exports run(options), cases, base and csv. Example for the post hoc comparison / Exemple pour l’analyse exploratoire

```sh
node -e 'const m=require("./model");process.stdout.write(m.csv(m.run({reinvest:100,batch:512})))' > joint.csv
```

## Reading the ledger · Lecture du registre

- t runs from 0 through 1199. January 2127 closes pending refunds in [boundary.csv](lineage/boundary.csv). No extra sales month. / Le début de 2127 clôt les remboursements sans ajouter de ventes.
- All money is hypothetical integer USD except fields ending in Atoms, award (atoms) and legacy cents explicitly identified. Ratios are fractions. Read large integers as text or arbitrary precision. / Les montants sont des dollars US entiers simulés, sauf les champs Atoms, les primes award en unités atomiques et les anciens montants en cents. Les ratios sont des fractions. Conservez tous les chiffres.
- One ID per attempt in [first,last]. Place accepted on-chain first, then disputed on-chain through admitted, then accepted outside, then other disputes. last < first means none. No failed proposal is a new debt. / Un identifiant par tentative. Ordre des plages : résultats sur chaîne acceptés puis contestés, ensuite résultats externes acceptés puis contestés. Une borne finale inférieure au début désigne une plage vide.
- offered counts economically feasible orders before network admission. want and submitted count proposed instructions and transactions. operations are paired only in the net case. backlog is a one-month priority request subject to renewed demand. latency is a stylized service index, never measured seconds. stored and traffic are projected bytes. / Les offres précèdent l’admission. Les demandes en attente conservent une priorité conditionnelle pendant un mois. La latence est un indice simulé. Le stockage et le trafic sont des estimations en octets.
- Each new month settles the previous refund, commissions funded projects, checks authority and service, reserves cash, prices orders, pays fulfilled contracts, allocates net claims, purchases the next projects and updates trust and controllers. / Chaque mois rembourse les litiges antérieurs, met les projets en service, contrôle les pouvoirs et le service, réserve les fonds, règle les engagements, répartit le résultat, investit et actualise la confiance et le nombre de contrôleurs.
- Inherited [FAST evidence and arithmetic](lineage/README.md), [decision games](games/Audit.md), [restoration vectors](constitution/scope.json), [signed samples](native/README.md), [art inventory](art/Provenance.md). / Les preuves, les jeux, les cas de rétablissement, les essais signés et la provenance sont séparés.

Public research only. Valueless TEST. The 163 formal HOLDs remain unchanged. No changes to historical experiments, release, token, office, Constitution or operational authority.

Recherche publique uniquement. TEST sans valeur. Les 163 cas demeurent en attente. Aucun changement aux expériences antérieures, aux versions publiées, à la monnaie, aux charges, à la Constitution ou aux pouvoirs opérationnels.
