# Parité TEST–production · SOVEREIGN Ω v8.8.8

**EN ATTENTE · [English](README.md)**

Conserver les origines, les blocs certifiés et les paiements en suspens. Aucun renvoi.
Les essais ne confèrent ni droit de conversion, ni accès à des SOV réels, ni pouvoir
d’adoption ou d’activation. Aucune version de production R3.11 scellée n’a été qualifiée ici.

| Contrôle | Résultat | Portée |
| --- | --- | --- |
| Dossier R3.11 et filiation | Réussi | 205 clauses, 30 annexes, 120 cas. Toutes les décisions formelles restent en attente. |
| [NODE et WALLET](inventory/README.md) | En attente | Paquet RC9 commun, mais registre de 158 clauses et 10 annexes et règles modifiées après extraction. |
| [Trois installations isolées](evidence/matched.json) | Réussi dans ce cadre | 43 observations concordantes, 13 blocs certifiés et relus, 26 refus et 8 virements par profil. Les 10¹⁸ unités minimales sont conservées. Frais de 72, dont 49 au percepteur et 23 aux bénéficiaires. |
| Extension d’un mandat de réserve | En attente | Les trois simulations ont accepté la signature du seul titulaire. Aucun élargissement certifié. Le contrôle proposé l’a refusé. |
| [TEST-X et TEST-Y](native/README.md) | En attente | États concordants jusqu’au bloc 13, quatre divergences au bloc suivant. La simulation d’une écriture prévoyait un succès, mais TEST-Y la refusait. |
| [Historique TEST-Y original](evidence/checkpoint.json) | Réussi pour l’historique | 15 blocs, 180 signatures et cinq virements. Deux lectures à froid ont retrouvé le même paiement au bloc 13. Une référence absente ne justifie aucun renvoi. |
| [Humains et agents](participant/README.md) | Réussi en laboratoire | Deux agents, 19 reçus, quatre exécutions annulées et une reprise. Profil Prague distinct. |
| [Pertes simultanées](evidence/recovery431.json) | Réussi en laboratoire | Essai distinct nº 431, 52 blocs et cinq allocations rétablies. Quatre gouverneurs au départ, pouvoirs de secours préexistants et temps simulé. |
| Mise en service | En attente | Garde indépendante, exclusion de tout ancien signataire sur un autre hôte, parcours public, retour le lendemain et évolution continue selon 18.11 restent à démontrer ensemble. |

[16 domaines](areas.tsv) · [22 constats et sources](inventory/findings.json) · [Index des cas](cases.txt).
Le relevé couvre la révision e7dff54. Le contrôle de b774165 a relevé uniquement un test de navigateur
et une modification du processus Explorer. Le relevé automatique ne constitue pas un examen
sémantique exhaustif. Les objets binaires ont fait l’objet d’un calcul d’empreinte.

## Continuité et mandat

Après le bloc 12, [la règle en vigueur](../genesis_test/constitutional_experiment/serve/continuity.py)
n’admet qu’un paiement du visiteur au créateur, au bloc suivant, avec deux familles de signatures,
le bon numéro de séquence et des frais de 9. Ce paiement ne peut modifier la règle. Les 37 autres
types examinés sont refusés. Une décision externe ne peut valider une transition incompatible
avec le prédécesseur. Toute autre origine expérimentale nécessiterait une décision explicite
et distincte du Fondateur.

L’exception fondatrice de R3.11 relative aux réserves se limite à TEST. Le [contrôle proposé](mandate/review.py)
vérifie séparément les fonctions et les signatures dans un contexte hypothétique. Avant le premier
quorum fonctionnel, B fournirait uniquement l’approbation institutionnelle énumérée, dans les limites
du mandat, frais compris. Aucune voix fictive, garde personnelle des réserves, autoévaluation,
succession, modification constitutionnelle ou dispense de sceau. Quatre contrôles positifs et 29
refus par profil. Aucun branchement au consensus. La proposition bilingue privée reste à examiner.
L’essai R3.11 distinct à 300 unités a remplacé B par G au bloc 8.

## Reproduction

Suivre les [commandes communes](README.md#repeat-privately) et la [préparation native](native/README.md).
Utiliser le ZIP R3.11 intact, dans un espace privé. Les trois installations reprennent RC9 TEST,
RC9 avec données d’essai libellées SOV et le code ordinaire 3.3.3 avec données d’essai libellées SOV.
Des clés temporaires distinctes sont associées à leurs fonctions et à leurs suites. Les empreintes
des révocations et de l’autorisation de relève sont reconstituées. Les soldes, compteurs, politiques
et frais sont comparés à chaque étape. La procédure principale conserve les données hors du dépôt
et produit matrix.json et crosswalk.csv. Le code de sortie **3** confirme le blocage observé.
Les essais des participants et des pertes simultanées se reproduisent séparément. Une erreur
ou un changement de résultat exige un nouvel examen.
