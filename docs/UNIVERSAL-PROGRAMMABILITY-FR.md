# SOVEREIGN COMPUTE Ω · Programmabilité universelle

[English](UNIVERSAL-PROGRAMMABILITY.md) · [Registre d’acceptation](../qualification/universal-programmability.json)

Les développeurs autorisés peuvent déployer tout code d’application valide dans un environnement d’exécution admis. La gouvernance constitutionnelle admet les environnements. Le déploiement d’une application suit l’autorisation postquantique native du développeur, les règles de validation de l’environnement et son budget de ressources. Les profils d’essai sans valeur comprennent Wasmtime isolé et l’adaptateur Prague fondé sur les spécifications Ethereum de la couche d’exécution.

## Construction d’un modèle universel

Le modèle abstrait fournit un ruban persistant extensible, une représentation d’adresse extensible pour l’indexer, une table de transitions finie et une suite autorisée d’appels bornés. Chaque appel peut exécuter au moins un pas simulé. Le modèle possède une case vide, un ruban bidirectionnel ainsi qu’un état de contrôle et une position de tête conservés.

L’exemple met en œuvre le même interprète en C/Wasm et Solidity/Prague. Les positions non négatives correspondent aux indices pairs et les positions négatives aux indices impairs. Chaque indice désigne une des 31 cases à deux bits d’un mot. Un mot absent représente des cases vides. Pour chaque couple composé de l’état de contrôle et du symbole lu, la transition indique le symbole à écrire, un déplacement unitaire et le prochain état. L’état zéro termine le calcul.

La configuration initiale encode celle de la machine de Turing déterministe choisie. Un pas simule sa transition sur la case, la tête, le compteur et l’état. Par récurrence, toute suite finie de pas produit la même configuration. Les appels certifiés conservent la configuration et permettent de reprendre le calcul. Dans le modèle abstrait, le ruban et les coordonnées extensibles représentent toute configuration finie d’une machine de Turing universelle. Les exemples exécutables vérifient la règle de simulation sur les instructions admises et l’extension persistante sur plusieurs transactions.

Les programmes déployés ont des coordonnées de taille finie et des budgets de stockage, de gaz, de carburant, de sortie et de profondeur d’appel. Le ruban extensible est une hypothèse mathématique. Le programme respecte la réservation réelle du profil et peut exiger un profil successeur autorisé ou une autre représentation quand son état de travail grandit.

## Reproduire la qualification sans valeur financière

Utiliser Linux, Git, Python 3.12+, OpenSSL 3.5+, libsodium, libseccomp et Node 24. Sélectionner la révision examinée et des répertoires de sortie neufs. Les compilateurs sont Solidity 0.8.30, Vyper 0.4.3 et Zig 0.15.2. Les programmes et leurs octets compilés sont versionnés avec leurs ABI.

```sh
python -m pip install -r sovereign_compute/prague-requirements.txt
python -m pip install -r qualification/prague/toolchain/compilers.txt
npm ci --ignore-scripts --no-audit --no-fund --prefix qualification/prague/toolchain
node qualification/prague/build.cjs qualification/prague/toolchain/node_modules universal
node qualification/prague/build.cjs qualification/prague/toolchain/node_modules splitter
python -m sovereign_compute.wasm_tool --compiler /path/to/zig qualification/prague/universal_tape.c /tmp/universal_tape.wasm
cmp /tmp/universal_tape.wasm qualification/prague/universal_tape.wasm
python -m qualification.prague.build_vyper /path/to/vyper /tmp/variance-vyper.json
cmp /tmp/variance-vyper.json qualification/prague/variance-vyper.json
git diff --exit-code -- qualification/prague/universal-tape-solidity.json qualification/prague/payment-splitter-solidity.json
python -m qualification.universal_compute certify runs/universal-compute
python -m qualification.universal_compute verify runs/universal-compute --head /path/to/retained-head.json > /tmp/universal-verification.json
python -m qualification.universal_tooling runs/universal-compute --verification /tmp/universal-verification.json
```

Conserver l’empreinte de tête `head.json` séparément de l’historique à vérifier. Le vérificateur rejoue les certificats natifs, contrôle la conservation à chaque hauteur et compare chaque tranche observée à un modèle indépendant de ruban. La machine Busy Beaver publiée à deux états s’arrête après six pas et marque quatre cases. Un second programme avance de 68 pas et alloue cinq mots persistants en quatre appels. Un séquestre de 29 unités natives d’essai est lié au résultat du premier programme et à son bénéficiaire inscrit. Les échecs d’exécution consomment le numéro de séquence et les frais prévus, puis annulent l’état applicatif provisoire.

La même campagne compile le contrat `PaymentSplitter` d’OpenZeppelin 4.9.6 sans modifier le code source indépendant. Le contrat est déployé avec deux alias natifs inscrits et une répartition de 1 pour 2. Le financement de 39 unités natives d’essai donne des crédits vérifiés de 13 et 26 unités. Le contrat refuse un bénéficiaire absent de la liste et un second versement. Le solde verrouillé atteint zéro. Le chemin source, les empreintes des imports, le verrou de dépendances et la licence MIT identifient précisément le code d’origine. [Version d’origine](https://github.com/OpenZeppelin/openzeppelin-contracts/tree/v4.9.6) · [Licence](../qualification/prague/toolchain/OPENZEPPELIN-LICENSE.txt)

| Outil ou interface | Parcours pris en charge |
| --- | --- |
| Solidity, C via Zig et Vyper | Compiler les programmes versionnés, comparer les octets, préparer les appels natifs signés et lire les résultats certifiés. Les sélecteurs ABI Solidity et Vyper et les lectures statiques utilisent les exemples fournis. |
| `native_sdk.proposal` et portefeuille SOVEREIGN | Construire et contrôler les intentions natives de déploiement, d’appel, de mise à niveau et d’exécution Prague. La tête certifiée, le signataire, les frais, le code et les ressources lient l’autorisation. |
| ethers 6.15.0 | Encodage et décodage ABI, lecture du code, des soldes et du stockage, et appels sur l’interface de la boucle locale. Configurer `batchMaxCount: 1` et fournir un alias natif comme `from`. |
| Foundry 1.3.1 | L’essai de compatibilité vérifie `cast block-number` et `cast rpc eth_call`. La commande typée `cast call` demande `eth_getTransactionCount`, hors périmètre de l’interface du point de contrôle. |
| Hardhat 3.0.0 | L’essai utilise un fournisseur HTTP générique et vérifie `eth_blockNumber`, `eth_getCode` et `eth_call`. Les données de blocs Ethereum, les filtres de journaux et l’envoi de transactions brutes retournent une méthode indisponible. |
| Yul, Rust et C++ | Leurs parcours de compilation et de déploiement restent à qualifier séparément. |

## Compatibilité exacte des environnements

| Domaine | Périmètre qualifié et particularités |
| --- | --- |
| Instructions et précompilés Prague | Le profil à lectures ciblées concorde avec l’adaptateur antérieur et EthereumJS sur 56 messages, dont 45 projections couvrant les sept précompilés BLS12-381 d’EIP-2537 et onze messages Solidity et Vyper. Une exécution distincte des tests d’état EELS vérifie les 45 racines Ethereum d’origine. Les comparaisons certifiées couvrent aussi la création, les effets sur les soldes, le gaz, les événements, le stockage et les échecs. Le ruban qualifie une adresse CREATE2 interne. Les essais d’appels couvrent les appels imbriqués, délégués et statiques. La conformité de la fourche entière reste à qualifier. |
| Création et appels | Les messages natifs véhiculent le code d’initialisation ou les octets ABI. Le code destinataire engage l’autorisation native. EELS applique CREATE et CREATE2 dans le budget signé et le monde borné. Les identités Ethereum et les identités de clés publiques natives suivent des conventions distinctes. |
| Environnement et comptabilité | Prague utilise la hauteur native comme numéro et horodatage de bloc, l’engagement du parent comme empreinte du bloc précédent et un identifiant de chaîne dérivé. Les autres empreintes de bloc, le prix du gaz Ethereum, les frais de base, le bénéficiaire Ethereum et l’aléa de balise valent zéro. Les reçus indiquent le gaz du message. Les frais suivent le budget signé et la comptabilité native. |
| Reçus et preuves | Les certificats natifs engagent le code, l’état, les frais, la décision, les événements et le retour. Consulter une vue épinglée ou rejouer des certificats antérieurs pour les résultats historiques. Les en-têtes, racines de trie et reçus de transactions Ethereum restent hors périmètre. |
| JSON-RPC de lecture | `eth_chainId`, `net_version`, `web3_clientVersion`, `eth_blockNumber`, `eth_getCode`, `eth_getBalance`, `eth_getStorageAt` et `eth_call` statique à un point de contrôle précis. L’appel exige un alias natif inscrit, un contrat EVM existant et une valeur nulle. Le contexte de l’appel utilise la prochaine hauteur native et le point de contrôle comme parent. Le service écoute sur la boucle locale. |
| Transactions et portefeuilles Ethereum | Les signatures natives de deux familles et la finalité native autorisent les changements. Les soumissions signées Ethereum, la signature EOA, la synchronisation, la sélection de blocs historiques, l’estimation du gaz, les filtres de journaux, abonnements, WebSocket, lots et types de transactions Ethereum restent hors périmètre. |
| Instructions et état Wasm | Branchements, boucles, appels et récursion bornée, arithmétique hôte i64, mémoire Wasm32 et tables fixes, mots persistants authentifiés, dépendances de code signées et paiements depuis les contrats financés. Les entrées natives `execute` et `query` suivent l’ABI exacte. Le moteur canonicalise les NaN. |
| Interface hôte Wasm | Jusqu’à quatre pages fixes non partagées, 256 entrées de table et 2 048 mots persistants par contrat. Les fils, SIMD, memory64, multi-mémoire, l’agrandissement dynamique de la mémoire, les E/S natives et imports non autorisés sont exclus du profil. |
| Composition et évolution | Les appels imbriqués d’un même environnement suivent ses limites. `evm_wasm_atomic` autorise deux opérations ordonnées et signées. Les continuations persistantes utilisent des certifications distinctes. La transition gouvernée de Prague v1 à v2 conserve les adresses, le code, l’état et les fonds. Les graphes d’appel généraux entre environnements et les migrations entre sémantiques incompatibles exigent leur propre qualification. |
| État cumulé | La relecture de Prague v1 utilise sa limite de 16 enregistrements et son registre de comptes natifs. Prague v2 consulte à la demande les lignes requises de l’état précédent et applique les seules modifications. La réservation globale suit la politique de stockage signée. L’enveloppe de 160 pages, le nombre d’emplacements par contrat et le traitement global des pages demeurent des limites d’échelle. |

### Consulter l’application certifiée depuis un autre programme

```sh
python -m sovereign_compute.prague_rpc serve --genesis runs/universal-compute/genesis.json --seals runs/universal-compute/seals --head /path/to/retained-head.json
curl -fsS http://127.0.0.1:8769/ -H 'Content-Type: application/json' -d '{"jsonrpc":"2.0","id":1,"method":"eth_blockNumber","params":[]}'
```

Utiliser une requête JSON-RPC avec identifiant et paramètres positionnels. Sélectionner ce point de contrôle avec `latest`, sa hauteur hexadécimale exacte, `{"blockNumber":"0x2c"}` pour la hauteur 44 ou un objet `blockHash` selon [EIP-1898](https://eips.ethereum.org/EIPS/eip-1898). `sovereign_getCheckpoint` fournit les engagements natifs et `projectedBlockHash`. Comparer les engagements au point de contrôle conservé séparément. L’empreinte dérive de l’identifiant natif et correspond à celle de l’index des événements. Les deux valeurs booléennes de `requireCanonical` sélectionnent le même état certifié. Toute autre empreinte bien formée est refusée avec `-32001`, même si l’index peut servir les journaux du bloc. Les sélecteurs `safe` et `finalized` restent exclus. Pour vérifier une preuve, utiliser le vérificateur natif et le point de contrôle conservé séparément.

Encoder `inspect(uint64,int64)` avec l’ABI du programme puis transmettre l’objet de l’appel et le sélecteur de bloc à `eth_call`. Toute modification de l’état applicatif passe par la revue des frais, de la garde et du code dans le portefeuille SOVEREIGN. La [comparaison enregistrée](../qualification/prague/checkpoint-selectors.json) s’exécute sur Geth et Anvil avec `python -m qualification.prague.checkpoint_selectors --help`.

Avec Foundry, envoyer le même objet par `cast rpc --rpc-url http://127.0.0.1:8769/ eth_call "$CALL_OBJECT_JSON" latest`. Avec Hardhat 3.0.0, configurer un réseau `type: "http"`, `chainType: "generic"` et `url: "http://127.0.0.1:8769/"`. Ouvrir `network.connect(name)` puis utiliser `connection.provider.request({ method: "eth_call", params: [callObject, "latest"] })`. Fermer la connexion après la lecture. La campagne hébergée vérifie ethers séparément.

L’essai de stockage augmente la réservation signée de 48 à 159 contrats. Les 160 pages du profil physique contiennent 159 contrats Wasm certifiés et une fiche de tâche. L’obligation Compute originale de 15 unités est conservée pendant la transition puis réglée. La preuve portative lie les premier et dernier contrats ainsi que l’obligation réglée à la racine d’état finale.

### Activer et vérifier le profil Prague successeur

Le quorum des gouverneurs et le réviseur d’exécution inscrit approuvent le point de contrôle v1 exact, l’implémentation v2 et ses dépendances. Les adresses, le code, le stockage et les soldes sont conservés. Le réviseur du stockage applicatif approuve ensuite l’expansion selon les règles de gouvernance native. Pendant la campagne sans valeur financière, le réseau passe de 16 à 28 contrats Prague, le séquestre de 29 unités paie le bénéficiaire inscrit et le mandat Compute antérieur de 15 unités est réglé. Quatre échecs certifiés vérifient le plafond v1, les deux réservations signées et le budget de gaz. Un contrôle refuse aussi une intention v1 à la hauteur du nouveau profil.

Utiliser `native_sdk.proposal` à la tête activée pour signer l’identifiant d’environnement avec les paramètres du message. Le SDK produit `input.runtime: "eels-prague-sparse-message-v2"` pour les opérations Prague dans ce profil. Renouveler les propositions v1 en attente depuis le point de contrôle courant. Les mêmes méthodes RPC certifiées fonctionnent après l’activation.

Chaque message v2 peut consulter jusqu’à 128 adresses, y compris celles qui sont absentes. Il peut charger 24 enregistrements EVM existants et produire 24 enregistrements modifiés. Le plafond de 96 emplacements par contrat et les budgets de gaz, de retour et d’événements continuent de s’appliquer. Le processus isolé lit l’état natif préparé par un canal borné. Chaque validateur dérive les mêmes entrées à partir du prédécesseur certifié. Les frais et le nonce natifs s’appliquent à un échec d’exécution. Une panne locale du processus suspend la validation locale jusqu’à son rétablissement.

```sh
python -m qualification.prague_scale certify runs/prague-scale
cp runs/prague-scale/head.json /tmp/prague-scale-head.json
python -m qualification.prague_scale verify runs/prague-scale --head /tmp/prague-scale-head.json
```

Pour rejouer un historique publié, obtenir le point de contrôle séparément de l’archive téléchargée. Le vérificateur contrôle tous les certificats natifs, l’offre à chaque hauteur, la garde lors de l’activation, les règlements, trois preuves portatives et une lecture ABI statique. [Comparaisons amont](../qualification/prague/differential/README.md)

Les calculs scientifiques et d’IA peuvent s’exécuter hors chaîne. Les applications peuvent consommer des mesures liées à leurs sources, des reçus autorisés ou des résultats de preuve selon leur politique publique. Les observations du monde réel, l’acceptation indépendante et les revenus exigent leurs propres preuves.

[Reproduction du comparatif Prague](../qualification/prague/differential/README.md) · [Guide du SDK natif](../sovereign_compute/NATIVE-GUIDE.md#français) · [Capacité gouvernée](STELLAR-SCALE-FR.md)
