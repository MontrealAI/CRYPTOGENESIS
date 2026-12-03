# Capacité et continuité du logiciel d’essai sans valeur financière

[English](STELLAR-SCALE.md) · [Matrice de qualification publique](PUBLIC-TESTNET-MATRIX.md) · [Mesures](../evidence/stellar-scale/measurements.json)

Les expériences du successeur utilisent des jeux de données publics. Elles ont été menées sur un seul hôte Linux sous une seule administration. Un budget par requête protège un service pouvant traiter de nombreuses requêtes successives. Modifier la capacité globale de l’état canonique exige une migration qui préserve les droits existants et les engagements en cours.

## Les sept limites

| Exigence | Réalisation et capacité mesurée | Comportement à saturation et prochaine qualification |
|---|---|---|
| SS-01 · 128 mandats historiques | L’archive conserve les identités après paiement ou expiration. Une augmentation signée de la réservation a permis d’ouvrir 129 mandats natifs financés simultanément. Une application Prague financée séparément a réservé 4 097 engagements simultanés d’une unité chacun dans un arbre de Merkle qui authentifie aussi la somme. Deux demandes ont été réglées après double examen. À l’échéance, les 4 095 unités restantes ont été remboursées. Le rejeu a vérifié 4 097 preuves d’inclusion et 18 blocs certifiés. | La table active de la réserve d’origine reste limitée à 256 pages de 16. Le fonds applicatif a sa propre garde et ses propres autorisations. Ce déploiement accepte jusqu’à 8 192 positions par fonds et 32 premières décisions simultanées. La migration gouvernée des engagements de la réserve vers un autre mécanisme d’écriture reste à qualifier. |
| SS-02 · 48 transitions | Le registre regroupe 16 transitions dans un point de contrôle qui engage son prédécesseur. Un rejeu des 65 renouvellements signés de preuves a retrouvé 64 entrées archivées et une entrée active. Un reçu portatif de 30 022 octets reproduit le quatrième segment. | Le vérificateur refuse un segment tronqué, réordonné ou remplacé. Il utilise deux ancrages obtenus séparément. Le profil autorise 24 emplacements actifs. Quatre remplacements techniques réels ont été exercés dans une campagne distincte, en cryptographie, consensus, stockage et réseau. |
| SS-03 · 128 capacités | La pagination native avait déjà retrouvé 129 actifs enregistrés. L’index sur disque reconstruit les descriptions scellées à une tête certifiée. Neuf partitions autonomes sur disque ont servi les 129 enregistrements à partir du même point de contrôle. Deux voisins authentifiés encadrent chaque page et prouvent également l’absence d’un nom. Une projection distincte a porté sur 16 384 liaisons. | Une page contient au plus huit résultats. Le point de contrôle auxiliaire doit être reproduit et conservé séparément. La vérification des dépendances explicites utilise les droits natifs au même ancrage et refuse la révocation. La recherche sémantique distribuée, l’index interdomaines et les garanties de disponibilité restent à qualifier. |
| SS-04 · 32 étapes d’agent | Le graphe de mission historique conserve sa borne. Les mandats économiques persistants consignent les actions, le cumul, la révocation et l’échéance. Une campagne native a reconstitué 34 étapes d’une opération en 55 blocs certifiés. Une campagne structurelle a reconstitué 1 025 étapes en 65 sessions bornées. Une charte hiérarchique du propriétaire a regroupé deux mandats d’approvisionnement et deux délégataires signataires sous une limite cumulative. La composition en lecture seule a exécuté 40 étapes du même plan à une tête fixe. | Un mandat épuisé ou une source modifiée nécessite une nouvelle décision. La composition en lecture seule n’accorde aucun pouvoir de dépenser. Les hiérarchies étendues de mandats financiers autonomes restent à qualifier. |
| SS-05 · 1 024 comptes | La première campagne a certifié 1 027 comptes. Le registre en arbre a ensuite certifié 32 776 comptes financés et conservé un mandat préfinancé pendant les extensions. Une projection séparée a porté sur 131 073 comptes synthétiques. | La réservation signée borne l’admission. Chaque validateur conserve l’état localement. Les allocations de mémoire, l’indisponibilité et la reprise sous charge restent à qualifier à chaque nouvelle capacité. [Registre natif](NATIVE-ACCOUNT-STATE-FR.md) |
| SS-06 · 48 contrats | Les réservations de stockage signées remplacent la limite de compatibilité dans un profil optionnel. L’historique public a enregistré 129 contrats distincts et exercé le 129e. Un historique de 71 blocs a porté la réservation de 48 à 64 contrats avec le quorum et un réviseur distinct. Un séquestre de 15 unités a été conservé, puis réglé. Sur deux paiements signés qui utilisaient le même nonce entre des partitions, un seul a abouti. Le profil physique étendu réserve au maximum 160 pages applicatives. L’observateur a projeté séparément 4 097 contrats synthétiques. | Le contrat doit réserver assez d’espace pour son développement. Chaque moteur et chaque extension doivent préserver les obligations actives. Un index auxiliaire n’ajoute aucun contrat à l’état canonique. |
| SS-07 · Huit appels imbriqués | Deux programmes Wasm certifiés ont exécuté huit niveaux synchrones et refusé le neuvième. Un plan en lecture seule a exécuté 40 étapes en cinq pages et a repris après la seizième. Sur un [historique Prague distinct](PRAGUE-SYNCHRONOUS-FRAMES.md), un contrat de qualification autorisé a validé des transactions à 9, 10 et 12 niveaux synchrones. L’appel à 12 niveaux a produit 24 événements ordonnés. Les six appels refusés ont préservé l’état applicatif sans laisser d’événement. | Wasm conserve sa limite de huit niveaux synchrones. Son plan en lecture seule fixe le code, l’époque, les dépendances, la racine d’état et le budget d’exécution. Toute page incomplète est rejetée. Le contrat Prague limite chaque transaction à douze niveaux dans le budget de gaz autorisé. La réentrance entre contrats distincts et les mutations Wasm plus profondes nécessitent une qualification séparée. |

Consultez les [révisions sources](STELLAR-SOURCE-REPLAY.md), les [sept campagnes de qualification](STELLAR-QUALIFICATION.md), l’[historique durable des mandats](COMMISSION-ARCHIVE-INDEX.md) et le [financement préalable des mandats](COMMISSION-POOL.md). Deux messages natifs de réviseurs pour régler une unité d’essai ont coûté 220 006 unités selon le barème Prague testé. SQLite a reproduit les 17 décisions signées.

### Exécution des paiements natifs

Le registre à finalité soutenue isole les fiches de compte avant de modifier les soldes ou les nonces. Il réutilise l’empreinte d’une page seulement si la page entière contient les mêmes fiches dans le même ordre. Une inscription peut déplacer les limites de page. Lors d’une restauration, le registre copie les fiches reçues avant de les placer dans le cache. La racine d’état signée et les preuves publiées suivent le format canonique existant.

L’ancien profil en pages plafonnait à 32 768 comptes. Le [registre en arbre](NATIVE-ACCOUNT-STATE-FR.md) successeur exige une autorisation du quorum et une évaluation distincte pour chaque extension. La [matrice de qualification](CIVILIZATION-READINESS-FR.md) distingue l’historique natif, la projection synthétique et les conditions de reprise du service.

## Utiliser les outils

Installez les dépendances Compute du réseau d’essai. Obtenez par une publication ou un témoin de confiance la genèse, la hauteur, l’empreinte du bloc et la racine d’état. Deux reproductions sous la même administration démontrent la reproductibilité technique. Une vérification institutionnellement indépendante exige un autre opérateur.

- **Recherche par nom exact.** Construisez une base immuable par tête native. Une description scellée manquante interrompt la construction. Reproduisez le point de contrôle avant de vérifier une réponse distante. La preuve lie le nom recherché, le contrat précédent, les résultats contigus et les voisins. Une partition contient ses enregistrements et les témoins adjacents. Son opérateur peut répondre si le premier résultat appartient à son intervalle. Pour les licences et les dépendances transitives explicites, vérifiez les preuves natives à la même tête. Une licence révoquée échoue. Le champ de qualification précise si un mandat accepté justifie l’actif.

```sh
python -m sovereign_compute.capability_index build HISTORY PINS.json DESCRIPTIONS catalogue.sqlite checkpoint.json
python -m sovereign_compute.capability_index partition catalogue.sqlite checkpoint.json first-range.sqlite 0 16
python -m sovereign_compute.capability_index find catalogue.sqlite checkpoint.json hourly-cap-3225-w answer.json
python -m sovereign_compute.capability_index verify trusted-checkpoint.json hourly-cap-3225-w answer.json
python -m sovereign_compute.capability_index rights GENESIS.json PINS.json "$TARGET_ASSET" "$PRINCIPAL_ID" native-proofs.json
```

- **Archive d’évolution.** Obtenez les deux ancrages par un rejeu distinct ou un canal de confiance. L’extraction authentifie les preuves de finalité jusqu’à la tête voulue. Le reçu vérifie un groupe fermé de 16 entrées et son numéro de segment. Le reçu ne confère aucun pouvoir de modification.

```sh
python -m cryptogenesis.evolution_receipt export HISTORY PINS.json segment.json endpoints.json 4
python -m cryptogenesis.evolution_receipt verify segment.json trusted-endpoints.json
```

- **Composition en lecture seule.** Chaque maillon engage l’adresse, le code, l’époque, l’opération, deux arguments constants, les dépendances, le budget de calcul et le maillon suivant. Le premier argument de l’appel provient du résultat précédent. Le démarrage fixe l’entrée, la racine du plan et les budgets cumulatifs. Conservez séparément l’empreinte du point de contrôle. Le vérificateur refuse un autre état, une étape substituée ou un budget épuisé. Rejouer une page de lecture demeure sans effet monétaire.

```sh
python -m sovereign_compute.query_continuation start HISTORY PINS.json start.json checkpoint.json
python -m sovereign_compute.query_continuation advance HISTORY PINS.json page.json next.json --expected "$RETAINED_CHECKPOINT"
python -m qualification.stellar_composition certify NEW_COMPOSITION_DIRECTORY
python -m qualification.stellar_composition verify NEW_COMPOSITION_DIRECTORY --pins TRUSTED_PINS.json
```

## Mesures et solutions conventionnelles

À chaque taille, 45 requêtes couvraient le premier nom, le dernier et un nom absent. Pour 129 actifs certifiés, la médiane était de **0,405 ms** pour produire et vérifier localement la preuve, de **0,172 ms** pour une vérification portative et de **0,021 ms** pour SQLite. Pour 16 384 liaisons synthétiques, ces médianes étaient de **1,424 ms**, **0,703 ms** et **0,043 ms**. SQLite réutilisait une connexion. Le générateur ouvrait un instantané en lecture seule à chaque demande. La plus grande base occupait **12 713 984 octets**. Ces projections ne sont pas des inscriptions sur un réseau actif.

Quatre validateurs mTLS locaux ont accepté et finalisé des paiements de 2, 4 ou 8 comptes concurrents. Dans le premier essai à huit expéditeurs, la série de blocs individuels a pris **17,798 s** et le lot complet **3,268 s**. Le certificat comptait au plus **717 675 octets**. Le p95 d’un si petit échantillon correspond à sa valeur la plus élevée. La comparaison SQLite utilise une écriture durable avec vérification des débits, frais et numéros de séquence. Les mesures distinguent l’admission, la finalité, le temps processeur, la vérification et le stockage. Les tailles de messages ne mesurent pas tout le trafic TLS. L’instrumentation disponible ne fournit ni énergie attribuable, ni facture indépendante d’exploitation. L’essai n’a enregistré aucun client payant ni revenu externe.

```sh
python -m qualification.stellar_discovery catalogue.sqlite checkpoint.json
python -m qualification.stellar_evolution NEW_EVOLUTION_DIRECTORY
python -m qualification.stellar_payments 8
python -m qualification.stellar_limits > named-limits-and-cardinality.csv
```

## Autres limites d’exploitation

| Domaine | Comportement et conditions d’évolution |
|---|---|
| Consensus, gouvernance et réseau | Les comités inscrits comptent quatre ou sept membres. Une perte de quorum arrête la finalisation. Une partie déconnectée peut conserver une intention et vérifier ses droits existants. Le règlement final attend le quorum canonique. Les partitions prolongées et les domaines indépendants nécessitent leurs propres essais. |
| Format, interfaces et compteurs | Le format canonique limite le document à 2 Mio, la profondeur à 24 et la valeur absolue des entiers à 63 bits. Un bloc accepte au plus 64 transactions. Les dépassements échouent. Un changement de format exige une migration des engagements signés. |
| Files, historique et reprise | Une admission dispose de 1 024 places d’attente et huit travailleurs. Les 32 reçus récents complètent l’archive certifiée. Une saturation renvoie le travail au client. Le rejeu complet exige les octets originaux ou reconstruits des certificats. |
| Exploitation économique | Le profil Prague borne l’état EVM local à 16 comptes et une exécution à 2 000 000 unités de gaz. Les instruments, mandats et séquestres ont leurs propres réservations. Un paiement interne ne mesure pas la demande externe. Le SOV ne donne pas de droit implicite aux revenus d’une entreprise. |
| Logiciel, matériel et indépendance | Python, Wasmtime, SQLite et les fournisseurs cryptographiques inscrits sont des dépendances actuelles. Les remplacements nécessitent un rejeu comparable et une décision autorisée. La production exige également une garde et une reprise administrées indépendamment. |

L’inventaire a recensé les 1 062 fichiers suivis à la révision indiquée. Il examine 725 sources et configurations, dont 528 fichiers Python, 83 documents JSON, 106 autres sources ou configurations, sept manifestes de dépendances et un binaire Wasm. C, JavaScript, Go, Rust, Solidity, Vyper, WAT, GitHub Actions et systemd sont représentés. Cette révision ne contient aucune source TypeScript. Les 337 pièces exclues sont identifiées avec leur objet Git. Parmi 2 080 observations possibles, 1 492 nécessitent une interprétation humaine. Une largeur de signature ou une assertion de forme ne constitue pas en soi une limite à l’activité économique. L’énergie, la mémoire disponible et le délai de propagation exigent des mesures sur le déploiement. [Inventaire](../evidence/stellar-scale/source-limits.csv) · [Couverture et exclusions](../evidence/stellar-scale/source-coverage.json)

Le lecteur de genèse conserve sa borne initiale de 1 024 comptes même si des inscriptions signées peuvent ensuite porter le total à un niveau supérieur. La production actuelle d’un instantané matérialise et trie les collections globales. Son remplacement doit préserver les identités, le séquestre, les nonces et les racines sans autoriser de débit. Le format des instructions et le codage des messages ont leurs propres limites. Les ressources par connexion et par bloc restent bornées. Une liaison TLS transporte les messages, et le quorum canonique assure la finalité. Cette campagne établit les enveloppes mesurées. L’exploitation à l’échelle stellaire, la viabilité économique indépendante et la finalité interplanétaire restent à qualifier.
