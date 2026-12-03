# Console de preuves CIVILIZATION GENESIS Ω

Ouvrez `fr.html` pour la version française et `index.html` pour la version anglaise. La vue d’ensemble relie chaque constat à son original. Le bilan distingue le calcul réellement effectué, les transferts natifs sans valeur, les prix de scénario et les recettes commerciales externes. Chaque édition regroupe 14 exigences de mise en service, cinq décisions distinctes sur l’autorité et le commerce externe, 20 livrables, six conditions comparatives, les postes du coût complet, une synthèse de direction et un rapport technique dans chaque langue. Le registre source de l’édition 2 conserve fidèlement ses 140 lignes dans 11 domaines, avec sa spécification.

## Construire une édition

Python 3.10 ou une version ultérieure suffit. Déposez les originaux `acceptance_register(1).csv` et `SOVEREIGN_OMEGA_Technical_Specification_v2.md` dans `PUBLIC/standard/`. Le générateur contrôle leurs deux empreintes officielles. Placez dans `PUBLIC/` les éléments publics sélectionnés et conservez leurs empreintes auprès de sources distinctes. Transmettez les clés publiques de vérification. Les secrets de signature restent sous la garde de leurs détenteurs.

```sh
python -m qualification.civilization_console prepare --inputs PUBLIC --campaign ID_CAMPAGNE --source REVISION_GIT_EXACTE --scope proposal --as-of 2026-12-03T00:00:00Z --record edition.json
python -m qualification.civilization_console build --record edition.json --inputs PUBLIC --output DOSSIER.zip
python -m qualification.civilization_console verify DOSSIER.zip --sha256 EMPREINTE_INDEPENDANTE
```

`prepare` crée un registre dont toutes les exigences sont ouvertes. Renseignez la véritable date UTC de constat, la révision et le périmètre de source. Le format `civilization.console.v1` associe à chaque original son chemin relatif, sa classe, sa provenance administrative, ses deux intitulés, sa longueur et son empreinte. Chaque constat indique une rubrique, un titre et une explication dans les deux langues, son niveau A/B/C, sa provenance, sa conclusion et ses références. Une référence `{"file":"recu"}` identifie un original. `{"file":"recu","pointer":"/qualified/count","value":7}` engage un champ JSON précis, valeur et type compris. Reliez les décisions aux constats. Un GO exige des champs provenant des classes de preuve appropriées. Le journal atteste l’ordre et l’identité des fichiers. Les vérifications natives, scientifiques et économiques restent soumises à leurs lecteurs respectifs.

Chaque décision comporte `status`, une justification bilingue `reason` et les identifiants des `observations`. Utilisez `partial` pour une avancée documentée et `fail` pour un résultat défavorable constaté. Un coût mesuré contient des `values` avec `unit` bilingue et `ref` typée. Précisez le périmètre et les coûts manquants dans `note`. Les cinq conditions prospectives et la réutilisation ordinaire avec cache restent distinctes. `lineage` contient les liens mesurés entre capacités ou flux. `replay` fournit des commandes vérifiées, leurs prérequis et leurs originaux. L’empreinte de distribution authentifie les octets. Le verdict de fond dépend des contrôles natifs, scientifiques ou comptables cités.

## Vérifier hors ligne

Obtenez l’empreinte externe par un canal authentifié distinct. Comparez d’abord `sha256sum DOSSIER.zip` à cette empreinte, avant d’exécuter tout code livré. Après extraction, ouvrez `fr.html`. Exécutez la commande ci-dessous dans le dossier extrait, en remplaçant le chemin et l’empreinte. Le lecteur vérifie chaque original, la fermeture du registre, les champs typés et la reproduction des 12 pages HTML et quatre rapports. La page « Preuves et relecture » fournit les procédures de fond et leurs prérequis. Ces procédures permettent de répéter indépendamment les vérifications des signatures, des résultats techniques et de la comptabilité. Les essais ciblés du lecteur s’exécutent avec `python -m unittest discover -s tests -p test_civilization_console.py -v`.

```sh
python3 -I verify.py ../DOSSIER.zip --sha256 EMPREINTE_INDEPENDANTE
```

Pour restituer les originaux authentifiés à leurs chemins relatifs pour les vérifications de fond, ajoutez `--materialize PUBLIC` à la même commande. Le répertoire cible doit être neuf. Le lecteur vérifie de nouveau la longueur et l’empreinte de chaque fichier restitué.
