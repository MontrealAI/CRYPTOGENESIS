# Living Frontier Observatory · Observatoire vivant des avancées
**MILLENNIUM Ω × FAST TAKEOFF Ω · 2026-12-31.1**

[Shared results · Résultats communs](joint/README.md) · [After the last sale · Après la dernière vente](after/README.md) · [Five frames · Cinq trames](framing/README.md) · [Watch history · Historique](history.md) · [Replays · Essais](replays/README.md) · [Benchmarks · Comparaisons](context/README.md) · [Admission](guard/README.md) · [Simulation](engine/README.md) · [Display audit · Vérification de l’affichage](design/columns.json) · [Art · Illustrations](art/inventory.json) · [Reports · Rapports](print/README.md)

## English

Open **Millennium-Live.html** offline. Start at December 2035 in the shared CENTURY panel. The gold veins in the ginkgo each span a decade. Select a year or a month, switch horizons and download the underlying CSV. The page checks its digest. Use a browser supporting Web Crypto and DecompressionStream. The source links and optional watch refresh require internet access.

The 36 shared paths use the unmodified model code, settings and reference hashes from [CENTURY, revision b5eaaa73](https://github.com/MontrealAI/CRYPTOGENESIS/tree/b5eaaa73ae66d8a4be88556f67571d004bcdb1aa/research/century_fast/living). F2 tests a necessary size constraint each month. Seventy-seven signatures put one component 474 bytes over budget. Both channels depend on that component by assumption. The veto is specific to the modeled encoding and policy. July 2027 and January 2030 are conditional dates. The last observed month is December 3026.

**Two additional trials.** After the reports closed, [CENTURY 1.1](https://github.com/MontrealAI/CRYPTOGENESIS/tree/a3dbeb06eaab929cb002daea456b0a0f30c2cf45/research/century_fast/framing) added H5 and H6. Both use the same inputs as F2 through November 2035. One later TEST payment demonstrated a five-frame proof. The scenarios assume that it can be repeated and deployed at no fixed cost. Over a millennium H6 settles 142,900,564 more orders than H5 and nets US$44,812,579,779,393 less. The additional security cost alone is US$41,163,844,791,598. Measured performance and eligibility for operational use remain unresolved.

The physical study retains a separate 17-path comparison. Its later centuries include depreciation, energy, material and archive constraints. Four corresponding first centuries agree across 119 common fields, then the models diverge. Read the 24-page report with that distinction in mind. Pages 1–17 present the original physical study. Pages 18–19 compare it to the shared model. Pages 20–24 follow the evidence. Never add results from separate paths. The same compute coefficient name measures capacity in one engine and workload in the other.

The watch reader proposes observations only. To update the simulation, preserve the old edition, review the original evidence and comparator, verify scope and cost, and publish a new pinned decision and paired replay. A missing or adverse result stays visible. This edition admits zero changes. The lab trials demonstrate what a change could do. Nothing here activates SOV, changes authority or resolves any of the 163 operational holds. W28 remains separate.

## Français

Ouvrez **Millennium-Live.html** hors ligne. Dans le volet commun à CENTURY et à MILLENNIUM, commencez en décembre 2035. Chaque nervure dorée du ginkgo représente une décennie. Choisissez une année ou un mois, changez d’horizon et téléchargez le fichier CSV. La page en vérifie l’empreinte. Le navigateur doit prendre en charge Web Crypto et DecompressionStream. La consultation des sources en ligne et l’actualisation facultative de la veille nécessitent une connexion Internet.

Les 36 trajectoires communes reprennent le code, les paramètres et les empreintes de la révision de CENTURY citée plus haut. F2 vérifie chaque mois une condition nécessaire. À 77 signatures, un seul élément dépasse de 474 octets la taille permise. Par hypothèse, les deux modes de règlement en dépendent. Le refus tient au format et à la règle simulés. Juillet 2027 et janvier 2030 sont des dates hypothétiques. Le dernier mois simulé est décembre 3026.

**Deux essais supplémentaires.** Après la clôture des rapports, CENTURY 1.1 a ajouté H5 et H6. Les deux scénarios concordent avec F2 jusqu’en novembre 2035 inclusivement. Un seul paiement TEST a démontré la livraison d’une preuve en cinq trames. Les essais supposent que l’opération peut être répétée et que le déploiement n’entraîne aucuns frais fixes. En mille ans, H6 règle 142 900 564 commandes de plus que H5. Son résultat net est inférieur de 44 812 579 779 393 $ US. Les coûts de sécurité supplémentaires représentent à eux seuls 41 163 844 791 598 $ US. Le débit et l’admissibilité à une utilisation opérationnelle restent à établir.

L’étude des contraintes physiques compare séparément 17 trajectoires. Elle tient compte de l’usure des équipements, de l’énergie, des matériaux et de la conservation des archives. Pour quatre paires, les 119 champs communs concordent pendant tout le premier siècle. Les trajectoires divergent ensuite. Le rapport présente l’étude initiale aux pages 1 à 17, la comparaison aux pages 18 et 19, puis l’examen des données probantes aux pages 20 à 24. Ne cumulez jamais les résultats de scénarios distincts. Un même nom de paramètre désigne la capacité de calcul dans un moteur et la charge de travail dans l’autre.

Le lecteur des veilles propose des observations. Pour réviser le modèle, conservez l’édition précédente, examinez les sources et les solutions de rechange, vérifiez la portée et les coûts, puis publiez une décision traçable et un nouveau rejeu apparié. Les échecs et les résultats manquants restent visibles. Aucun paramètre n’a changé dans cette édition. Les essais illustrent les effets possibles. Aucune activation du SOV, aucune modification des pouvoirs et aucune levée des 163 réserves opérationnelles. Le dossier W28 reste distinct.

## Reproduction

Extract the four archives to sibling directories **v1**, **frames-kit**, **living-451**, **frontier**. Run inside **frontier**. Node 24, Python 3.12. Work on a copy. The review directory in Git omits large data, fonts and artwork. The complete files are in the archives.

Extrayez les quatre archives dans des dossiers de même niveau nommés **v1**, **frames-kit**, **living-451** et **frontier**. Travaillez dans une copie du dossier **frontier** avec Node 24 et Python 3.12. Les archives contiennent les données volumineuses, les polices et les illustrations omises dans le dossier d’examen sur GitHub.

~~~sh
sha256sum -c SHA256SUMS.txt
ln -s ../living-451 living
python3 -IB framing/derive.py trial.js
cmp trial.js framing/projection.js
python3 -IB framing/verify.py | cmp - framing/independent.json
python3 -IB framing/five.py | cmp - framing/five.json
python3 -IB after/tail.py ../living-451 framing | cmp - after/result.json
python3 -IB history.py
python3 -IB history_test.py
python3 -IB guard/check.py --pin 03187b98d2a3f9a96379714bf71fa1f677d174c5c41950526dd29bcd562caf29 --replay
node --max-old-space-size=700 joint/replay.cjs ../living-451 | cmp - joint/replayed.json
python3 -IB joint/bridge.py ../living-451 ../v1/research/data ../frames-kit --legacy ../frames-kit/century/constrained | cmp - joint/checked.json
node engine/run.js --input engine/live.json --approvals engine/approvals.json --output replay.json --export rebuilt-traces
cmp replay.json engine/results.json
node context/peer.js rebuilt-traces
python3 -IB context/traces.py rebuilt-traces > checked.json
cmp context/checked.json checked.json
python3 -IB design/compose.py ../frames-kit/Millennium-12.html traces temp.html
python3 -IB design/inherit.py ../living-451 temp.html rebuilt.html
cmp rebuilt.html Millennium-Live.html
python3 -IB design/columns.py rebuilt.html ../v1/research/data ../frames-kit traces --out cols.json
cmp design/columns.json cols.json
~~~

For print production, use Python Playwright, Chromium, ImageMagick, ReportLab and PyMuPDF. Set CHROMIUM to the browser executable path. Different print environments affect file hashes.

Pour la mise en pages, installez Playwright pour Python, Chromium, ImageMagick, ReportLab et PyMuPDF. La variable CHROMIUM indique le chemin du navigateur. L’environnement d’impression peut modifier les empreintes.

~~~sh
python3 -B study/build.py
python3 -IB transition/intro.py ../living-451
python3 -IB print/report.py
python3 -IB print/check.py
python3 -IB study/collect.py .
~~~

### Local downloads · Téléchargements locaux

Keep the ZIPs beside the extracted directories. The readers in **frames-kit** and **frontier** (also **frontier-kit**) use the sibling **v1** for the audit, earlier reports, native proof and summary. In the full collection, the standalone reader also works at the top level with flat downloads. The HTML alone supports offline simulation. The files linked as downloads require the collection. With Python Playwright and Chromium installed, run the link check after extraction.

Conservez les archives au même niveau que les dossiers extraits. Les lecteurs dans **frames-kit** et **frontier** (ou **frontier-kit**) trouvent l’audit, les rapports initiaux, la preuve native et le sommaire dans le dossier voisin **v1**. Dans la collection intégrale, le lecteur à la racine utilise les fichiers du même dossier. Le fichier HTML seul permet d’explorer la simulation hors ligne. Les téléchargements exigent les fichiers de la collection. Une fois les dossiers extraits, vérifiez les liens avec Playwright pour Python et Chromium.

~~~sh
python3 -IB design/local.py
~~~
