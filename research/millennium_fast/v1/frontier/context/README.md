# FRONTIER Ω ALPHA · What faster inference can change
# FRONTIER Ω ALPHA · Ce que change un calcul plus rapide

**2026-12-31 · 2026-12-31.1 · English / Français**  
[Evidence / Sources](#sources) · [Reproduction / Vérification](#reproduction) · [Data / Données](benchmark.csv) · [Results / Résultats](checked.json)

## English

**A 55.89% gain in one inference benchmark becomes 426 extra accepted orders in a modeled year. Against a contemporary alternative, that falls to 25.** Neither comparison earns an upgrade to the live model. The calculation below makes the difference between a reported result, a checked record and a transferable capability visible.

### What was measured

We compared every available, closed-division MLPerf Inference data-centre entry for Llama 3.1 8B on platform `1-node-2S-GNR_128C` from Intel and Supermicro in the two specified releases [1–3]. All eight records show two 128-core Xeon 6980P processors, no discrete accelerator, INT8 weights and no power measurement. Each individual performance log reports a valid result. The source tables, logs and arithmetic were checked independently. The hardware tests were performed by submitters.

| Submitter and mode | 6.0 · 2026-04-01 | 6.1 · 2026-09-16 | Change |
|---|---:|---:|---:|
| Intel · Offline | 1,229.56 | 1,916.74 | +55.89% |
| Supermicro · Offline | 1,185.98 | 1,833.97 | +54.64% |
| Intel · Server | 471.541 | 1,139.51 | +141.66% |
| Supermicro · Server | 497.339 | 1,101.19 | +121.42% |

Results in model tokens per second. Offline measures batch throughput. Server adds response constraints. These modes cannot be pooled. The two submissions within each release may share software. Sample-order seeds change between releases. Logs flag sample permutation. Intel Offline ROUGE-1 moves from 38.8062 to 38.6418, so identical quality cannot be assumed. The same processor class does not control the full system configuration. The contemporary alternative is the other submitting vendor in this narrow comparison. No comparison establishes market leadership.

### One explicit transfer assumption

Suppose one quarter of baseline compute time per order serves exactly this sort of batch, with a fixed token count. Leave all other compute unchanged. The remaining requirement in basis points is `ceil(7500 + 2500 × reference throughput / candidate throughput)`. Using the older Intel result gives **9,104**. Using the contemporary Supermicro result gives **9,893**. No transfer gives **10,000**. A quarter and a twelve-month window are sensitivity choices. Actual workload mix, integration costs, repeatability and deployment readiness remain unknown.

These separate tests change only `computeBps` from January through December 2027. They do not reset accumulated assets or balances at expiry. Both use the same hypothetical demand, physical and committee rules. No direct reduction in costs or energy was applied. No token price enters the calculation.

| Difference from unchanged FAST | Older Intel comparator | Contemporary peer |
|---|---:|---:|
| 2027 accepted orders | +426 | +25 |
| 2027 accepted on-chain orders | +338 | +15 |
| 2027 investment, modeled US$ | +1,333,596 | −23,136 |
| 2027 net after operating and capital costs, modeled US$ | +15,077,106 | +742,276 |
| 100 years, cumulative accepted orders | +6,862,491 | +25 |
| 1,000 years, cumulative accepted orders | −30,630,387 | −207 |
| 1,000 years, cumulative net, modeled US$ | +50,964,936,705 | −618,751 |

FAST accepts 9,342 orders in 2027 and settles 7,479 on-chain. Compute binds in five months, plant capacity in six and customer demand in one. A gain can therefore shift the bottleneck. Over longer periods, investment timing, order prices and finite budgets matter. The change of sign under a different comparator makes a lasting financial claim particularly fragile. The displayed net includes both settlement channels, before participant and ecosystem distributions. Actual commercial value was not measured.

A separate **hypothetical** 12% increase in energy required per outcome through 2039 raises 2027 investment by US$1,742,400 without changing accepted volume. The net difference is zero after both 100 and 1,000 years. The timing-only experiment moves conditional AGI to February 2027 and ASI to March 2028. It keeps the FAST pace after the first century. The original accelerated millennium also increased that pace from 100 to 135, so only its first century is reproduced by this control.

### How other evidence should influence a decision

| Primary evidence | Interpretation for this model |
|---|---|
| **Dates.** AI 2027 assumed a superhuman coder in March 2027. With fixed training compute its conditional ASI median was April 2028, with an 80% interval from June 2027 to beyond 2100 [4]. In August 2026 the AI Futures Model authors’ coding automation medians ranged from December 2027 to early 2029. By November they considered a superhuman AI researcher likely in 2027 absent deliberate slowdown [5]. | Different milestones and assumptions. Keep July 2027 AGI and January 2030 ASI as the inherited FAST hypothesis. Compare earlier and slower paths separately. |
| **Research.** METR estimated roughly twice the previous pace on well-defined tasks at one lab in October 2026. The assessors considered 1.3× and 3× plausible. The November TH1.1 + TH2 fit gave 3.61 months per doubling of the 50% success horizon, 95% interval 2.08–4.94 months [6]. | The first range expresses judgment. The second concerns task difficulty measured in human time. Only 3 of 34 newly scored tasks used successful human baselines. The forecasters relied on METR, so their revision is dependent evidence. |
| **Field results.** In an early-2025 randomized study, 16 experienced developers took 19% longer on average with AI access across 246 tasks. The later experiment faced selection bias as adopters declined work without AI [7]. | Preserve both results. Require a current comparison with strong tools, matched tasks, blind acceptance and full review time before changing labor cost. |
| **Inference and invention.** Epoch AI estimated a 47% quarterly fall since 2023 in the price of achieving a given performance level. Google reported a 23% kernel speedup but only 1% shorter training and later reported grid-solver feasibility rising from 14% to over 88% [8–9]. | A benchmark price, a training kernel and candidate grid solutions have different denominators. Recheck on held-out work, including failures and validation costs. None supplies energy or establishes a new client. |
| **Manufacturing and energy.** TSMC shipped 4.476 million 12-inch-equivalent wafers in Q3 2026 versus 4.085 million a year earlier (+9.6%). US-dollar revenue rose 41.2% [10]. In 2025, global generation rose by over 850 TWh. World electricity demand grew about 3%, data-centre demand over 15% [11]. | Require delivered good units, commissioning dates, measured load, cooling, interconnection and contracted supply before changing local capacity. Revenue growth and globally generated electricity cannot establish either. |

A live revision would need direct, independently checked evidence matching the parameter. An accepted invention can lower measured resource use. Additional funded demand needs separate evidence. Realized surplus requires reconciled receipts, costs, obligations and attribution. None of these records establishes a receipt for ALPHA or SOVEREIGN.

## Français

**Un gain de débit de 55,89 % à un essai d’inférence se traduit par 426 commandes acceptées de plus en une année simulée. Le gain tombe à 25 quand on prend pour référence une autre solution de la même période.** Dans les deux cas, les paramètres en vigueur demeurent inchangés. Les données publiées permettent de vérifier le calcul. Il reste à démontrer que ce gain se transpose aux activités d’ALPHA.

### Ce que mesurent les essais

Nous avons retenu toutes les soumissions d’Intel et de Supermicro qui répondent aux critères suivants dans les deux éditions de MLPerf Inference [1–3]. Elles portent sur Llama 3.1 8B, dans la division fermée pour centres de données, avec du matériel offert sur le marché et la plateforme `1-node-2S-GNR_128C`. Chaque configuration compte deux processeurs Xeon 6980P de 128 cœurs, sans accélérateur distinct. Les poids sont en INT8. Aucune mesure de puissance n’accompagne ces résultats. Les huit journaux indiquent un essai valide. Nous avons recoupé les tableaux et les journaux, puis refait les calculs. Les entreprises ont mené les essais sur leur matériel.

| Entreprise et mode | 6.0 · 2026-04-01 | 6.1 · 2026-09-16 | Variation |
|---|---:|---:|---:|
| Intel · traitement par lots | 1 229,56 | 1 916,74 | +55,89 % |
| Supermicro · traitement par lots | 1 185,98 | 1 833,97 | +54,64 % |
| Intel · serveur | 471,541 | 1 139,51 | +141,66 % |
| Supermicro · serveur | 497,339 | 1 101,19 | +121,42 % |

Il s’agit d’unités de texte traitées par seconde. Le mode serveur impose des contraintes de délai de réponse. Il faut donc comparer les résultats d’un même mode. Les entreprises peuvent utiliser des logiciels communs. La graine aléatoire qui détermine l’ordre des échantillons change d’une édition à l’autre. Les journaux signalent une permutation des échantillons. En traitement par lots, la note ROUGE-1 d’Intel passe de 38,8062 à 38,6418. La qualité n’est donc pas nécessairement identique. Les configurations peuvent différer malgré des processeurs semblables. La comparaison se limite à ces deux entreprises.

### Une hypothèse de transfert explicite

Supposons qu’à longueur de texte fixe, le traitement par lots représente le quart du temps de calcul d’une commande. Les autres tâches restent inchangées. Pour obtenir le besoin résiduel en points de base, on arrondit à l’entier supérieur le résultat de `7 500 + 2 500 × débit de référence / débit étudié`. On obtient **9 104** avec l’ancienne configuration d’Intel, **9 893** avec la configuration contemporaine de Supermicro et **10 000** sans transfert. La part de 25 % et la durée de douze mois servent à tester la sensibilité du modèle. La charge de travail réelle, les frais d’intégration, la reproductibilité et les conditions de déploiement restent à établir.

Seul le paramètre `computeBps` change de janvier à décembre 2027. Les actifs et les soldes accumulés subsistent après l’essai. Les règles de demande, les contraintes physiques et les comités restent les mêmes. Aucune baisse directe des coûts ou des besoins en énergie n’est présumée. Le calcul n’attribue aucun prix aux jetons monétaires.

| Écart par rapport au scénario FAST inchangé | Ancienne configuration d’Intel | Solution contemporaine |
|---|---:|---:|
| Commandes acceptées en 2027 | +426 | +25 |
| Commandes acceptées et réglées sur la chaîne en 2027 | +338 | +15 |
| Investissements en 2027, en $ US simulés | +1 333 596 | −23 136 |
| Résultat net après exploitation et investissement en 2027, en $ US simulés | +15 077 106 | +742 276 |
| Cumul des commandes acceptées sur 100 ans | +6 862 491 | +25 |
| Cumul des commandes acceptées sur 1 000 ans | −30 630 387 | −207 |
| Résultat net cumulé sur 1 000 ans, en $ US simulés | +50 964 936 705 | −618 751 |

En 2027, le scénario FAST compte 9 342 commandes acceptées, dont 7 479 réglées sur la chaîne. La capacité de calcul limite la production pendant cinq mois, les installations pendant six et la demande pendant un mois. Le gain peut donc déplacer le goulot d’étranglement. À long terme, le calendrier des investissements, les prix et les budgets limités influencent le résultat. Le signe de l’écart dépend même de la référence choisie. Le résultat net englobe les deux modes de règlement, avant les distributions aux participants et à l’écosystème. Aucune valeur commerciale réelle n’a été mesurée.

Dans un autre essai, une hausse **hypothétique** de 12 % du besoin énergétique par commande jusqu’à la fin de 2039 entraîne un investissement supplémentaire de 1 742 400 $ US en 2027, à volume accepté constant. L’écart net est nul après 100 ans et après 1 000 ans. L’essai qui isole l’effet du calendrier avance l’intelligence artificielle générale à février 2027 et la superintelligence à mars 2028, à titre d’hypothèses. Après le premier siècle, il conserve le rythme de FAST. Le scénario accéléré d’origine portait aussi ce rythme de 100 à 135. La reproduction à l’identique de ce scénario se limite donc ici au premier siècle.

### Comment interpréter les autres observations

| Sources primaires | Portée pour la simulation |
|---|---|
| **Calendrier.** AI 2027 supposait la présence d’un programmeur surhumain en mars 2027. À capacité de calcul d’entraînement constante, la médiane conditionnelle pour la superintelligence se situait en avril 2028. L’intervalle à 80 % allait de juin 2027 à au-delà de 2100 [4]. En août 2026, les médianes des auteurs du modèle AI Futures pour l’automatisation de la programmation allaient de décembre 2027 au début de 2029. En novembre, ils jugeaient probable l’arrivée d’un chercheur surhumain en IA en 2027 en l’absence de ralentissement délibéré [5]. | Ces jalons reposent sur des définitions et des hypothèses différentes. FAST conserve les dates hypothétiques de juillet 2027 et de janvier 2030. Les trajectoires plus rapides et plus lentes sont examinées séparément. |
| **Recherche.** Pour un laboratoire, METR estime qu’en octobre 2026 le progrès sur des tâches bien définies était environ deux fois plus rapide qu’auparavant. Les évaluateurs jugeaient aussi plausibles des facteurs de 1,3 et de 3. En novembre, les séries TH1.1 et TH2 donnaient un doublement de l’horizon de réussite à 50 % tous les 3,61 mois, avec un intervalle de confiance à 95 % de 2,08 à 4,94 mois [6]. | La première fourchette exprime un jugement. La seconde porte sur la difficulté mesurée en temps de travail humain. Pour 3 des 34 nouvelles tâches cotées, les équipes disposaient de résultats humains concluants. La révision des prévisions s’appuie sur METR, ce qui limite l’indépendance des sources. |
| **Travail réel.** Lors d’une étude à répartition aléatoire menée au début de 2025, 16 spécialistes ont pris en moyenne 19 % plus de temps avec l’IA pour un ensemble de 246 tâches. L’étude suivante a subi un biais de sélection lié au refus de travailler sans IA [7]. | Conserver les deux constats. Pour revoir le coût du travail, comparer les meilleurs outils actuels sur des tâches appariées, avec évaluation à l’aveugle et prise en compte de toute la révision. |
| **Inférence et invention.** Epoch AI estime que le prix à performance égale a diminué de 47 % par trimestre depuis 2023. Google rapporte une accélération de 23 % d’un noyau de calcul, qui abrège l’entraînement de 1 %. Pour un problème de réseau électrique, la proportion de solutions réalisables serait passée de 14 % à plus de 88 % [8–9]. | Les unités diffèrent. Refaire les essais sur des tâches inédites, en comptant les échecs et les frais de validation. Ces résultats ne fournissent ni électricité ni nouvelle clientèle. |
| **Fabrication et énergie.** Au troisième trimestre de 2026, TSMC a livré l’équivalent de 4,476 millions de plaquettes de 12 pouces, contre 4,085 millions un an plus tôt (+9,6 %). Son chiffre d’affaires en dollars américains a progressé de 41,2 % [10]. En 2025, la production mondiale d’électricité a crû de plus de 850 TWh. La demande mondiale a augmenté d’environ 3 % et celle des centres de données de plus de 15 % [11]. | Vérifier les unités utilisables livrées, les dates de mise en service, la charge mesurée, le refroidissement, le raccordement et les contrats d’approvisionnement avant de modifier la capacité locale. |

Toute révision des paramètres en vigueur exige des observations directes, vérifiées de façon indépendante et adaptées à la grandeur visée. Une invention validée peut réduire les besoins mesurés. Une hausse de la demande financée exige ses propres preuves. Pour établir le surplus réalisé, il faut rapprocher les encaissements, les coûts, les obligations et les droits des bénéficiaires. Aucune des sources ci-dessous n’établit un encaissement d’ALPHA ou de SOVEREIGN.

## Sources

Public records checked on 2026-12-31 · Sources publiques consultées le 31 décembre 2026. The [ten pinned files](sources.json) include exact retrieval metadata and SHA-256 values for the numerical test. Les [dix fichiers de référence](sources.json) sont identifiés par leur révision et leur empreinte SHA-256.

1. MLCommons · [6.0](https://mlcommons.org/2026/04/mlperf-inference-v6-0-results/) · [6.1](https://mlcommons.org/2026/09/mlperf-inference-v6.1-results/) · [Analysis / Analyse](https://mlcommons.org/2026/09/chairs-mlperf-inference-v6-1/).
2. MLCommons · [6.0 JSON](https://github.com/mlcommons/inference_results_v6.0/blob/4d3916ac9cf474b679cdfcf492d43a0559418ad1/summary_results.json) · [6.1 CSV](https://github.com/mlcommons/inference_results_v6.1/blob/6623c6c8bac460c46a8768ac261bc0889c9c7f13/summary.csv).
3. Intel · [Xeon 6980P, note 1](https://www.intel.com/content/www/us/en/newsroom/news/data-center/intel-software-optimizations-boost-ai-inference-in-mlperf-v6-1.html).
4. AI 2027 · [Takeoff Forecast](https://ai-2027.com/research/takeoff-forecast) · 2025-04.
5. [AI Futures Model](https://www.aifuturesmodel.com/) · [2026-08-16](https://blog.aifutures.org/p/q25-2026-timelines-update-uplift) · [2026-11-10](https://blog.aifutures.org/p/q35-timelines-update-looks-like-the).
6. METR · [2026-10](https://metr.org/anthropic-ai-rd-acceleration-assessment-oct-2026.pdf#page=2) · [2026-11-20, §§ 2 & 3.C.1](https://metr.org/blog/2026-11-20-q4-2026-capability-update/).
7. METR · [2025](https://metr.org/Early_2025_AI_Experienced_OS_Devs_Study-paper.pdf#page=1) · [2026-02-24](https://metr.org/blog/2026-02-24-uplift-update/).
8. Epoch AI · [2026-09-22](https://epoch.ai/publications/the-plunging-price-of-thought).
9. Google DeepMind · [AlphaEvolve, 2025](https://deepmind.google/blog/alphaevolve-a-gemini-powered-coding-agent-for-designing-advanced-algorithms/) · [2026-05-07](https://deepmind.google/blog/alphaevolve-impact/).
10. TSMC · [2026-10-15, p. 4](https://investor.tsmc.com/english/encrypt/files/encrypt_file/qr/phase4_reports/2026-10/6996be551d904f126c5521bd349b85be71cea0d6/3Q26%20Presentation%20%28E%29_WoG.pdf#page=4).
11. IEA / AIE · [Generation / Production](https://www.iea.org/reports/global-energy-review-2026/electricity-supply/) · [Demand / Demande](https://www.iea.org/reports/global-energy-review-2026/electricity-demand) · [Data centres / Centres de données, p. 17](https://www.iea.org/files/3179f7f8-01f6-4dd6-bffa-c9f7b73f1dc9/KeyQuestionsonEnergyandAI.pdf#page=17).

## Reproduction

Run from this directory with Python 3.10+ and a current Node.js release. An empty temporary directory holds the traces. The eight engine paths and the separate peer case cover 108,000 modeled months. The independent Python implementation checks the exported first-century projection, cash flows, token balances, order sequence, energy, materials, first-century production limits, frame vetoes, aggregates and time series. It does not reimplement the policy optimizer.

Depuis ce répertoire, utiliser Python 3.10 ou une version ultérieure et une version récente de Node.js. Les fichiers mensuels sont produits dans un répertoire temporaire vide. Les huit trajectoires du moteur et le scénario comparatif couvrent 108 000 mois simulés. Le programme Python vérifie de façon indépendante la correspondance du premier siècle, les flux de trésorerie, les soldes en jetons, l’ordre des commandes, l’énergie, les matières, les limites de production du premier siècle, les refus liés à la taille des messages, les agrégats et les séries temporelles. Il ne reproduit pas l’optimisation des politiques.

```sh
work=$(mktemp -d)
python3 -IB benchmark.py
node ../engine/run.js --output "$work/results.json" --export "$work"
cmp ../engine/results.json "$work/results.json"
node peer.js "$work"
python3 -IB traces.py "$work" > "$work/checked.json"
cmp checked.json "$work/checked.json"
```

Optional source check · Vérification facultative des sources  
Save the ten raw files listed in [sources.json](sources.json) in one directory with their listed local filenames. Use the raw file bytes, preserving line endings. Enregistrer les dix fichiers bruts indiqués dans [sources.json](sources.json) dans un même répertoire, sous les noms locaux prévus et sans modifier les fins de ligne.

```sh
python3 -IB benchmark.py /path/to/source-files
```
