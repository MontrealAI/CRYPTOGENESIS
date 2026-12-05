# SOV : étude monétaire et audit indépendant de l’offre

[English](MONETARY-RESEARCH-EN.md) · [Capacités du réseau d’essai](PUBLIC-TESTNET-MATRIX.md#français)

Le réseau d’essai public permet de vérifier la conservation des unités, leur répartition entre comptes et le paiement d’un travail accepté. Ces unités n’ont aucune valeur financière. La demande de clients réels, la couverture des frais de validation par des tiers, le rendement financier et la capacité des exploitants à soutenir un réseau en service restent à établir. L’étude conserve l’architecture à offre fixe. Les chiffres fictifs utilisés pour les simulations ne déterminent aucun plafond financier, aucune dénomination, répartition, réserve ni politique tarifaire.

## Qui assume le coût de chaque mécanisme ?

| Mécanisme | Avantage | Risque et porteur du risque |
| --- | --- | --- |
| Offre fixe à la genèse, réserve liquide ou à décaissement programmé | Le plafond et les soldes initiaux sont auditables dès la genèse. Une réserve liquide peut combler un déficit précoce. Un échéancier publié encadre le pouvoir discrétionnaire et rend les versements prévisibles. | Une réserve liquide peut s’épuiser rapidement. Un échéancier peut laisser des fonds en réserve alors que les exploitants manquent d’argent. Une distribution peut augmenter les unités en circulation sans modifier l’offre totale. |
| Émission progressive plafonnée | L’émission finance la sécurité selon une règle connue. Le montant à conserver à la genèse diminue. Bitcoin illustre le cumul d’une subvention de bloc et de frais. | Les détenteurs subissent la dilution prévue des unités déjà émises. À pouvoir d’achat et calendrier identiques, la simulation finance exactement autant de sécurité qu’une réserve à décaissement programmé. [Guide Bitcoin](https://developer.bitcoin.org/devguide/block_chain.html) |
| Frais, contrats de disponibilité ou émission permanente | Les utilisateurs paient pour le service consommé. Un client peut financer la disponibilité même en l’absence de virements. Monero maintient une rémunération nominale par bloc. | Une faible adoption limite les frais. La perte d’un contrat expose les exploitants. L’émission permanente abandonne le plafond fixe et reste sensible au pouvoir d’achat. Les travaux sur la sécurité de Bitcoin financée uniquement par les frais portent sur sa preuve de travail. Leur transposition à un autre consensus exige une étude propre. [Monero](https://www.getmonero.org/resources/moneropedia/tail-emission.html) · [Carlsten et coll.](https://economics.princeton.edu/working-papers/on-the-instability-of-bitcoin-without-the-block-reward/) |
| Budget de trésorerie, subvention, contrat par étapes ou concours | Une subvention peut financer les premiers outils. Le séquestre peut couvrir un livrable défini à l’avance. Un prix ouvre un problème mesurable à plusieurs équipes. Des propositions publiques rendent les dépenses examinables. | Une subvention peut financer une impasse. Les équipes perdantes supportent le coût du concours. Un séquestre exige un commanditaire solvable et une procédure d’acceptation crédible. Un groupe dominant peut capter une trésorerie transparente. La NASA attribue des prix sur résultats, les NIH encadrent les conflits d’intérêts et Decred publie ses propositions de dépenses. [NASA](https://www.nasa.gov/prizes-challenges-and-crowdsourcing/centennial-challenges/) · [NIH](https://grants.nih.gov/policy-and-compliance/policy-topics/peer-review/coi) · [Decred](https://docs.decred.org/governance/overview/) |

Une enchère à prix uniforme rend le prix d’attribution vérifiable et favorise les participants disposant de capitaux. Une distribution à parts égales dépend de la vérification des identités et de l’élimination des doubles demandes. Rémunérer les contributions acceptées ouvre une voie d’accès par le travail, mais peut exclure ceux qui ne peuvent financer l’attente du verdict. Comparez l’accès effectif, la propriété commune après attribution et les résultats livrés par unité de coût total. Les adjudications du Trésor américain illustrent le mécanisme d’attribution. L’EIP-1559 d’Ethereum distingue la part des frais détruite de la rémunération versée. Seuls les montants effectivement reçus financent les exploitants. [Trésor américain](https://treasurydirect.gov/auctions/how-auctions-work/) · [EIP-1559](https://eips.ethereum.org/EIPS/eip-1559)

## Reproduire les scénarios défavorables

Depuis l’archive publique du code source, exécutez les commandes ci-dessous. La première étude croise huit environnements avec cinq politiques sur douze périodes. La seconde ajoute six trajectoires de trésorerie et une analyse des soldes à détenir pour payer. Le dépôt contient les hypothèses, le détail des comptes par période et les résultats attendus.

```sh
python -m qualification.monetary_stress
python -m qualification.monetary_policy_study qualification/monetary_policy_inputs.json --check qualification/monetary_policy_results.json
python -m unittest discover -s tests -p test_monetary_policy_study.py
```

| Scénario sur douze périodes | Frais seuls | Réserve liquide | Réserve programmée | Émission plafonnée | Frais et contrat |
| --- | ---: | ---: | ---: | ---: | ---: |
| Faible adoption | 960 | 360 | 360 | 360 | 600 |
| Pouvoir d’achat en baisse de 75 % | 900 | 750 | 750 | 750 | 540 |
| Faible adoption et perte du contrat | 960 | 360 | 360 | 360 | 960 |
| Faible adoption, baisse du pouvoir d’achat, hausse des coûts et perte du contrat | 2 100 | 1 950 | 1 950 | 1 950 | 2 100 |

Les chiffres représentent le **coût de sécurité cumulé sans financement**, en points de coût fictifs. En cas de faible adoption, le premier manque de fonds survient à la huitième période avec la réserve liquide et dès la première avec la réserve programmée. Les deux distribuent 300 unités existantes. L’émission plafonnée crée 300 unités. Lorsque le pouvoir d’achat est nul, aucun paiement en unités natives ne couvre les coûts. Dans ce cas, le modèle suppose que le contrat rapporte 30 points de coût externes par période. Les départs d’exploitants, les ventes de la réserve, les changements endogènes de tarifs et la profondeur du marché restent hors modèle.

| Autre expérience | Résultat reproduit |
| --- | --- |
| Recettes et accès aux fonds | Avec 29 crédits au départ et six recettes commerciales de six crédits, la trésorerie termine avec 17 crédits disponibles, cinq sous séquestre et 25 déjà versés pour des travaux authentiques. Des dons d’un même montant donnent le même encaissement et zéro recette commerciale. En l’absence des deux sources, trois demandes authentiques restent sans financement et quatre crédits d’exploitation sont en souffrance. Si 21 crédits initiaux sont inaccessibles, les arriérés atteignent 15. |
| Collusion et concentration | Sur douze périodes, un comité qui accepte deux demandes fabriquées par période leur attribue 160 des 240 crédits. Dès la cinquième période, des travaux authentiques restent sans financement. Pour dix portefeuilles égaux, la part maximale et l’indice de concentration valent 10 % et 0,10 sous contrôle indépendant. Si une même entité en contrôle sept, ces valeurs passent à 70 % et 0,52. Les liens non déclarés empêchent d’établir la concentration réelle. |
| Volume et durée de détention | Pour 40 unités réglées par des clients externes sur dix jours de simulation, le solde préfinancé moyen est de zéro, quatre ou douze unités selon que l’approvisionnement a lieu au règlement, un jour avant ou trois jours avant. Ajouter 500 unités de virements internes modifie le volume brut et laisse ces soldes identiques. Le calcul suppose que toute la détention a lieu dans la fenêtre observée. |

## Pourquoi quelqu’un choisirait-il SOV ?

| Décision | Observation qui permettrait de vérifier le besoin |
| --- | --- |
| Gagner des unités | Une personne accepte un mandat après avoir comparé le revenu attendu, le risque de refus, le délai d’évaluation et les frais de livraison avec un contrat classique. Compter les tentatives non rémunérées et les coûts de vérification. |
| Acquérir ou dépenser | Un client indépendant choisit un résultat utile, un droit d’exploitation ou un séquestre exécutoire face à une solution chiffrée. Comparer les droits, le coût total, le délai, la livraison, les remboursements et le renouvellement. Mesurer la durée réelle du préfinancement. |
| Accepter un paiement | Le vendeur peut rapprocher le règlement de sa facture, livrer la prestation et couvrir ses dépenses. Mesurer le produit réalisé après les frais de conversion, de garde, de service et de litige. Une facture, un virement bancaire et une licence signée forment un point de comparaison concret. |
| Conserver un solde | Vérifier si des utilisateurs gardent volontairement un solde entre des achats distincts. Avec leur consentement, mesurer les achats récurrents indépendants, les obligations courantes, les durées de détention et la concentration. Une paie de programme, des frais parrainés ou une appréciation escomptée ne prouvent pas ce choix. |

En 2023, 96 % des petites et moyennes entreprises canadiennes visées par l’enquête sur les moyens de paiement acceptaient les espèces, et 89 % acceptaient les cartes de débit et de crédit. Aux États-Unis, FedNow permet aussi des virements instantanés par l’intermédiaire des institutions participantes. Pour un droit d’exploitation transférable ou une réception vérifiable par logiciel, comparez le coût complet du client à celui des services disponibles. SQLite fournit déjà le résultat numérique de l’expérience publique sur les données électriques. [Banque du Canada](https://www.bankofcanada.ca/2024/03/staff-discussion-paper-2024-2/) · [Réserve fédérale](https://www.federalreserve.gov/paymentsystems/fednow_about.htm) · [Étude du compteur](PRODUCTIVE-FRONTIER.md)

## Tableau de transparence et procédure d’audit

| Éléments à publier pour la même hauteur | Vérification indépendante |
| --- | --- |
| Identifiant de chaîne, empreinte de genèse, hauteur, bloc terminal et racine d’état | Obtenir les références attendues par un canal de confiance distinct. Vérifier chaque certificat et chaque transition jusqu’à cette hauteur précise. Consigner la révision du vérificateur. |
| Plafond, dénomination et répartition | Additionner les avoirs initiaux en unités de base entières. Comparer au plafond inscrit et vérifier séparément le nombre de décimales. Identifier chaque rôle et sa politique d’autorisation dans la genèse examinée. |
| Garde et convention de circulation | À chaque hauteur, additionner comptes, contrats Wasm et EVM, et séquestres de mandats. Pour calculer les avoirs en compte admissibles à la circulation, exclure une seule fois la réserve d’origine, la trésorerie, les budgets gouvernés, les liquidités du fonds parrainé, le capital non acquis, les contrats et les séquestres de mandats. Une clé perdue, un contrôle commun ou un engagement hors chaîne peut restreindre des avoirs débloqués. Le flottant économique exige des données supplémentaires. |
| Réserve et trésorerie | Rapprocher la réserve d’origine des versements, des séquestres de mandats financés sur cette réserve et du solde restant. Distinguer les dépôts de parrainage selon leur source, les engagements, les annulations, les versements, la marge annuelle et les sorties de trésorerie. Séparer les engagements récupérables de la trésorerie disponible. |
| Activité réelle et financement de la sécurité | Pour chaque vente, vérifier la livraison, l’indépendance du client, l’origine des fonds, les remboursements et les rabais hors chaîne. Distinguer paies de programme, dons, virements de trésorerie, parties liées et fonds inexpliqués. Publier la rémunération effectivement reçue par les exploitants, les dépenses dans la même unité de pouvoir d’achat, le déficit et la concentration des payeurs. |
| Qualification et contrôle | Archiver les critères fixés avant les essais, les liens de contrôle déclarés, le verdict indépendant et les recours, le paiement relié à sa source, les essais de garde des clés et les identifiants stables de travaux. Publier la portée qualifiée et les examens économiques, de sécurité, juridiques et opérationnels encore à obtenir. |

Pour rejouer l’essai public du compteur, préparez la révision fixée de HARNESS sous le profil Linux Compute documenté. Affectez à `HISTORY` un nouveau répertoire pour produire l’historique et à `HARNESS` le chemin de la dépendance. Pour un audit réellement indépendant, `TRUSTED_PINS` doit contenir les références précises de cet historique authentifiées par ailleurs. Une copie conservée par le même exploitant permet de tester le rejeu et laisse ouverte la question de son indépendance. [Construction et preuves](PRODUCTIVE-FRONTIER.md) · [Préparation des dépendances](EVOLUTION-RESEARCH.md#reproduce-the-construction-and-transfer)

```sh
python -m qualification.productive_native run "$HISTORY" --harness "$HARNESS"
python -m qualification.productive_native verify "$HISTORY" --harness "$HARNESS" --pins "$TRUSTED_PINS"
python -m cryptogenesis.monetary_audit "$HISTORY/genesis.json" "$HISTORY/seals" --pins "$TRUSTED_PINS" --account worker-0 > supply.json
python -m cryptogenesis.monetary_activity "$HISTORY" --pins "$TRUSTED_PINS" > activity.json
```

Le rapport d’activité et l’explorateur public comptabilisent les frais réellement prélevés. Pour Prague V5, ils lisent le reçu Compute de l’opération dans son bloc certifié, après le remboursement éventuel du gaz inutilisé. Ils séparent les frais du capital, y compris pour les appels parrainés et les exécutions annulées dans un bloc certifié.

Un essai public de 11 blocs a permis de rapprocher tous les états certifiés et d’authentifier le solde du prestataire. Les 38 unités de flux brut comprennent une rémunération initiale de cinq unités, une licence de 19 unités, l’affectation de sept unités au fonds de contribution, puis une rémunération parrainée de sept unités. Les frais sont comptés à part. La licence ne disposait d’aucun dossier de vente vérifié indépendamment. Le montant net externe vérifié et le montant d’activité financière réelle sont nuls. Cet historique et celui de l’explorateur public de deux blocs ont des identifiants distincts. Le choix des paramètres financiers et toute décision d’activation demeurent soumis au propriétaire après examen indépendant.
