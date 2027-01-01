# Five frames and the cost of continuity · Cinq trames et le coût de la continuité

[Source 451 · a3dbeb06](https://github.com/MontrealAI/CRYPTOGENESIS/tree/a3dbeb06eaab929cb002daea456b0a0f30c2cf45/research/century_fast/framing) · [TEST · 115/77](https://github.com/MontrealAI/CRYPTOGENESIS/tree/2bac0e0f221dd26d85473151534663a4dba4712e/research/r318_mixed_lab/scale115) · [Independent results / Résultats indépendants](five.json)

**CENTURY · 2027–3026 · Simulated US dollars / Dollars américains simulés**

| Path / Trajectoire | Service months / Mois de service | Months with sales / Mois avec ventes | Security / Sécurité | Net / Résultat net |
|---|---:|---:|---:|---:|
| F0 · Compatible | 11 999 | 6 572 | 61 296 040 956 | 2 491 016 816 071 981 |
| F2 · Monthly / Mensuel | 306 | 306 | 291 370 024 | 26 785 207 113 400 |
| H5 · Batch / Par lots | 11 999 | 6 572 | 68 839 297 148 | 2 491 009 242 015 789 |
| H6 · Single / À l’unité | 11 999 | 6 586 | 41 232 684 088 746 | 2 446 196 662 236 396 |

## English

The four paths share **107 months** across all 146 columns. In December 2035, F2 refuses the oversized signature map. H5 and H6 assume the five-part format can be reused at exactly 115 seats and 77 votes. Each such block reserves 8,454,916 bytes and 618 signature checks, plus payload and buyer checks. H5 allows up to 4,096 instructions per block. H6 allows one. Both gain 1,061 service months over F2 in the first century and 11,693 over the millennium.

**The cost continues after sales stop.** H6 settles 142,900,564 more orders than H5 but collects only US$7,318 more under the fixed buyer budget. It retains 3,847 times as many bytes and nets US$44,812,579,779,393 less. Of H6’s security spending, 59.30% falls after the last sale in November 2575. H5 matches F0’s settlement volume but nets US$7,574,056,192 less. Security is already included in operating costs.

This comparison uses CENTURY’s continuation. The separate MILLENNIUM extension uses different assumptions after 2126. The reported TEST covered one payment under common control. Repetition, rotation, batching and zero additional fixed deployment cost remain assumptions. No native test was rerun here.

## Français

Les quatre trajectoires ont **107 mois** en commun dans les 146 colonnes. En décembre 2035, F2 refuse la table de signatures trop volumineuse. H5 et H6 supposent que le format en cinq trames peut être réutilisé à 115 sièges et 77 voix exactement. Chaque bloc de ce type prévoit 8 454 916 octets et 618 vérifications de signature, en plus des données et des contrôles des acheteurs. H5 permet jusqu’à 4 096 instructions par bloc et H6, une seule. Les deux variantes gagnent 1 061 mois de service par rapport à F2 au premier siècle et 11 693 sur le millénaire.

**Les coûts persistent après la dernière vente.** H6 règle 142 900 564 commandes de plus que H5, mais n’encaisse que 7 318 $ US de plus, le budget des acheteurs étant fixe. H6 conserve 3 847 fois plus d’octets et son résultat net est inférieur de 44 812 579 779 393 $ US. Après la dernière vente de novembre 2575, H6 engage encore 59,30 % de ses dépenses de sécurité. H5 égale le volume de règlements de F0, mais son résultat net est inférieur de 7 574 056 192 $ US. Les coûts d’exploitation comprennent déjà la sécurité.

La comparaison prolonge le modèle CENTURY. L’étude physique de MILLENNIUM applique d’autres hypothèses après 2126. L’essai TEST publié porte sur un paiement sous administration commune. La répétition, la rotation, le regroupement et l’absence de frais fixes supplémentaires de déploiement demeurent hypothétiques. Aucun nouvel essai natif n’a été exécuté ici.

## Reproduction

[Python 3.10+](five.py) · Run beside the framing data with the original CENTURY kit in the sibling living directory. The checker reads 48,000 monthly records using exact integers.  
Exécuter le programme près des données de simulation, avec la trousse initiale de CENTURY dans le répertoire voisin living. Le programme vérifie 48 000 relevés mensuels en arithmétique entière.

~~~sh
python3 -IB five.py | cmp - five.json
~~~

The upstream.sha256 manifest identifies the full upstream edition at [a3dbeb06](https://github.com/MontrealAI/CRYPTOGENESIS/tree/a3dbeb06eaab929cb002daea456b0a0f30c2cf45/research/century_fast/framing). This folder includes the projection, two data sets, readback summary and audit inputs. The separate source includes the original trial receipts. Use the complete kit to compare the packaged subset.

Le manifeste upstream.sha256 identifie l’édition complète en amont. Ce dossier réunit la projection, deux jeux de données, le bilan du rejeu et les éléments de vérification. Les reçus originaux de cet essai se trouvent dans la source citée.

The original CENTURY README is preserved byte for byte as [century-guide.txt](century-guide.txt). The [subset manifest](included.sha256) lists the twelve included upstream files under their local names. This audit is covered separately by the package manifest.

Le guide original de CENTURY est conservé à l’octet près dans [century-guide.txt](century-guide.txt). Le [manifeste local](included.sha256) précise les noms des douze fichiers repris. Le manifeste de l’archive couvre séparément la présente vérification.

~~~sh
sha256sum -c included.sha256
mkdir -p recalc
node run.cjs recalc framed
node run.cjs recalc single
python3 -IB verify.py recalc | cmp - independent.json
~~~
