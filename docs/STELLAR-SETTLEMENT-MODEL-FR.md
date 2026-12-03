# Règlement entre domaines et représentation exacte des unités

[English](STELLAR-SETTLEMENT-MODEL.md) · [Critères d’acceptation](../qualification/stellar_genesis_bounds.json) · [Profil figé](../qualification/stellar_domain_model_profile.json) · [Résultats reproductibles](../evidence/stellar-genesis-formal/bounded-settlement.json)

Un domaine destinataire peut prendre hors ligne une seule décision durable sur un lot provisionné. L’origine paie le bénéficiaire désigné après réception de la décision d’utilisation authentifiée. Elle restitue le principal au commanditaire après réception de la décision de retour authentifiée. Le silence, l’expiration d’un message, un changement d’horloge ou un historique de signature incertain laissent l’obligation ouverte. Ces résultats qualifient une spécification synthétique et son arithmétique. Une exploitation financière, un déploiement physique et une administration institutionnelle indépendante exigent des autorisations et des observations distinctes.

## Expérience bornée

Les critères ont été figés au commit `38afc92fac4113b60367e29daa1a1d7dfc49ec75`. Le profil `d1fc962af631dec8a398480132f8d3ee3767f1fd` a fixé le traitement des frais d’après le plan d’une implémentation indépendante. Tous les montants du modèle publié sont des données de test publiques. Deux autorités traitent trois lots concurrents. Chaque lot fixe son coffre, son commanditaire, son bénéficiaire, sa version, son montant et sa référence de provisionnement. L’origine dépose le principal et les frais de dénouement dans le coffre, puis paie les frais initiaux. Le paiement ou le retour autorisé prélève les frais de dénouement et vide ce coffre. La créance du destinataire et sa couverture désignent le même principal.

Le vérificateur parcourt tout le graphe accessible. Une instruction authentifiée émise peut être livrée ou répétée à tout moment. Une livraison dans le désordre, une coupure ou une nouvelle tentative peut laisser l’état inchangé. La longueur des traces, le retard et la durée d’une perte de communication sont ainsi illimités. Chaque processus peut s’arrêter et reprendre indépendamment depuis son historique durable de référence. Une copie antérieure ne peut plus signer. Le modèle suppose une autorité unique par domaine qui ne signe pas de décisions contradictoires. Une autorité compromise disposant de ses clés et d’un journal restauré à une date antérieure dépasse cette hypothèse.

| Vérification | Résultat recalculé |
|---|---|
| Point fixe complet | 1 656 états, soit 207 états économiques et huit configurations de disponibilité des deux processus et de la liaison |
| Transitions | 44 actions par état, 72 864 arcs, dont 66 666 boucles sur le même état |
| Provisionnement et décisions | 780 dépassements du solde libre, 1 048 décisions contradictoires refusées et 4 968 expirations sans mouvement de fonds |
| Indépendance des lots | 560 états comportaient un lot réglé et un autre en suspens. Le principal d’un lot est indivisible |
| Progression conditionnelle | 508 chemins de dénouement depuis des positions provisionnées compatibles, après reprise et livraison. Une partition permanente n’impose aucune échéance de règlement |
| Identité du graphe | SHA-256 `018bfbe4c1d54b0beef6d2c4343690ce4d867a415c1074850ce595bc46e543f6` des arcs ordonnés |

Deux variantes volontairement affaiblies ont reconnu deux créances sur un seul lot. Une restitution automatique à l’expiration y parvient en deux événements abstraits. L’oubli d’une autorisation durable en demande trois. Ces exemples comptables expliquent la suspension d’une obligation irrésolue et le refus de signer depuis une restauration incertaine.

## Portée des invariants

| Invariant | Résultat et hypothèse restante |
|---|---|
| Conservation monétaire | Comptes natifs, coffres et frais perçus totalisent toujours le solde initial. Les créances exclusives, les disponibilités et les frais réservés donnent indépendamment le même total. |
| Intégrité de la propriété | Seul le commanditaire ou le bénéficiaire enregistré reçoit le principal selon l’issue autorisée. Les identités du modèle sont fixes. |
| Exclusivité de la dépense | Chaque lot autorise une décision irrévocable et un mouvement natif terminal. Les lots concurrents engagent le solde effectivement disponible. |
| Intégrité de l’autorité | Chaque destinataire exige une autorisation antérieure conforme. Une autorité ou une liaison incorrecte ne produit aucun effet. La validation des clés réelles relève de l’implémentation. |
| Continuité historique | Les autorisations et les effets acceptés sont monotones. Un nouveau vérificateur reproduit l’empreinte du graphe. Archives, certificats et signatures demandent une relecture distincte. |
| Intégrité du règlement | La décision durable est définitive dans le domaine destinataire. L’origine en prend connaissance à la livraison. Le règlement natif intervient au paiement ou à la restitution. Un lot inaccessible demeure couvert. |
| Isolation des domaines | Toute décision vise un seul lot enregistré. Les autres lots peuvent avancer indépendamment. La compromission institutionnelle et l’épuisement de ressources partagées exigent des observations en exploitation. |
| Intégrité de l’exécution | Seules les transitions admises modifient les soldes. La validité des signatures natives et du moteur d’exécution est à vérifier séparément. |
| Intégrité de la reprise | La reprise de l’historique durable de référence respecte les engagements. Une copie périmée ou indisponible ne confère aucun pouvoir de signature. L’absence d’équivoque durable demeure une hypothèse. |
| Ressources bornées | Trois identités d’opération fixes, deux processus et une limite de 20 000 états. L’expérience ne mesure ni débit physique, ni bande passante, ni durée de conservation réelle. |

## Changement exact de représentation

Une quantité entière `q` à l’échelle décimale `s` représente `q / 10^s`. Le domaine synthétique public va de zéro à `2^63 − 1` selon le codec, aux échelles 0 à 18. Une augmentation de précision multiplie par un facteur décimal après contrôle de la borne. Une réduction exige un reste nul. Tout résultat fractionnaire, dépassement, entier mal formé ou échelle invalide est refusé. Cette opération de représentation ne modifie ni la propriété, ni les droits en cours d’acquisition, ni la configuration de la chaîne.

Sur 361 couples d’échelles, Z3 4.13.3 et cvc5 1.3.2 ont chacun répondu `unsat` aux 133 recherches de contre-exemples relatives aux bornes, aux deux allers-retours, à la divisibilité, à l’injectivité et à la conservation des sommes représentables. Un oracle rationnel indépendant a comparé 95 988 entrées, dont tous les entiers de 0 à 255 et les valeurs critiques à pleine largeur. Il a accepté 49 695 allers-retours exacts et refusé 46 293 conversions. Pour chacun des 361 portefeuilles, il a restauré chaque poste individuel parmi neuf catégories couvrant comptes natifs, trésor, réserve Frontier, fonds de contribution, séquestres, contrats, allocations à distance, obligations en suspens et frais. Tout format de production hors de ces bornes exige une nouvelle qualification. [Arithmétique entière SMT-LIB](https://smt-lib.org/theories-Ints.shtml)

## Reproduire les résultats

Depuis le dépôt, avec Python 3.12 et Z3 ou sa bibliothèque partagée, exécuter les commandes suivantes. La seconde vérification utilise le module facultatif `cvc5==1.3.2`. L’intégration continue fixe l’empreinte de sa distribution Linux. Les empreintes dans le résultat identifient le modèle exécutable et ses données figées.

```sh
python -m unittest discover -s tests -p test_stellar_formal.py
python -m qualification.stellar_formal certify --output bounded-settlement.json
python -m qualification.stellar_formal verify evidence/stellar-genesis-formal/bounded-settlement.json
python -m qualification.stellar_formal verify --engine cvc5 bounded-settlement.json
```

La progression suppose que les deux autorités reprennent leur activité et que les messages finissent par arriver. L’attente possible d’un protocole de validation répartie en présence de pannes est étudiée indépendamment de cette expérience. [Gray et Lamport, Consensus on Transaction Commit](https://www.microsoft.com/en-us/research/publication/consensus-on-transaction-commit/)

## Projection indépendante d’une exécution signée

La campagne de domaines développée séparément au commit `ae5d545bee21252937edf42cbe92ed00aa8cbf03` a produit 132 événements, dont dix états économiques intermédiaires et cinq transferts natifs certifiés. Un second lecteur a projeté l’émission du droit, sa réception, la décision durable et l’accusé de réception à l’origine sur quatre étapes distinctes du modèle. Il a recalculé les soldes de chaque compte, chaque coffre et chaque catégorie de créance après tout événement économique. Un bénéficiaire a reçu 17 unités de test et un commanditaire en a récupéré 5. Le troisième coffre conserve 11 unités de principal et 2 de provision pour frais. Les cinq transferts ont versé 10 unités au collecteur de frais. Après chacun des deux arrêts par SIGKILL, le processus a retrouvé son historique durable de référence. [Résultat du contrôle indépendant](../evidence/stellar-genesis-formal/implementation-conformance.json) · [Historique public signé et références externes](evidence/stellar-domain-escrow/)

Le lecteur contrôle la chaîne d’empreintes des corps des blocs depuis la genèse jusqu’à l’état terminal choisi indépendamment, ainsi que les engagements du registre et de la trace, les références des autorisations, les destinataires, les numéros de séquence natifs et l’identité des transactions. Le lecteur à froid de la campagne vérifie les signatures, rejoue l’état natif et contrôle les deux copies publiques des journaux. Les deux lectures partagent le codec d’engagement et supposent l’authenticité des références externes.

```sh
python -m zipfile -e docs/evidence/stellar-domain-escrow/history.zip domain-evidence
python -m qualification.stellar_domain_conformance domain-evidence \
  --pins docs/evidence/stellar-domain-escrow \
  --plan qualification/stellar-domain-escrow-plan.json \
  --source ae5d545bee21252937edf42cbe92ed00aa8cbf03 \
  --output implementation-conformance.json
cmp implementation-conformance.json evidence/stellar-genesis-formal/implementation-conformance.json
```
