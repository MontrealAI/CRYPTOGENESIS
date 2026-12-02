# Public testnet capabilities · Capacités du réseau d’essai public

[English](#english) · [Français](#français) · [Release assets / Téléchargements](https://github.com/MontrealAI/CRYPTOGENESIS/releases)

## English

**GO for local use with valueless units.** Choose a task below and verify it from the candidate source. The English and French public explorer shows Network 001 at its archived height of two, captured on one workstation. The other histories in this guide are separate, disposable experiments. Financial activation, production custody and commercial operation each retain their own NO-GO.

| Capability | What the public software or experiment establishes | What remains open |
| --- | --- | --- |
| SOVEREIGN Ω | Verify the recorded ledger, payer and sponsor authorizations, authenticated balances and custody recovery. A continuity test carries a native history across reviewed changes in the signature construction, consensus and storage. Disconnected requests can be checked and forwarded after reconnection. | A disconnected signature does not confer finality. Independent administration, durable key custody and recovery on the intended topology still need commissioning. |
| SOVEREIGN COMPUTE Ω | The opt-in Linux profile runs isolated Wasm under the pinned engine. Jobs can be funded, reviewed, disputed, settled and refunded. The separate Prague adapter has its own pinned dependencies. | Limit conclusions to the execution profile, code and workload actually tested. Runtime qualification for financial use has separate requirements. |
| Ω ASSETS | Sealed descriptions bind digital identity, capabilities and licence terms. Native purchases and metered Jobs record the fee, operating rights, accepted quantity, payout and refund. A local catalogue test certified 129 registrations of distinct operating scopes on one meter and verified the last entry on page nine. | Legal title, off-chain delivery, customer independence and asset value require evidence outside the ledger. |
| FRONTIER Ω and productive work | Two public meter days supply a reproducible task. The first day’s 96 quarter-hour bins sum to 1,504,820 W·min. The successor checks 93 rolling one-hour windows on the second day and finds a peak of 290,368 W·min at 20:30. A separate SQLite calculation from raw minutes agrees. An 11-block local history links the work, licence, settlement and successor. | SQLite alone can produce the same numerical answer. The native history adds a verifiable rights and settlement record. Physical dispatch, avoided costs, third-party sales and field performance have not been demonstrated. |
| Native SOV policy and audits | A valueless enrollment supplies its own finite ceiling, treasury, contribution limits and vesting policy. Replay checks funded obligations, conservation and fee routing from an independently pinned native head. Activity reports distinguish reserve and sponsored funding from reviewed external activity. | No production parameter or financially valuable allocation is authorized by this candidate. Arm’s-length demand and actual validator cost coverage require independent economic evidence. |
| Additional economic mechanisms | A synthetic stock-count service produced the same 34 results across 55 delegated native blocks, a separate 53-block direct-holder run and a conventional signed invoice. Licensed operation cost 40,908 test base units with delegation including enrollment and revocation, and 40,902 with the holder signing. The conventional invoice used zero native fees. | External payment processing costs remain unmeasured. An invoice, an internal payment and a funded market are different facts. |

The public economic study compares reserve release, issuance, fees and service contracts. Its transparency table defines account circulation, custody exclusions and the evidence needed for external revenue. [Monetary research and independent supply audit](MONETARY-RESEARCH-EN.md)

### Install, check and replay

1. After the release’s hosted checks pass, select the candidate on GitHub Releases. Earlier evidence releases and archived wallet branches keep their own version identities. Match the exact 40-character source revision in `provenance.json` to the release and check downloaded assets against the published `SHA256SUMS`. Obtain independently trusted release information for authentication. The documentation ZIP contains guides and the static explorer. Use the **source archive** for Python modules, tests and research fixture files.
2. On Linux or macOS, the basic verifier needs Python 3.12+, OpenSSL 3.5+ and libsodium. From the extracted source run the first two commands below. Use an isolated Linux environment with the optional Compute package, the operating system’s Bubblewrap and libseccomp for the strict worker tests. Archive-witness tests also import the Python cryptography package pinned in the commands below. A skipped worker test is outside that run’s coverage.
3. Choose the separate Linux wallet archive, macOS evaluation ZIP or Windows x64 evaluation ZIP for its platform. The validator executable and container are Linux amd64 builds. Check exact platform evidence before installing. [Wallet installation](WALLET-EN.md) · [Validator image inventory](VALIDATOR-IMAGE-SBOM.md)

```sh
python -m cryptogenesis doctor
python -m cryptogenesis verify explorer/ledger.jsonl

# From source, in a Linux virtual environment with the system prerequisites
python -m pip install '.[compute,witness]'
python -m unittest -v tests.test_monetary_institution tests.test_graph_catalogue
python -m unittest -v tests.test_public_protocol_continuity
```

To audit a native trial, supply the original genesis, seals and an independently authenticated file with the chain ID, height, tip and state root. The monetary auditor checks native conservation and awards. The second command classifies activity and keeps claims about external payment separate.

```sh
python -m cryptogenesis.monetary_audit "$HISTORY/genesis.json" "$HISTORY/seals" --pins "$TRUSTED_PINS"
python -m cryptogenesis.monetary_activity "$HISTORY" --pins "$TRUSTED_PINS"
```

For the meter experiment, stage the individually pinned HARNESS components first. Use a fresh output directory for `run` and independently retain the terminal pins before using `verify`. A reviewer who receives the archive and its pins exclusively from one producer can check consistency but still needs a separate trust channel to identify the intended chain. [Study procedure and retention](PRODUCTIVE-FRONTIER.md) · [Stage the upstream files](EVOLUTION-RESEARCH.md#reproduce-the-construction-and-transfer) · [UCI data and licence](https://doi.org/10.24432/C58K54)

```sh
python -m qualification.productive_native run "$NEW_HISTORY" --harness "$PINNED_HARNESS"
python -m qualification.productive_native verify "$HISTORY" --harness "$PINNED_HARNESS" --pins "$TRUSTED_PINS"
```

Run the stock-count comparison from source with an unused output directory. The verifier checks the native histories and the signed invoice against the same work. External receipt and processor costs remain separate.

```sh
python -m qualification.public_commerce run "$NEW_COMMERCE_HISTORY"
python -m qualification.public_commerce verify "$COMMERCE_HISTORY" --pins "$TRUSTED_PINS"
```

**Contribution 0001 is open.** Local replay reconstructed five signed histories spanning 39 blocks and exercised six adverse controls. The zero-budget volunteer work order still needs an enrolled, independently administered reviewer and signed verdict. The CPU verification-architecture preflight checked 256 controlled complete-information cases. Its two-GPU experiment requires the specified hardware and remains pending. [Issue #5](https://github.com/MontrealAI/CRYPTOGENESIS/issues/5) · [Signed work order and submission](SOVEREIGN-CONTRIBUTION-GENESIS.md) · [CPU study and GPU protocol](AUTOGENESIS-VERIFICATION-ARCHITECTURES.md) · [Archived sources and prior evidence releases](PUBLIC-RESEARCH-LINEAGE.md)

## Français

**GO pour la recherche locale avec des unités sans valeur.** Choisissez une tâche ci-dessous et vérifiez-la depuis le code source de la version candidate. L’explorateur public bilingue présente le réseau 001 au deuxième bloc, archivé sur une seule machine. Les autres historiques décrits ici proviennent d’essais distincts et jetables. L’activation financière, la garde en production et l’exploitation commerciale restent chacune en NO-GO.

| Capacité | Ce que le logiciel ou l’essai public établit | Ce qui reste à établir |
| --- | --- | --- |
| SOVEREIGN Ω | Vérifiez le registre archivé, les autorisations de l’expéditeur et du parrain, les soldes authentifiés et la récupération des clés. Un essai maintient l’historique natif lors de changements approuvés touchant les signatures, le consensus et le stockage. Une demande hors ligne peut être vérifiée et transmise après reconnexion. | La signature hors ligne ne confère pas la finalité. L’administration indépendante, la garde durable des clés et la reprise sur l’infrastructure visée restent à qualifier. |
| SOVEREIGN COMPUTE Ω | Le profil Linux facultatif exécute Wasm en isolation avec la version imposée du moteur. Un mandat peut être financé, examiné, contesté, réglé et remboursé. L’adaptateur Prague possède ses propres dépendances fixées. | La portée d’un essai dépend du profil, du code et de la charge observés. L’exploitation financière du moteur exige une qualification distincte. |
| Actifs Ω | Une description scellée engage l’identité numérique, les capacités et la licence. Les achats et les mandats mesurés inscrivent les frais, les droits d’exploitation, la quantité acceptée, le paiement et le remboursement. Un essai local a certifié 129 inscriptions de portées distinctes pour un même compteur et vérifié la dernière entrée à la neuvième page. | Le titre juridique, la prestation hors chaîne, l’indépendance du client et la valeur de l’actif exigent des justificatifs externes. |
| FRONTIER Ω et travaux productifs | Deux journées de données publiques permettent de vérifier le même travail. Les 96 quarts d’heure du premier jour totalisent 1 504 820 W·min. Sur les 93 fenêtres d’une heure du deuxième jour, le maximum atteint 290 368 W·min à 20 h 30. SQLite retrouve les résultats depuis les minutes brutes. Un historique local de 11 blocs relie le travail, la licence, le règlement et le successeur. | SQLite suffit pour le calcul. Le registre apporte une preuve des droits et du règlement. L’essai ne démontre ni pilotage physique, ni économies réalisées, ni vente à un tiers, ni performance sur le terrain. |
| Politique monétaire et audits SOV | Chaque genèse d’essai fixe son plafond, sa trésorerie, ses limites de financement et ses règles d’acquisition progressive. Le rejeu vérifie les obligations financées, la conservation et les frais depuis une tête authentifiée. Les rapports distinguent les fonds de la réserve, les fonds parrainés et l’activité externe documentée. | Cette version n’autorise aucun paramètre de production ni aucune dotation ayant une valeur financière. La demande de clients indépendants et la couverture des coûts des validateurs restent à établir. |
| Autres mécanismes économiques | Un inventaire synthétique a produit les mêmes 34 résultats sur 55 blocs avec délégation, sur un essai distinct de 53 blocs signé par le titulaire et avec une facture conventionnelle signée. L’usage sous licence a coûté 40 908 unités de base d’essai avec délégation, inscription et révocation comprises, et 40 902 avec la signature directe du titulaire. La facture a coûté zéro frais natifs. | Les coûts du traitement externe du paiement restent inconnus. Une facture ou un paiement interne ne démontre pas l’existence d’un marché financé. |

L’étude économique publique compare les réserves, l’émission, les frais et les contrats de disponibilité. Son tableau de transparence précise les exclusions du calcul de la circulation et les preuves nécessaires pour attribuer des recettes à des clients externes. [Étude monétaire et audit indépendant de l’offre](MONETARY-RESEARCH-FR.md)

### Installer, contrôler et rejouer

1. Après la réussite des contrôles hébergés de cette version, sélectionnez la version candidate dans GitHub Releases. Les anciennes publications de preuves et les branches archivées du portefeuille conservent leurs propres références. Comparez la révision complète de 40 caractères dans `provenance.json` à celle de la publication, puis vérifiez les fichiers téléchargés avec `SHA256SUMS`. Pour authentifier la publication, obtenez les informations de confiance par un canal indépendant. Le ZIP de documentation contient les guides et l’explorateur statique. Utilisez **l’archive du code source** pour les modules Python, les essais et les données de recherche.
2. Sous Linux ou macOS, le vérificateur de base exige Python 3.12 ou ultérieur, OpenSSL 3.5 ou ultérieur et libsodium. Dans le répertoire décompressé, exécutez `python -m cryptogenesis doctor`, puis `python -m cryptogenesis verify explorer/ledger.jsonl`. Pour les essais stricts, installez l’option `.[compute]` dans un environnement Python Linux isolé ainsi que Bubblewrap et libseccomp. Les essais des témoins d’archive utilisent aussi le profil Python `witness` et ses dépendances aux versions fixées. Exécutez les deux commandes `unittest` présentées ci-dessus. Un essai ignoré indique une portion non couverte.
3. Choisissez l’archive Linux du portefeuille ou le ZIP d’évaluation macOS ou Windows x64 selon votre plateforme. L’exécutable et le conteneur du validateur ciblent Linux amd64. Consultez les preuves de qualification correspondant à votre plateforme. [Installation du portefeuille](WALLET-FR.md) · [Inventaire du conteneur](VALIDATOR-IMAGE-SBOM.md)

Pour les deux commandes d’audit ci-dessus, `HISTORY` désigne le répertoire contenant la genèse et les certificats. `TRUSTED_PINS` désigne le fichier dont vous avez authentifié indépendamment l’identifiant de chaîne, la hauteur, la tête et la racine d’état. Pour l’essai sur données électriques, préparez les composants HARNESS aux empreintes fixées. `run` écrit dans un nouveau répertoire. `verify` rejoue l’archive avec ces composants et les engagements obtenus séparément. [Procédure de l’étude](PRODUCTIVE-FRONTIER.md) · [Préparation de HARNESS](EVOLUTION-RESEARCH.md#reproduce-the-construction-and-transfer) · [Données publiques et licence](https://doi.org/10.24432/C58K54)

Reproduisez la comparaison d’inventaire avec `python -m qualification.public_commerce run "$NEW_COMMERCE_HISTORY"` dans un répertoire neuf. La commande `python -m qualification.public_commerce verify "$COMMERCE_HISTORY" --pins "$TRUSTED_PINS"` vérifie les historiques natifs et la facture signée pour la même prestation.

**Le mandat 0001 demeure ouvert.** Le rejeu local a reconstruit cinq historiques signés totalisant 39 blocs et exercé six contrôles défavorables. Le mandat bénévole, dont le budget est nul, attend toujours un réviseur inscrit et administrativement indépendant ainsi que son verdict signé. Le contrôle préliminaire sur CPU a vérifié 256 cas contrôlés à information complète. L’essai à deux GPU reste en attente des équipements spécifiés. [Billet nº 5](https://github.com/MontrealAI/CRYPTOGENESIS/issues/5) · [Mandat signé et dépôt du verdict](SOVEREIGN-CONTRIBUTION-GENESIS.md#français) · [Étude sur CPU et protocole GPU](AUTOGENESIS-VERIFICATION-ARCHITECTURES.md) · [Branches archivées et anciennes publications](PUBLIC-RESEARCH-LINEAGE.md)

## Successor capacity evidence / Capacité du successeur

The successor register documents signed native histories, operating limits and separately measured projections. Le registre du successeur présente les historiques natifs signés, les limites d’exploitation et les projections mesurées séparément. [English](STELLAR-SCALE.md) · [Français](STELLAR-SCALE-FR.md)
