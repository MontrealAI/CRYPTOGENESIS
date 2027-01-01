# FRONTIER Ω ALPHA · Two tests of transfer | Deux essais de transposition

**2026-12-31 · WATCH · No automatic economic gain | Aucun gain économique automatique**

[Public Atlas](https://montrealai.github.io/AGI-Alpha-Invention-Flywheel-Lab/frontier-omega-alpha/index.html) · [Reference snapshot](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/blob/cda2056fb948b9a0917577593b343310579344ad/publication/frontier-watch-refs.json) · [Public exclusions](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/blob/ee2d08580578eef0b6042d8393e8376df99952f6/publication/frontier-public-holds.json)

## A · Executed | Exécution locale

[Ruan & Sun, Eq. 7](https://arxiv.org/html/2612.47064v1) · [Hunt, order 9, Eq. 4.41, p. 350](https://kennisbank-waterbouw.tudelft.nl/DesignCodes/rockmanual/chapter%204.pdf#page=50) · [Fenton–McKee & Guo, Eqs. 2–3](https://johndfenton.com/Papers/Dispersion-Relation.pdf)

**53 248** distinct inputs / entrées distinctes · Number inside relative tolerance / Nombre de résultats dans la tolérance relative

| Method / Méthode | 1 % | 0.01 % / 0,01 % | 1 ppm |
|---|---:|---:|---:|
| Eq. 7 | 53 248 | 14 668 | 3 374 |
| Fenton–McKee | 45 905 | 25 547 | 11 136 |
| Guo | 53 248 | 30 509 | 18 275 |
| Hunt 9 | 53 248 | 53 248 | 35 752 |
| Eq. 7 + 1 Newton | 53 248 | 53 248 | 33 164 |
| Eq. 7 + 2 Newton | 53 248 | 53 248 | 53 248 |
| Hunt 9 + 1 Newton | 53 248 | 53 248 | 53 248 |
| Newton, adaptive / adaptatif | 53 248 | 53 248 | 53 248 |
| Newton, 40 steps / itérations | 53 248 | 53 248 | 53 248 |
| Cubic table / Table cubique | 53 248 | 53 248 | 53 248 |

### English

**Choice depends on accuracy.** For y = kh and x = ω²h/g, solve y tanh(y) = x. Since tanh(y)/y tends to one at zero, y/√x must tend to one. The coefficients printed in Eq. 7 give 3.187601/1.7774181² = 1.00898511. The approximation has the correct scaling but misses the leading coefficient. All inputs pass at 1%. Hunt passes every case at 0.01%. At one part per million, either one Newton refinement of Hunt or two of Eq. 7 suffice here. These observations concern one scalar kernel. The paper's corpus, shader costs, PSNR and search agent were outside this replay.

**Construction.** We also built an ordinary cubic Hermite interpolant of y/√x over [0,9], with y=x beyond 9. Search doubled the cell count from eight until the maximum relative error on 8,192 development midpoints fell to one ppm. At 32 cells the error reached 1.0401 ppm. At 64 cells it passed. The 256 retained binary32 coefficients use 1,024 bytes before serialization. Their maximum test error was 0.2082 ppm. Existing methods also passed. This result supports retaining a small numerical asset for further testing without attributing novelty or sales to it.

**Evidence.** JavaScript rounds elementary operations with Math.fround, including the outputs of V8 math calls. References use 75 binary64 bisections. Tests use 32,768 logarithmic inputs from 10⁻⁶ to 100, 16,384 evenly spaced inputs inside (0,12) and 4,096 additional shallow cases from 10⁻¹² to below 10⁻⁶. Five collisions after rounding were advanced by one binary32 value, recorded in results.json. These exploratory grids are deterministic and distinct from the construction and selection points. They provide no statistical or continuum guarantee. Python independently rechecked Eq. 7, Hunt 9 and the saved table against Newton roots on every point and checked 30 worst-case references with 60-digit decimal arithmetic.

**Costs.** On one shared Linux x64 VM, 11 shuffled rounds of 32,768 logarithmic inputs after three warmups gave median wall times of 115.7 ns per call for the table and 279.2 ns for the fastest other method passing one ppm, Eq. 7 with two refinements. The table won 8/11 rounds. Differences ranged from −320 to +1,290 ns in its favour. At those medians the 92.96 ms search would recover its time after 568,331 calls, or loading retained JSON from memory after 396 calls. These are conditional calculations. The separate thread clock returned 15 zero durations and is unusable. Timings exclude external storage, service integration, ongoing qualification, and commercial costs. No robust speed or economic multiplier follows.

### Français québécois

**La précision guide le choix.** Pour y = kh et x = ω²h/g, on résout y tanh(y) = x. Comme tanh(y)/y tend vers un à l’origine, y/√x doit aussi tendre vers un. Les coefficients publiés à l’équation 7 donnent 3,187601/1,7774181² = 1,00898511. L’ordre de grandeur est juste, mais le coefficient dominant est inexact. Tous les cas satisfont la tolérance de 1 %. Hunt les réussit tous à 0,01 %. Pour une partie par million, une itération de Newton après Hunt ou deux après l’équation 7 suffisent ici. L’essai porte sur une seule fonction scalaire. Il ne reproduit ni le corpus, ni le coût des programmes graphiques, ni le rapport signal sur bruit de crête, ni l’agent de recherche de l’article.

**Construction.** Nous avons aussi produit une interpolation cubique d’Hermite de y/√x sur [0,9], avec y=x au-delà de 9. À partir de huit intervalles, la recherche a doublé leur nombre jusqu’à respecter une tolérance maximale de 1 ppm sur 8 192 points médians de développement. Avec 32 intervalles, l’erreur atteint 1,0401 ppm. Avec 64, la table satisfait le critère. Ses 256 coefficients en simple précision occupent 1 024 octets avant sérialisation. L’erreur maximale à l’essai atteint 0,2082 ppm. Des méthodes existantes réussissent également. La table mérite des essais supplémentaires. Ce résultat n’établit aucune nouveauté ni aucune vente.

**Vérification.** JavaScript arrondit les opérations élémentaires en simple précision avec Math.fround, y compris les résultats des fonctions mathématiques de V8. La référence repose sur 75 itérations de dichotomie en double précision. L’essai couvre 32 768 points répartis selon une échelle logarithmique de 10⁻⁶ à 100, 16 384 points équidistants dans (0,12) et 4 096 cas additionnels en eau peu profonde de 10⁻¹² à moins de 10⁻⁶. Cinq doublons dus à l’arrondi ont été décalés d’une valeur représentable et consignés dans results.json. Ces grilles déterministes excluent les points de construction et de sélection. Elles n’offrent aucune garantie statistique ni aucune borne sur le domaine continu. En Python, une seconde mise en œuvre a vérifié l’équation 7, Hunt 9 et la table sur chaque point par la méthode de Newton. Elle a contrôlé 30 références aux erreurs maximales en arithmétique décimale à 60 chiffres.

**Coûts.** Sur une machine virtuelle Linux x64 partagée, après trois passages de mise en train, 11 essais en ordre aléatoire de 32 768 entrées logarithmiques ont donné des durées médianes de 115,7 ns par appel pour la table et de 279,2 ns pour l’autre méthode admissible la plus rapide, l’équation 7 suivie de deux itérations. La table l’emporte 8 fois sur 11. Son avantage varie de −320 à +1 290 ns. Selon ces médianes, il faudrait 568 331 appels pour amortir les 92,96 ms de recherche, ou 396 pour amortir le chargement du JSON déjà en mémoire. L’horloge distincte du fil d’exécution a donné 15 durées nulles, ce qui invalide cette seconde série. Les temps excluent le stockage externe, l’intégration, la qualification continue et les coûts commerciaux. Aucune accélération robuste ni aucun gain économique n’en découle.

## B · Published evidence only | Résultats publiés seulement

[Zhou et al., ELSA, Fig. 9, p. 10](https://arxiv.org/pdf/2612.28558v1#page=10) · [arXiv record / Notice](https://arxiv.org/abs/2612.28558v1)

**EN** · The four normalized training step times reported for BigBird and Block Diffusion are 0.63, 0.76 (16 GPUs, 256K) and 0.51, 0.79 (32 GPUs, 512K). Taking the slowest value plus half a rounding unit gives r = 0.795, a conditional input. If share f of initial execution time is eligible and overhead o consumes 1% of that initial total, speed factor = 1/(1−f(1−r)+o). Break-even requires f > 4.878%. A 1% share yields 0.9921×, a 10% share 1.0106×. The paper's GPU results were not rerun locally. The ratio describes training steps, with no demonstrated application to inference, accepted work or income. The economically credited gain is zero.

**FR** · Les quatre durées normalisées d’une étape d’entraînement rapportées pour BigBird et Block Diffusion sont de 0,63 et 0,76 (16 processeurs graphiques, 256 K), puis de 0,51 et 0,79 (32 processeurs graphiques, 512 K). On retient la plus longue durée majorée d’une demi-unité d’arrondi, soit r = 0,795. Si la part admissible du temps initial est f et que le surcoût o représente 1 % du total initial, le facteur d’accélération vaut 1/(1−f(1−r)+o). Un gain exige f > 4,878 %. Une part de 1 % donne 0,9921× et une part de 10 % donne 1,0106×. Nous n’avons pas reproduit les essais sur processeurs graphiques. Le résultat vise l’entraînement. Aucune transposition à l’inférence, au travail accepté ou au revenu n’est démontrée. Le gain économique retenu est nul.

## Replay | Reproduction

Node.js 24.24.0 · Python 3.12.16 · No external dependencies / Aucune dépendance externe

```sh
sha256sum -c SHA256SUMS.txt
node --max-old-space-size=64 probe.cjs | diff - results.json
python3 verify.py | diff - independent.json
node --max-old-space-size=64 probe.cjs --timing
node --max-old-space-size=64 probe.cjs --timing --thread
```

Timings vary. The source receipt pins both WATCH records and the exclusion check at retrieval. No third-party code was run.  
Les durées varient. Le relevé des sources fixe les deux références sous surveillance et le contrôle des exclusions à la date de récupération. Aucun code provenant des articles n’a été exécuté.
