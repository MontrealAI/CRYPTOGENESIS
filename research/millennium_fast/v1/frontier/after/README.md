# Who pays after the last sale? · Qui paie après la dernière vente?

**31 December 2026 · 31 décembre 2026**  
[Question 458 · Qualification 03](https://github.com/MontrealAI/CRYPTOGENESIS/tree/ed5b53cc465a068c7e140b0d266c65024683f859/research/tokenogenesis_omega/qualification03) · [CENTURY F0 / F2](https://github.com/MontrealAI/CRYPTOGENESIS/tree/b5eaaa73ae66d8a4be88556f67571d004bcdb1aa/research/century_fast/living) · [H5 / H6](https://github.com/MontrealAI/CRYPTOGENESIS/tree/a3dbeb06eaab929cb002daea456b0a0f30c2cf45/research/century_fast/framing) · [Results / Résultats](result.json)

## English

**Each path retains enough modeled operating cash to cover all recorded costs through December 3026. F2 still delivers no service in its last 30 months.** The comparison takes ALPHA’s closing cash after the final accepted order, expenses, earned shares and investment. It then counts all subsequent outlays. No later sale, collection or transaction fee occurs.

All amounts are simulated US dollars. The final column counts security once and includes unsuccessful work. Later capital spending is zero. The change in net is the negative of total outlays.

| Path | Last acceptance | Months left | ALPHA cash at cutoff | Security paid later | Total later outlays |
|---|---|---:|---:|---:|---:|
| F0 · compatible | 2574-09 | 5,427 | 2,117,225,070,591,167 | 16,962,568,743 | 17,171,399,703 |
| F2 · monthly check | 3024-06 | 30 | 22,705,591,508,626 | 0 | 0 |
| H5 · batches | 2574-09 | 5,427 | 2,117,222,440,161,167 | 21,447,582,645 | 21,656,413,605 |
| H6 · one at a time | 2575-11 | 5,413 | 2,099,868,076,423,248 | 24,449,158,036,412 | 24,449,366,328,652 |

- H6’s 10,826 disputed attempts add US$208,292,240. Its entire later bill consumes 1.1643% of cash at cutoff. F0 and H5 each pay US$208,830,960 for 10,854 disputed attempts.
- F2 fails the size check throughout those 30 months. Counting even its unpaid security quotes at the recorded rates would require US$49,612,752. This sensitivity creates no debt, service or authority. The US$33,598,800 of construction underway was already paid.
- Even after excluding the initial US$1 billion of operating capital, each path could arithmetically cover every later quote and other recorded cost. The token treasury stays at 97,800,000 modeled SOV. Buyer funds, escrow refunds, earned shares, fees and security allocations contribute no dollars to this comparison. The separate token ledger continues to record duty awards.

This is a retrospective check of four finite CENTURY simulations. Future costs are known only in hindsight. There is no demonstrated reserve, enforceable right to spend, commercial cash balance or proof of coverage beyond 3026. No tariff, deposit or transfer from Qualification 03 was applied. Its separate accounts and unresolved claims remain separate.

## Français

**Chaque trajectoire conserve assez de liquidités d’exploitation simulées pour acquitter les coûts inscrits jusqu’en décembre 3026. F2 reste pourtant sans service pendant les 30 derniers mois.** Le calcul part du solde d’ALPHA à la clôture du mois de la dernière commande acceptée, après les dépenses, les parts acquises et les investissements. Il additionne ensuite les décaissements. Il n’y a plus de vente, d’encaissement ni de nouveaux frais de transaction.

Les montants sont en dollars américains simulés. La dernière colonne compte la sécurité une seule fois et inclut les tentatives infructueuses. Les investissements ultérieurs sont nuls. La variation du résultat net est égale à l’opposé du total des décaissements.

| Trajectoire | Dernière commande acceptée | Mois restants | Solde initial de la période | Sécurité payée ensuite | Décaissements ultérieurs |
|---|---|---:|---:|---:|---:|
| F0 · format compatible | 2574-09 | 5 427 | 2 117 225 070 591 167 | 16 962 568 743 | 17 171 399 703 |
| F2 · contrôle mensuel | 3024-06 | 30 | 22 705 591 508 626 | 0 | 0 |
| H5 · par lots | 2574-09 | 5 427 | 2 117 222 440 161 167 | 21 447 582 645 | 21 656 413 605 |
| H6 · à l’unité | 2575-11 | 5 413 | 2 099 868 076 423 248 | 24 449 158 036 412 | 24 449 366 328 652 |

- Les 10 826 tentatives contestées de H6 ajoutent 208 292 240 $ US. Les dépenses ultérieures absorbent au total 1,1643 % du solde initial de la période. F0 et H5 consacrent chacun 208 830 960 $ US à 10 854 tentatives contestées.
- F2 échoue au contrôle de taille pendant ces 30 mois. Compter même les coûts de sécurité estimés pour les mois sans service donnerait 49 612 752 $ US. Cet essai ne crée ni dette, ni service, ni autorisation. Les travaux en cours de 33 598 800 $ US étaient déjà payés.
- Même en excluant le milliard de dollars américains de capital initial, le solde de chaque trajectoire couvre arithmétiquement toutes les estimations ultérieures de sécurité et les autres dépenses inscrites. La trésorerie en jetons demeure à 97 800 000 SOV simulés. Aucune somme en dollars ne provient des acheteurs, du séquestre, des parts acquises, des frais ni des dotations de sécurité. Le registre distinct en jetons continue de comptabiliser les rétributions de service.

Ce contrôle rétrospectif porte sur quatre simulations finies de CENTURY. Les coûts futurs ne sont connus qu’après coup. Le calcul n’établit ni provision constituée, ni pouvoir de dépenser, ni solde commercial réel, ni financement après 3026. Aucun tarif, dépôt ou transfert de la qualification 03 n’a été appliqué. Ses comptes et créances en suspens restent distincts.

## Reproduction

[Python 3.10+](tail.py) · The two arguments identify the source folders containing the monthly files in `data/`. The program checks 48,000 rows and all nine token accounts using integer arithmetic.  
Les deux arguments désignent les répertoires qui contiennent les fichiers mensuels dans `data/`. Le programme vérifie 48 000 relevés et les neuf comptes en jetons par calcul entier.

~~~sh
python3 -IB tail.py "$LIVING" "$FRAMING" | cmp - result.json
~~~
