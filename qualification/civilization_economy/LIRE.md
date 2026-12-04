# Achat et comptabilité économique R01

[English guide and exact commands](README.md)

Une équipe de reprise hors ligne constitue une demande potentielle. Son budget initial comprend 20 000 TEST sans valeur monétaire. Elle peut consacrer au plus 150 minutes de travail à cet incident, valorisées à 100 crédits internes la minute. Son plafond est donc de 15 000 TEST. Les soumissionnaires doivent fournir les mêmes objets authentifiés, le droit non exclusif d'utiliser l'instrument pendant la même période, la continuité du service, un engagement de remboursement et un dossier de livraison signé.

| Offre publiée avant l'évaluation | Service | Frais et temps de prise en charge | Total en TEST |
| --- | ---: | ---: | ---: |
| Fournisseur natif inscrit | 12 000 | 1 203 à l'achat et 1 203 à l'utilisation | 14 406 |
| Nouveau fournisseur conventionnel | 12 000 | 3 pour le règlement et 3 000 pour l'inscription | 15 003 |
| Fournisseur conventionnel déjà inscrit | 12 000 | 3 pour le règlement | 12 003 |
| Libre-service jugé équivalent | 0 | L'équipe assume livraison, droits et soutien | 0 si elle l'accepte |

Dans le scénario du nouveau fournisseur, l'offre native économise 597 TEST et laisse 594 TEST sous le plafond. Le fournisseur conventionnel déjà inscrit économise 2 403 TEST. Le prix de base des deux services comprend 120 minutes de travail. La différence représente trois démarches administratives de dix minutes chacune pour un nouvel entrant. À 24,03 minutes de prise en charge supplémentaire, les offres deviennent égales et le fournisseur conventionnel l'emporte. Toute offre équivalente moins chère peut aussi gagner. Un transfert libre ou une compression ordinaire convient lorsque l'équipe peut en assumer les mêmes obligations. Un essai répété et deux exemplaires d'un fichier ne créent aucune commande supplémentaire.

L'évaluateur ouvre un cas de livraison inédit. Le client simulé, doté de sa propre clé inscrite à l'avance, contrôle la population, le financement antérieur, les octets reçus et l'essai SQLite qui traite le même dossier. Il signe son autorisation ou son refus. Une transaction distincte règle la licence sur le réseau d'essai. Les clés des rôles relèvent d'une même administration.

## Vérifier un dossier reçu

Les commandes complètes de vérification figurent dans le [guide technique](README.md#reproduce). Les outils économiques utilisent Python 3.12 ou plus récent et OpenSSL 3.5. La relecture du registre utilise aussi les dépendances de la version livrée, dont Wasmtime. Obtenir les empreintes du client, du signataire économique, de l'évaluation et des points de contrôle par leurs canaux distincts. Utiliser les octets livrés avec leur saut de ligne final.

Vérifier d'abord les signatures du registre SQLite avec `ordinary verify`, puis l'autorisation avec `customer verify`. Relire le registre natif avec `native` à la hauteur authentifiée. Recalculer le compte avec `accounting report` et vérifier sa signature détachée avec `accounting verify`. La commande `ordinary run` génère de nouvelles clés temporaires et de nouveaux chronométrages. Pour valider une ancienne autorisation, conserver le résultat SQLite original qui porte l'empreinte signée par le client.

## Lire les montants

| Poste | Preuve ou hypothèse |
| --- | --- |
| Recherche | Le registre sépare le capital confié, le travail accepté, les primes payées, le principal remboursé et la rétribution des évaluateurs. |
| Commande | Une livraison qualifiée, son acceptation écrite, le paiement en TEST et une utilisation réelle par le client produisent une commande simulée complète. |
| Réinvestissement | Le vendeur part du reçu de vente, rembourse le fournisseur de données, conserve une réserve distincte et peut financer un nouveau mandat. Les paiements effectués et les sommes encore dues sont présentés séparément. |
| Valeur modélisée | Les scénarios en dollars américains attribuent des coûts de remplacement au travail et au calcul. Aucun client externe, encaissement commercial ni taux de conversion des TEST n'est constaté. |
| Solution conventionnelle | SQLite fournit des paiements atomiques et un journal signé conservé hors du serveur. Le registre natif ajoute un règlement commun certifié. La demande extérieure et la valeur économique de cette fonction exigent des observations distinctes. |

Le scénario de base inclut six heures d'ingénierie à 95 $ US/h, deux heures de revue à 75 $ US/h et une heure d'administration à 65 $ US/h. Une heure de travail infructueux ou abandonné est comprise dans les six heures. Chaque commande exige aussi vingt minutes d'ingénierie, vingt minutes de revue, dix minutes d'administration et dix minutes d'entretien technique. Le modèle impute les ressources mesurées et distingue les hypothèses sur l'inférence des factures effectivement disponibles. Son analyse présente la contribution marginale et le seuil de rentabilité en sites distincts, y compris des scénarios où aucune commande ne peut couvrir les coûts.

Les paramètres numériques, la date d'observation et les sources de prix sont consignés dans [terms.json](terms.json).
