# Qualification GENESIS

[English](RELEASE.md) · **Français**

GENESIS est un réseau d'essai sans valeur financière. Quatre processus sur un même hôte conservent des registres distincts. Le proposant est fixe et trois votes authentifiés finalisent un bloc. La démonstration de sûreté suppose une genèse authentifiée, un verrou persistant pour chaque validateur honnête et au plus une identité byzantine.

| Capacité | Bilan |
|---|---|
| Registre indépendant et authentification | **VÉRIFIÉ.** Les quatre processus convergent à partir de propositions et de votes signés. Les tests vérifient Ed25519, ML-DSA-44 et SLH-DSA-SHA2-128s. |
| Retrait d'une famille et récupération | **VÉRIFIÉ.** Les trois expériences isolées refusent une autorisation à une seule famille. Les deux familles restantes permettent au conseil et aux validateurs de retirer cette famille, et au propriétaire de récupérer son compte. |
| Redondance et introduction d'une nouvelle famille | **NON VÉRIFIÉ.** Les deux familles restantes sont toutes deux nécessaires. L'admission d'une quatrième famille suffisamment indépendante reste à établir. |
| Consensus et historique | **PARTIELLEMENT VÉRIFIÉ.** Le quorum, les redémarrages et le rejeu authentifié sont testés. Relève du proposant, listes de validateurs dynamiques, points de contrôle indépendants et protection contre les réécritures à longue portée restent ouverts. |
| Recherche | **PARTIELLEMENT VÉRIFIÉ.** Un cycle local et reprenable relie des sources, un modèle borné et une proposition. La veille en direct et l'intégration à FRONTIER Ω restent ouvertes. |
| Interopérabilité | **VÉRIFIÉ.** Une intégration hors ligne contrôle les approbations de vrais objets de commit Git, y compris après retrait d'une famille. |
| Console locale | **VÉRIFIÉ.** Portefeuille, unités d'essai, transferts, récupération, exploration des blocs et expériences sont accessibles en anglais et en français. |
| Réseau principal et actifs réels | **BLOQUÉ.** La qualification indépendante, des domaines de panne distincts, la gestion sécurisée des clés et la validation opérationnelle demeurent nécessaires. |

Exécutez `make catastrophe` pour produire les observations et les certificats publics, puis `make verify` pour vérifier l'historique. `make benchmark` relève les tailles de signature, la durée des opérations cryptographiques et la finalisation de transferts en série sur l'hôte d'essai.

Si le quorum disparaît, conservez les bases de données et les clés d'origine, restaurez la disponibilité des membres nécessaires puis soumettez la même opération en attente. Préparez un jeu distinct de clés de récupération avant de perdre des clés de propriétaire. Consultez le [protocole](PROTOCOL.fr.md) pour les limites du modèle et les règles de reprise.
