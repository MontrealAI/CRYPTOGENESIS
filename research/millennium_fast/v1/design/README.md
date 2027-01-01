# Checking the display · Contrôle de l’affichage

[pack.py](pack.py) reads all ten compressed monthly streams. It codes changes between successive integers and constant runs, keeping the initial physical fields empty. The browser inflates the gzip payload in memory. No server or web font is needed. A separate [projection checker](projection.py) expands the final document directly and compares 5,040,000 values plus all monthly event slots with the CSV records. [bridge.json](bridge.json) gives the counts and numerator windows. The SVG plots all months in the selected interval. Its range is the minimum and maximum of the ten displayed trajectories. The 18 controlled post-century alternatives in the report are a different range.

[pack.py](pack.py) lit les dix séries mensuelles et code les écarts et les suites constantes. Les champs physiques du premier siècle restent vides. Le navigateur décompresse les données en mémoire sans serveur ni police externe. Un [programme distinct](projection.py) vérifie les 5 040 000 valeurs et les événements par rapport aux CSV. [bridge.json](bridge.json) donne les décomptes et les fenêtres de calcul. Le graphique affiche tous les mois de l’intervalle choisi. La plage de l’atlas couvre les dix trajectoires. Celle du rapport couvre 18 variantes à premier siècle identique.

## Who retains what? · Qui conserve quoi?

The model reports both retained ALPHA net and chain-attributed net. Adding them would count the same work twice. The [annual attribution](attribution.csv) allocates the two earned shares to the chain in proportion to approved work each month, rounding down once. Subtract that allocation from chain net. The other channel receives the residual. This convention reconciles exactly to ALPHA net even on negative months. It is one allocation of shared costs, not observed ownership or a distinct signed claim. Neither token principal nor fees are converted to dollars. The opening 30-month AGI window begins in July 2027. The ASI and final calendar windows are 2030 and 3026.

Le résultat conservé par ALPHA et le résultat attribué à la chaîne se recoupent. Leur somme compterait deux fois une même prestation. L’[imputation annuelle](attribution.csv) répartit chaque mois les parts acquises au prorata des prestations acceptées, en arrondissant une fois à l’entier inférieur. On retranche cette part du résultat sur chaîne. L’autre voie absorbe le reste. Le rapprochement demeure exact même les mois déficitaires. Cette convention ne crée aucun droit signé. Aucun montant en atomes n’est converti en dollars.

## Selection · Sélection

[selection.csv](selection.csv) uses Python 3.12 Random(20273027), sampling one committee without replacement per verified FAST month from IDs 0 through owners−1. Paired identities have parent floor(ID/2). In a second diagnostic, the IDs divisible by five share one controller, able to block when it has more than n−q seats. The program records the SHA-256 of each ordered comma-separated draw with no trailing newline. This diagnostic uses public reproducible randomness, outside the analytical election policy. It neither authorizes elections nor estimates real-world risk. Grouping violations invalidate the independent-controller premise.

Le fichier [selection.csv](selection.csv) applique un tirage Python 3.12 sans remise à chaque mois vérifié de FAST, graine 20273027. Deux identifiants consécutifs peuvent avoir le même responsable. Dans un autre diagnostic, tous les multiples de cinq dépendent d’une même entité. Plus de n−q sièges permettent un blocage. Le tirage reproductible ne sert pas à une élection réelle. Les violations d’indépendance invalident l’hypothèse du calcul analytique.

## Publishing tools · Outils d’édition

Run from the collection root. A current Chromium and Python Playwright are needed only for printing and browser testing. Set CHROMIUM to the browser executable if it is not on PATH. Print dates, compression and font rendering can change PDF bytes. Use the signed-sample verification instructions separately. The original reports were printed with Chromium 143. Browser tests use reduced motion, offline mode and the 1440, 390 and 320 pixel widths, including keyboard input, language changes, scenario controls, all forty measures and net arithmetic. No screen reader certification or physical phone test was performed.

Exécutez ces commandes à la racine du dossier. Chromium et Playwright pour Python ne servent qu’à l’impression et aux essais dans le navigateur. Au besoin, définissez la variable CHROMIUM. La date, la compression et le rendu des polices peuvent modifier les octets du PDF. Les essais emploient les largeurs de 1 440, 390 et 320 pixels, hors ligne, avec réduction des animations. Les commandes au clavier, les deux langues, les scénarios et les quarante indicateurs ont été testés. Aucune certification par lecteur d’écran ni vérification sur téléphone physique.

~~~sh
python3 -B design/pack.py
python3 -B design/projection.py
python3 -B design/check_browser.py
python3 -B design/book.py
~~~
