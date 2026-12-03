# STELLAR GENESIS · Du règlement terrestre aux domaines économiques éloignés

Le registre terrestre désigne le logiciel vérifié, les sites dont l’exploitation indépendante reste à établir et l’autorité responsable d’une activation financière. Le présent modèle étudie une autre question. Quand faut-il exécuter le travail localement, différer les messages et conserver des preuves vérifiables ailleurs pour continuer à produire? Les sept horizons décrivent des conditions techniques. Ils ne fixent ni échéance ni prévision de richesse ou d’adoption.

[English](ARCHITECTURE-EN.md) · [Modèle interactif](model-fr.html) · [Hypothèses modifiables](../../qualification/stellar_genesis/scenarios.json) · [Résultats complets](scenario-results.csv)

## Limites physiques et choix d’architecture

Dans le vide, la lumière parcourt la distance moyenne Terre–Lune en environ 1,282 seconde et une unité astronomique en 499 secondes. À 2,7 au, un aller-retour exige au moins 44,9 minutes, avant la transmission des octets, les files d’attente, les créneaux de contact et la vérification. Une conjonction peut prolonger fortement l’interruption. L’analyse martienne de la NASA décrit, selon la mission, jusqu’à 21 à 23 minutes à l’aller simple et des interruptions de plusieurs semaines. Un reçu local atteste une décision locale. Son effet à distance nécessite les preuves authentifiées de la contrepartie. [Célérité de la lumière, NIST](https://physics.nist.gov/cuu/Constants/Value/c.html) · [Unité astronomique, UAI](https://iau-a3.gitlab.io/res.html#tabs-d1) · [La Lune, NASA](https://science.nasa.gov/moon/facts/) · [Communications martiennes, NASA](https://www.nasa.gov/wp-content/uploads/2024/02/10-2024-architecture-workshop-white-paper-mars-challenges.pdf)

![Délais physiques en aller simple et charge modélisée des liaisons, avec un seuil de saturation à un](capacity-fr.png)

Dans le scénario interplanétaire de charge basse, le trafic entrant représente 5 926 octets/s. La liaison hypothétique de 0,05 Mbit/s, disponible 1 % du temps, offre 62,5 octets/s en moyenne. Le retour du contact ne suffit donc pas à résorber la file. Le groupement des signatures peut réduire les données de protocole. Pour changer le résultat, il faut modifier le trafic, les ressources autorisées localement ou la capacité réellement accessible. Le modèle inclut aussi une référence classique qui traite plusieurs demandes en vol.

## Modéliser séparément activité, énergie et données

Le volume économique journalier résulte du nombre de participants, de leur taux d’activité et du nombre d’opérations par participant actif. Les calculs rendent visibles les opérations distantes, la charge du domaine le plus sollicité, les archives, les engagements cryptographiques, les données scientifiques et le temps minimal pour relire une journée d’historique. Les lots pleins sous-estiment le coût des domaines peu actifs. Chaque copie des données originales entraîne un coût de conservation. La borne de relecture exclut l’authentification, les accès aléatoires, la contention et l’obtention d’ancrages indépendants. Les deux scénarios de chaque horizon sont des hypothèses de travail sans interprétation probabiliste.

Les données scientifiques dépendent du nombre d’instruments, du débit d’échantillonnage et du temps d’activité. La télémétrie industrielle et scientifique peut demeurer hors consensus. Un contrat de service distingue l’identité et l’étalonnage de l’instrument, les droits sur le résultat et l’autorité qui peut déclencher un paiement.

La luminosité solaire nominale de l’UAI est de **3,828 × 10²⁶ W**. Le scénario énergétique intercepte une fraction choisie à une unité astronomique, en fournit 30 % à la charge et suppose que cette puissance livrée finit en chaleur sur le site étudié. Pour une interception intégrale, la surface de collecte projetée atteint 2,812 × 10²³ m². Pour rayonner la seule chaleur de la charge, à une émissivité de 0,9 face à un fond de 3 K, la surface requise est d’environ 2,778 × 10²³ m² à 300 K ou 1,736 × 10²² m² à 600 K. Les pertes à la collecte, les réflexions, les éclipses, les matériaux, le transport, les orbites et la maintenance exigeraient leurs propres modèles. La masse surfacique, le calendrier d’assemblage et le nombre d’opérations par joule servent uniquement à tester la sensibilité. [Constantes nominales, UAI](https://www.iau.org/common/Uploaded%20files/IAUGA2015-Resolution-B3-recommended-nominal-conversion.pdf#page=2) · [Constante de Stefan–Boltzmann, NIST](https://pml.nist.gov/cuu/pdf/wallet_2022.pdf#page=1)

## Horizons de développement

| Horizon | Capacité physique nécessaire | Autorité économique et preuve de transition | Adaptation et décision |
|---|---|---|---|
| GENESIS | Pairs terrestres accessibles, stockage durable et garde récupérable. | Des validateurs, témoins et responsables habilités acceptent séparément un historique récupérable et le rapprochement des montants. | Mettre en service le logiciel sans valeur sur des sites désignés. L’admission financière dispose de ses propres autorisations. |
| PLANETARY | Liens internationaux, fournisseurs distincts, archives vérifiables et réponse aux incidents. | Les exploitants établissent leur indépendance administrative et juridique, les coûts, le quorum et la restauration hors site sous charge représentative. | Étendre les réservations par gouvernance et distribuer les points de contrôle authentifiés. |
| CIVILIZATIONAL | Calcul mesuré, instruments scientifiques, interfaces industrielles sûres et titres durables. | Un participant prouve le financement, le service livré, les droits, l’acceptation et les coûts. Le site conserve son autorité de sécurité. | Régler les résultats vérifiés. Admettre chaque domaine après des essais de disponibilité et de reprise. |
| ORBITAL | Matériel qualifié en vol, contacts intermittents, marges thermiques et opérateur autorisé. | Le site et la contrepartie valident les mesures, les droits, la garde et le comportement en cas d’interruption. | Exécuter les opérations bornées localement. Répéter les pertes de contact et de site avant un pilote physique. |
| INTERPLANETARY | Sites éloignés avec fenêtres de contact mesurées, réserves d’énergie et stockage persistant. | La délégation limite les ressources dépensables. Les décisions conservées doivent se rapprocher au retour de la liaison. | Exiger des preuves sur la liaison réelle, la gouvernance et la reprise avant toute exposition réciproque. |
| STELLAR | Installations industrielles et énergétiques distribuées, collecte, rejet thermique, matières, transport et entretien. | Les exploitants établissent les droits, la production utile et l’économie du système. | Comparer preuves hiérarchiques et archives distribuées aux solutions classiques. La construction physique demeure à démontrer. |
| BEYOND | Sites autonomes séparés, dans le scénario choisi, par des années de propagation. | La succession légitime, la vérification des archives et l’interopérabilité volontaire survivent à la perte d’un exploitant. | Privilégier l’activité autorisée localement. Une obligation distante peut demeurer ouverte indéfiniment. |

Le premier stade exige une demande réelle et des droits d’exploitation vérifiables. Le développement industriel exige des excédents observés après entretien et financement, puis leur réinvestissement effectif. Un pilote orbital exige un site consentant et du matériel qualifié. L’activité interplanétaire ajoute la récupération après isolement prolongé. La coordination stellaire suppose des capacités énergétiques et industrielles démontrées aux stades précédents.

## Transport, engagement et règlement

BPv7 permet de stocker et d’acheminer des messages malgré des interruptions. La RFC 9713 actualise le registre des enregistrements administratifs et la RFC 9758 l’adressage IPN. BPSec définit des services d’intégrité et de confidentialité. Ses contextes par défaut ont des hypothèses cryptographiques symétriques propres. L’application doit encore authentifier le domaine, l’opération, les ressources réservées, la décision durable et les preuves de règlement. L’expiration d’un message ne prouve pas que le bénéficiaire a renoncé au droit associé. Le laboratoire ne qualifie ni un encodage BPv7 sur le fil ni une installation extraterrestre. [BPv7](https://www.rfc-editor.org/info/rfc9171/) · [Types administratifs](https://www.rfc-editor.org/info/rfc9713/) · [Adressage IPN](https://www.rfc-editor.org/info/rfc9758/) · [BPSec](https://www.rfc-editor.org/info/rfc9172/) · [Contextes par défaut](https://www.rfc-editor.org/info/rfc9173/) · [DTN à la NASA](https://www.nasa.gov/communicating-with-missions/delay-disruption-tolerant-networking/)

Trois architectures méritent la comparaison. Un registre central simplifie la reconstruction et exige une autorité joignable pour chaque opération globale. La réplication groupée et en parallèle réduit les échanges synchrones mais exige des archives et un service de récupération. Des domaines dotés de ressources exclusives continuent le travail autorisé pendant une partition, avec le risque de fonds bloqués si une décision disparaît. Un engagement vérifie le contenu présenté. Sa disponibilité exige des copies, des responsables et des essais de restauration.

## Reproduire les calculs

Depuis la racine du dépôt avec Python 3.10 ou ultérieur, exécuter les commandes ci-dessous. Un calcul décimal écrit séparément contrôle tous les champs du modèle rationnel et thermique. La vérification couvre aussi la saturation, les unités et l’indépendance des quantités. Le CSV conserve les fractions exactes. L’absence de durée de rattrapage signale une file qui ne se résorbe pas sous le trafic prévu.

Le calculateur hors ligne affiche quatre chiffres significatifs. Les champs modifiables acceptent zéro ou une valeur de 10⁻³⁰ à 10³⁰. Le modèle en ligne de commande accepte au plus 96 caractères par nombre décimal et des exposants de −80 à 80. Ces bornes encadrent la saisie dans cet exercice numérique.

```sh
python3 qualification/stellar_genesis/model.py --json /tmp/stellar-model.json --csv /tmp/stellar-model.csv
python3 qualification/stellar_genesis/verify_model.py /tmp/stellar-model.json
```

[Critères fixés avant calcul](../../qualification/stellar_genesis/PROSPECTIVE-PLAN.md) · [Reçu de vérification](model-verification.json)

On peut aussi vérifier l’interface hors ligne avec Playwright pour Python et Chromium. Après installation de Playwright, exécuter `python3 qualification/stellar_genesis/verify_portal.py --chromium /chemin/vers/chromium`. Le contrôle couvre les deux langues, les préréglages, le clavier, la taille entière du tampon, la saturation exacte et le rattrapage au retour de capacité.
