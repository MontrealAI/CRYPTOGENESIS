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
| Instructions et précompilés Prague | Paquets des spécifications Ethereum de la couche d’exécution épinglés. Dix-sept cas couvrent six projections BLS12-381 et onze messages Solidity et Vyper. Un autre rejeu dans EthereumJS compare la création de contrats, les appels, les soldes natifs, le gaz, les événements, le stockage et les échecs certifiés. EELS vérifie séparément six racines issues de transactions Ethereum complètes. Le ruban qualifie une adresse CREATE2 interne. Les cas antérieurs couvrent les appels imbriqués, délégués et statiques. La conformité de la fourche entière reste à qualifier. |
| Création et appels | Les messages natifs véhiculent le code d’initialisation ou les octets ABI. Le code destinataire engage l’autorisation native. EELS applique CREATE et CREATE2 dans le budget signé et le monde borné. Les identités Ethereum et les identités de clés publiques natives suivent des conventions distinctes. |
| Environnement et comptabilité | Prague reçoit la hauteur, un engagement du parent et un identifiant de chaîne dérivé. Le prix du gaz Ethereum, les frais de base, le bénéficiaire Ethereum et l’aléa de balise valent zéro. La facturation maximale signée et la garde conservent les soldes natifs. |
| Reçus et preuves | Les certificats natifs engagent le code, l’état, les frais, la décision, les événements et le retour. Consulter une vue épinglée ou rejouer des certificats antérieurs pour les résultats historiques. Les en-têtes, racines de trie et reçus de transactions Ethereum restent hors périmètre. |
| JSON-RPC de lecture | `eth_chainId`, `net_version`, `web3_clientVersion`, `eth_blockNumber`, `eth_getCode`, `eth_getBalance`, `eth_getStorageAt` et `eth_call` statique à un point de contrôle précis. L’appel exige un alias natif inscrit, un contrat EVM existant et une valeur nulle. Le contexte de l’appel utilise la prochaine hauteur native et le point de contrôle comme parent. Le service écoute sur la boucle locale. |
| Transactions et portefeuilles Ethereum | Les signatures natives de deux familles et la finalité native autorisent les changements. Les soumissions signées Ethereum, la signature EOA, la synchronisation, la sélection de blocs historiques, l’estimation du gaz, les filtres de journaux, abonnements, WebSocket, lots et types de transactions Ethereum restent hors périmètre. |
| Instructions et état Wasm | Branchements, boucles, appels et récursion bornée, arithmétique hôte i64, mémoire Wasm32 et tables fixes, mots persistants authentifiés, dépendances de code signées et paiements depuis les contrats financés. Les entrées natives `execute` et `query` suivent l’ABI exacte. Le moteur canonicalise les NaN. |
| Interface hôte Wasm | Jusqu’à quatre pages fixes non partagées, 256 entrées de table et 2 048 mots persistants par contrat. Les fils, SIMD, memory64, multi-mémoire, l’agrandissement dynamique de la mémoire, les E/S natives et imports non autorisés sont exclus du profil. |
| Composition et évolution | Les appels imbriqués d’un même environnement suivent ses limites. `evm_wasm_atomic` autorise deux opérations ordonnées et signées. Les continuations persistantes utilisent des certifications distinctes. L’admission d’un environnement préserve le code et l’état existants. Les graphes d’appel généraux entre environnements et les migrations de sémantique exigent leur propre qualification. |
| État cumulé | La réservation des comptes peut augmenter par transition revue. Le stockage des applications suit son propre réviseur et quorum. L’adaptateur Prague actuel admet 16 enregistrements de monde et inclut le registre des comptes natifs dans une requête bornée. Des profils physiques successeurs sont requis pour des mondes Prague plus grands et l’expansion ouverte de l’état applicatif. |

### Consulter l’application certifiée depuis un autre programme

```sh
python -m sovereign_compute.prague_rpc serve --genesis runs/universal-compute/genesis.json --seals runs/universal-compute/seals --head /path/to/retained-head.json
curl -fsS http://127.0.0.1:8769/ -H 'Content-Type: application/json' -d '{"jsonrpc":"2.0","id":1,"method":"eth_blockNumber","params":[]}'
```

Utiliser une requête JSON-RPC avec identifiant et paramètres positionnels. Le sélecteur est `latest` pour ce point de contrôle ou sa hauteur hexadécimale exacte. Encoder `inspect(uint64,int64)` avec l’ABI du programme puis transmettre l’objet de l’appel et le sélecteur de bloc à `eth_call`. Toute modification de l’état applicatif passe par la revue des frais, de la garde et du code dans le portefeuille SOVEREIGN.

Avec Foundry, envoyer le même objet par `cast rpc --rpc-url http://127.0.0.1:8769/ eth_call "$CALL_OBJECT_JSON" latest`. Avec Hardhat 3.0.0, configurer un réseau `type: "http"`, `chainType: "generic"` et `url: "http://127.0.0.1:8769/"`. Ouvrir `network.connect(name)` puis utiliser `connection.provider.request({ method: "eth_call", params: [callObject, "latest"] })`. Fermer la connexion après la lecture. La campagne hébergée vérifie ethers séparément.

L’essai de stockage augmente la réservation signée de 48 à 159 contrats. Les 160 pages du profil physique contiennent 159 contrats Wasm certifiés et une fiche de tâche. L’obligation Compute originale de 15 unités est conservée pendant la transition puis réglée. La preuve portative lie les premier et dernier contrats ainsi que l’obligation réglée à la racine d’état finale.

Les calculs scientifiques et d’IA peuvent s’exécuter hors chaîne. Les applications peuvent consommer des mesures liées à leurs sources, des reçus autorisés ou des résultats de preuve selon leur politique publique. Les observations du monde réel, l’acceptation indépendante et les revenus exigent leurs propres preuves.

[Reproduction du comparatif Prague](../qualification/prague/differential/README.md) · [Guide du SDK natif](../sovereign_compute/NATIVE-GUIDE.md#français) · [Capacité gouvernée](STELLAR-SCALE-FR.md)
