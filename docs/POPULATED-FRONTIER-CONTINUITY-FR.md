# Récompenses Frontier Capture financées pendant la reprise d’un registre peuplé

[English](POPULATED-FRONTIER-CONTINUITY.md)

Cette campagne sans valeur financière crée deux accords FC-I sur un nouveau registre natif où chaque droit à une récompense est lié à son commanditaire. Deux commanditaires demandent une preuve portable du solde du dernier titulaire inscrit. Ils fixent avant le financement deux seuils distincts. La preuve devra viser un futur point de contrôle, après l’activation gouvernée de Prague et l’agrandissement du stockage applicatif. Un travailleur la produit à partir de l’état restauré. Un observateur sans clé la compare à l’état qu’il reconstruit depuis la genèse.

| Accord | Signataires prévus | Critère signé | Résultat natif |
|---|---|---|---|
| `single-unit` | Commanditaire, travailleur et réviseur 2 | Solde authentifié d’au moins une unité | Le travailleur soumet sa preuve, le réviseur l’approuve et le commanditaire l’accepte. Le séquestre verse 17 unités à worker-2. |
| `two-units` | Commanditaire, travailleur et réviseur 3 | Solde authentifié d’au moins deux unités | Le travailleur soumet le même solde observé d’une unité. Le réviseur signe un verdict négatif. Une fois l’échéance signée dépassée, le commanditaire récupère ses cinq unités. |

Le vérificateur compare la preuve au compte natif du dernier titulaire. Le format canonique doit tenir dans 256 Kio. Une fois le point de contrôle restauré, la vérification de cette preuve dispose de 60 secondes de temps processeur. L’inscription, la restauration et la relecture depuis la genèse font l’objet de mesures distinctes.

## Pièces justificatives et conservation des unités

Le fichier `prospective-frontier.json` présente les mandats, politiques, droits publics, preuve, déclarations, verdicts, références des opérations signées et deux certificats natifs portables. Les sels servant à ouvrir les engagements sont publics. Les clés de signature restent dans le processus de production. La révision Git et les engagements obtenus séparément pour la tête et la politique des témoins identifient l’historique à vérifier.

Avant le changement de moteur, les séquestres des Jobs détiennent 52 unités. Deux nouveaux accords en détiennent 17 et 5, tandis que deux Jobs génériques en détiennent 15 chacun. Le coffre du moteur EVM sortant en détient 29. Les deux changements préservent les 81 unités. Chaque changement reçoit les signatures du quorum de gouvernance et du domaine de révision déjà inscrit. Son descripteur signé engage les deux nouveaux accords et le reçu FC-C historique de RC.5. Les réviseurs des Jobs rendent leur verdict sur la preuve. Ils ne peuvent ni gouverner le moteur ni libérer les fonds seuls.

Le reçu du vérificateur présente les approbations, la transaction native, le descripteur, la constitution, l’engagement envers la politique du réviseur et les validateurs signataires. Il suit les comptes, les contrats natifs, les contrats EVM, les séquestres et le total. Les neuf opérations Frontier coûtent trois unités chacune, soit 27 unités versées au collecteur. Le certificat de remboursement détaille les frais de financement et de résolution. La relecture vérifie aussi les frais de soumission et de révision de l’accord refusé.

L’essai de panne interrompt l’observateur avec SIGKILL juste après le versement de 17 unités. Après réouverture, il retrouve ce paiement et les cinq unités toujours en séquestre. Il refuse de réappliquer le paiement, puis traite la révision défavorable et le remboursement pour atteindre la racine terminale choisie séparément.

## Un essai mesuré à 32 776 comptes

Le producteur local à la révision `6209e9b5a2b7883633975c7bdce39370f7d3068f` a créé 4 719 blocs certifiés. Un vérificateur installé séparément depuis la révision `39cc3a958d71b9fa5482d8c4f95864ba26c052f0` a relu cet historique depuis la genèse et contrôlé de nouveau sa partie finale depuis l’instantané attesté. Trois des quatre gouverneurs et trois des quatre validateurs ont signé chaque changement dans leur rôle respectif. Deux des trois témoins ont signé le point de contrôle de reprise. La vérification historique utilise la date d’émission signée. Une nouvelle observation est nécessaire pour établir la disponibilité actuelle des témoins.

| Observation | Résultat mesuré |
|---|---|
| Hauteurs de financement et de gouvernance | Financements aux blocs 4 704 et 4 705. Prague au bloc 4 706. Stockage et reprise au bloc 4 707. |
| Preuve du titulaire | Compte `member-0032762`, solde de 1 et nonce de 1. La preuve canonique de 85 046 octets a nécessité 1,874 ms de temps processeur après la reprise. |
| Paiement et critère manqué | Versement de 17 unités au bloc 4 716, verdict négatif signé au bloc 4 718 et remboursement de 5 unités au commanditaire au bloc 4 719. |
| Conservation des unités | Avant l’activation, les comptes détenaient 80 502 023 unités, les Jobs 52, l’EVM 29 et les contrats natifs zéro. À la racine terminale, les 80 502 104 unités étaient dans les comptes. |
| Fichiers publics du producteur | 9 065 fichiers totalisant 1 349 354 616 octets, dont 19 segments compressés de certificats. L’entrée historique RC.5 est comptée séparément. Le nouveau dossier de preuve portable occupait 209 802 octets. |
| Durées sur cet hôte | Le producteur a mesuré 1 362,434 s. La commande complète de vérification à froid a pris 271,465 s, avec un pic de mémoire résidente de 481 052 Kio par processus. |
| Reprise après interruption | SIGKILL au bloc 4 716 avec 5 unités encore en séquestre. La réouverture vérifiée a pris 19,409 s après le signal. L’observateur a retrouvé la même racine terminale après 19,684 s. |

Le vérificateur a refusé deux résolutions en double, un paiement substitué, une autre politique et une preuve présentée pour le mauvais point de contrôle. Les 31 tests ciblés et connexes ont réussi à la révision `87d5838`. Le vérificateur versionné a aussi reproduit tous les champs déterministes des reçus d’un historique RC.6 de 31 comptes et d’un historique distinct de 32 776 comptes au format antérieur. Ces mesures proviennent d’un seul essai sur un seul hôte. Les empreintes des reçus, l’engagement de la politique des témoins, les engagements de gouvernance, les payeurs de frais et le point de contrôle terminal figurent dans le [fichier de mesures](evidence/populated-frontier-local-run.json).

## Reproduire les essais

Les [commandes de reproduction](POPULATED-FRONTIER-CONTINUITY.md#reproduction) s’appliquent aux deux langues. Bash, Python 3.12, les dépendances Prague épinglées et libcrypto avec les algorithmes postquantiques requis sont nécessaires. Le producteur doit s’exécuter à partir de la révision Git sélectionnée. Un vérificateur peut s’exécuter depuis une roue Python installée dans un autre répertoire. Le bloc de commandes télécharge le certificat public RC.5 et contrôle son SHA-256 avant extraction.

Les valeurs par défaut inscrivent 32 776 comptes. Ajouter `--initial 21 --next-capacity 24` au tableau Bash `common` pour l’essai à 31 comptes. Les copies locales des deux engagements servent à la répétition. Pour vérifier une archive publiée, choisir sa révision Git, sa tête et l’engagement de sa politique de témoins par une voie indépendante. Une archive RC.6 conserve son format d’origine et sa commande de vérification, sans les options propres à la version 2.

Un administrateur contrôle les clés jetables de cet essai sans valeur financière. La demande commerciale, la valeur économique externe, le contrôle institutionnel indépendant et l’accès durable aux clés du registre peuplé émis en RC.5 restent à établir. Le certificat FC-C conservé provient de RC.5. Les deux nouveaux accords ont été financés avant l’expérience sur une chaîne distincte.
