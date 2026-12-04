# CIVILIZATION GENESIS Ω · Vérification publique de R01

R01 finance un outil de reconstitution d’archives authentifiées sur des postes qui possèdent déjà une partie des objets. Le logiciel doit retrouver les octets demandés et vérifier un historique signé en respectant le budget de transfert. Une même administration contrôle les commanditaires, contributeurs, évaluateurs et acheteur simulés. Le logiciel effectue les calculs, mesure les transferts et règle les opérations en TEST sans valeur.

## Reproduire le point de contrôle financé par la vente

Utilisez la révision du dépôt fournie avec les preuves, Python 3.12 ou ultérieur sur Debian Linux, OpenSSL 3.5 avec ML-DSA-65 et SLH-DSA-SHA2-128f, libsodium et libseccomp. Installez les dépendances scientifiques dans un environnement réservé à la reproduction. À la racine du dépôt, exécutez les commandes suivantes.

```bash
python -m pip install '.[civilization]'
sovereign-civilization-replay evidence/civilization-genesis/receivers/h29.zip \
  --sha256 b70b289a0531baf153f5f6c48dc0cdb98c1dec7d0bdf9d0e8c5b447cce478506 \
  --output verification-h29.json
```

L’empreinte ci-dessus, conservée séparément, authentifie le manifeste dans la trousse. Ajoutez `--rerun-solvers` pour relancer les programmes en espaces de noms Linux isolés. Cette option nécessite les espaces utilisateur, montage et réseau, ainsi que NumPy et SciPy dans l’environnement Python de base. Les deux modes vérifient les signatures natives, reconstituent les données physiques des cas financés, acceptés et refusés, vérifient la décision de l’acheteur et recalculent les comptes. La vérification fonctionne hors ligne après installation à partir des seules données publiques.

## Ce que les preuves établissent au bloc 29

| Événement | Résultat |
| --- | --- |
| Financement préalable | Quatre commandes ont reçu 5 500 TEST avant la construction. |
| Découverte et invention | La découverte a rapporté 300 TEST, l’invention 4 500. Le commanditaire de l’essai refusé a récupéré ses 200 TEST. |
| Livraison | Le logiciel a reconstitué 1 729 944 octets authentifiés. Les données transférées représentaient 445 709 octets, plus quatre en-têtes budgétés de 72 octets. |
| Comparaisons | L’outil parent, le programme d’un modèle avancé travaillant directement et Zstandard avec une base existante ont tous utilisé 2 001 122 octets facturés sur les huit cas initiaux. |
| Une commande simulée | L’acheteur a payé 12 000 TEST et deux frais de 1 203 pour l’achat et l’exercice du droit. Le fournisseur conventionnel déjà agréé coûtait 12 003 tout compris. L’achat reposait sur le délai d’agrément modélisé d’un nouveau fournisseur. |
| Affectation du produit de la vente | Le fournisseur a reçu 1 200 TEST. Le produit de vente a financé 3 200 TEST de séquestre pour le successeur, protégé 1 800 en réserve et laissé 4 423 disponibles après provisions. Le protocole a refusé le premier évaluateur proposé pour le règlement. |
| Économie | Au bloc 28, l’estimation signée montrait un déficit d’environ 727 USD pour le programme complet avec une commande. Le second évaluateur inscrit ensuite ajoute du travail valorisé. Les recettes commerciales externes sont nulles. |

L’évaluateur scientifique initial conserve son mandat. Un second évaluateur admissible doit examiner les preuves et contresigner toute décision économique concernant FC-S. La trousse conserve le refus d’origine, les conditions scientifiques, la modification prospective, les points de contrôle et l’autorisation du propriétaire. Le bloc 29 précède le verdict scientifique sur le successeur.

Pour exécuter une nouvelle campagne, suivez dans l’ordre les opérations de financement, de livraison, d’évaluation, de remboursement et de réinvestissement du guide natif. Le protocole expérimental définit le cloisonnement des cas et les mesures des ressources.

- [Commandes natives bilingues](CIVILIZATION-NATIVE.md)
- [Évaluation indépendante](CIVILIZATION-RECOVERY-EVALUATION-FR.md)
- [Construction en conditions identiques](../qualification/civilization_constructor/README.md)
- [Comptabilité économique](../qualification/civilization_economy/LIRE.md)
- [Console et trousse hors ligne](CIVILIZATION-GENESIS-CONSOLE-FR.md)
- [English guide](CIVILIZATION-GENESIS-R01.md)
