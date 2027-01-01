# How 474 bytes change a millennium
### Comment 474 octets changent un millénaire

[Measurement · Mesure](https://github.com/MontrealAI/CRYPTOGENESIS/blob/2af566cc87ff84e1c6da6277ca7d4a9d0d625882/research/century_fast/v1/Verification.md) · [Verification · Vérification](checks.json) · [Rebuild · Reconstitution](extend.py) · [Independent reader · Lecteur indépendant](verify.py)

In December 2035, FAST reaches a committee of 115. Its 77 required signatures take 2,097,626 bytes with short participant labels, before the rest of a block. The current single-object limit is 2,097,152. The first 76 occupy 2,070,384 bytes. Dropping the last signature would violate the quorum.

En décembre 2035, le scénario rapide atteint un comité de 115 membres. Même avec des identifiants courts, ses 77 signatures occupent 2 097 626 octets avant le reste du bloc. La limite actuelle par objet est de 2 097 152 octets. Les 76 premières signatures en occupent 2 070 384. En retrancher une enfreindrait le quorum.

| Through December 3026 · Jusqu’en décembre 3026 | Service months · Mois de service | On-chain orders · Commandes réglées sur chaîne | Net · $ US |
|---|---:|---:|---:|
| FAST, compatible format assumed · Format compatible présumé | 11,990 | 347,221,742,645 | 3,202,649,642,458,517 |
| Monthly size check · Contrôle mensuel | 2,083 | 542,028,596 | 5,731,469,820,543 |
| Stop after first refusal · Arrêt au premier refus | 107 | 2,505,639 | 132,282,029,909 |

**Why can service resume?** Operator entry responds to recent settlements. When transactions stop, the controller pool contracts. The smallest eligible committee can shrink enough to fit. Sales then attract operators again. The size condition reopens 1,776 times. Service is available on 1,775 of those returns. Other conditions can still prevent it. No leader selects a weaker voting rule. Neither limited case commissions an orbital unit.

**Pourquoi le service peut-il reprendre?** Les exploitants réagissent au volume récent de règlements. Quand celui-ci s’effondre, le nombre de groupes de contrôle diminue. Le plus petit comité admissible peut redevenir assez petit pour tenir dans la limite. Les ventes attirent alors de nouveaux exploitants. La condition de taille redevient favorable 1 776 fois. Le service reprend dans 1 775 de ces cas, car d’autres conditions peuvent l’empêcher. Personne n’assouplit la règle de vote. Aucun des deux scénarios contraints ne met d’installation en service en orbite.

**What the test isolates.** The two counterfactuals add a veto before funding service. All other rules, including storage and operating cost estimates, remain fixed. Blocked months pay no service award. Detection is assumed free. In the monthly case, 9,914 months exceed the limit and three other months lack service. At the close US$120,304,200 in already paid projects remain unfinished. The permanent-stop case still pays the scheduled US$2 million archive repair, explaining why its millennium net falls below its century net. No recovery credit is assigned to a change in encoding alone. In the CSV the original reason field can read “security” when the veto binds. Recompute the veto from q and its history, as the reader does. 

**Ce que l’essai isole.** Les deux variantes imposent une condition préalable au financement du service. Toutes les autres règles demeurent fixes, y compris les estimations de stockage et de coûts. Un mois bloqué ne donne droit à aucune rétribution du service. La détection est présumée gratuite. Avec contrôle mensuel, la limite est dépassée pendant 9 914 mois et trois autres mois sont privés de service. À la clôture, des projets déjà payés de 120 304 200 $ US sont inachevés. Même après l’arrêt définitif, la remise en état prévue des archives coûte 2 millions de dollars américains. C’est pourquoi le résultat net du millénaire est inférieur à celui du premier siècle. Aucun redressement n’est attribué au seul changement d’encodage. Dans le CSV, le motif initial peut indiquer « security » lorsque la taille bloque le service. Le lecteur recalcule ce blocage à partir du quorum q et de son historique.

**Scope.** The 99.82% net reduction depends on shared verification for both channels. Real independent alternatives could change it. A size check can rule out a representation. Success at that check cannot establish that the rest of the block fits or that transport, recovery and custody are qualified. The separate two-part representation verifies the same signatures. Its full cost and usable capacity remain unknown. No operational change. All 163 HOLDs remain. W28 stays separate.

**Portée.** La diminution de 99,82 % du résultat net dépend du service de vérification commun aux deux voies. Des solutions indépendantes pourraient changer ce résultat. Le contrôle de taille peut exclure une représentation. Sa réussite ne garantit ni la place nécessaire au reste du bloc ni la qualification du transport, de la reprise ou de la garde. La représentation en deux parties permet de vérifier les mêmes signatures. Son coût complet et sa capacité utile restent inconnus. Aucun changement opérationnel. Les 163 réserves demeurent en vigueur. W28 reste distinct.

## Reproduce · Reproduire

Extract the original ten-path archive into a directory named **v1**. Extract **Millennium-Frames.zip** beside it into **frames-kit**. This addendum includes the relevant public input files from CENTURY supplement 1, SHA-256 `c00625e77bc12135ad2f056fd16274bbc57f9be2cc172a23920ec8fa75a5dc4b`. All 58 constrained century streams were regenerated and matched. An OpenSSL CLI check of the public transcript verified 154 components and refused 154 alterations. The measurement uses a diagnostic message under one administration. The historical and new native ledgers remain separate.

Extrayez l’archive des dix scénarios dans **v1**, puis le supplément **Millennium-Frames.zip** dans **frames-kit**, au même niveau. Celui-ci reprend les entrées publiques pertinentes du premier supplément de CENTURY, dont l’empreinte figure ci-dessus. Les 58 séries contraintes du premier siècle ont été reproduites à l’identique. Un contrôle à l’aide d’OpenSSL a vérifié 154 composantes et refusé 154 altérations. La mesure utilise un message de diagnostic sous une même administration. Les registres natifs distincts le demeurent.

Keep the original ZIPs beside the extracted folders. In local file mode, the reader in **frames-kit** refers to the original PDFs, audit, sample and summary under **../v1**. Its own manifest stays local. Hosted links and copies at the root of the full collection use the flat download layout.

Conservez les archives à côté des dossiers extraits. En mode hors ligne, le lecteur dans **frames-kit** renvoie aux PDF, à l’audit, à l’échantillon et au sommaire de **../v1**. Son propre manifeste reste dans le dossier. Les liens du site et ceux à la racine de la collection intégrale renvoient aux fichiers du même répertoire.

~~~sh
cd frames-kit
sha256sum -c SHA256SUMS.txt
gzip -dc ../v1/research/century/data/fast.csv.gz > fast-input.csv
python3 -IB century/wire/verify.py fast-input.csv
python3 -IB frames/extend.py ../v1 century rebuilt
python3 -IB frames/verify.py ../v1 century rebuilt
python3 -IB frames/check_display.py ../v1 .
python3 -IB frames/reader.py ../v1 rebuilt rebuilt/Millennium-12.html
python3 -IB frames/check_display.py ../v1 rebuilt
~~~

Use Node 24, Python 3.12 and OpenSSL 3.5. Compare the CSV digests before compression. Rebuilding on a different platform can change gzip packaging. The browser displays the original ten scenarios plus two FAST variants. The two data directories contain both variants for **each** of the ten paths. The separate V5 replay result was issued after the first archive closed.

Utilisez Node 24, Python 3.12 et OpenSSL 3.5. Comparez les empreintes des CSV avant compression. La compression gzip peut varier selon la plateforme. L’atlas montre les dix scénarios initiaux et deux variantes du scénario rapide. Les deux répertoires de données contiennent les deux variantes pour **chacun** des dix scénarios. Le complément de vérification de V5 a été publié après la première archive.
