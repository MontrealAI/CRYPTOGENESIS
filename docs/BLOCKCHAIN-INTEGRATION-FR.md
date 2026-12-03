# Vérifier l’identité publique d’un réseau de blocs

[English](BLOCKCHAIN-INTEGRATION.md) · [Exemples publics](../examples/blockchain-integration) · [Résultat du contrôle de référence](../evidence/blockchain-integration/reference-replay.json)

Après une migration ou une restauration, un service peut se reconnecter au mauvais réseau. Cet outil répond hors ligne à une question précise. Les coordonnées publiques exportées désignent-elles la genèse du réseau principal choisi par l’exploitant ? Le reçu JSON contient la genèse et l’empreinte SHA-256 de chaque fichier. Une deuxième exportation permet de contrôler le service restauré. La fraîcheur de la chaîne, sa finalité, la garde et les droits du titulaire exigent chacun leurs propres preuves.

## Essayer les données publiques

Utilisez Python 3.12 ou une version ultérieure, à la racine du dépôt figé. L’observateur emploie la bibliothèque standard de Python et le décodeur JSON borné du projet. Il fonctionne hors ligne, sans portefeuille, compte ou service de MONTREAL.AI. Le module est également installable dans une distribution Python construite à partir de ces sources.

```sh
python -m cryptogenesis.blockchain_integration bitcoin-mainnet examples/blockchain-integration/bitcoin-mainnet.json
python -m cryptogenesis.blockchain_integration ethereum-mainnet examples/blockchain-integration/ethereum-mainnet.json
python -m cryptogenesis.blockchain_integration solana-mainnet examples/blockchain-integration/solana-mainnet.json
python -m unittest -v tests.test_blockchain_integration
```

Le champ `matched_exports` vaut `1` pour un fichier accepté et `2` après la vérification de deux exportations. Une entrée manquante, ambiguë, trop volumineuse, mal formée ou incompatible avec le réseau entraîne le code de sortie `1`. Conservez la révision exacte, l’origine et l’heure d’acquisition de l’exportation, le reçu et les points de contrôle authentifiés de l’organisme. Le reçu peut être signé selon le processus habituel de l’exploitant.

## Préparer une exportation

Pour chaque fichier, utilisez uniquement les champs de l’exemple et fournissez le réseau voulu comme argument explicite. La limite est de 8 192 octets par fichier. Le vérificateur lit des données publiques déjà exportées et ne demande aucun identifiant de connexion.

| Réseau | Lecture publique native | Vérification |
|---|---|---|
| Bitcoin | Avec Bitcoin Core, relever `getblockhash 0`, puis le résultat hexadécimal de `getblockheader <hash> false`. Indiquer la hauteur entière `0`. | Recalcul du double SHA-256 des 80 octets, inversion vers l’ordre d’affichage et comparaison avec la genèse du réseau principal définie par Core. [Source Bitcoin Core](https://github.com/bitcoin/bitcoin/blob/d0f6d9953a15d7c7111d46dcb76ab2bb18e5dee3/src/kernel/chainparams.cpp) · [RPC](https://developer.bitcoin.org/reference/rpc/getblockheader.html) |
| Ethereum | Exporter `eth_chainId` et les champs `number`, `hash`, `parentHash` de `eth_getBlockByNumber("0x0", false)`. Conserver la représentation JSON-RPC `"0x1"` et `"0x0"`. | Vérification de l’identité 1, de la hauteur zéro, du parent nul et du hachage de 32 octets fixé par Geth. Le recalcul intégral RLP/Keccak de l’en-tête relève du client d’exécution. [Source Geth](https://github.com/ethereum/go-ethereum/blob/b9f3a3d964ed3d31e710ec7dd66da9181477ecb2/params/config.go) · [API d’exécution](https://github.com/ethereum/execution-apis) |
| Solana | Exporter la chaîne Base58 complète de `result` dans `getGenesisHash`. | Le décodage doit produire 32 octets et correspondre à la genèse principale documentée. L’identifiant CAIP abrégé remplit une fonction distincte dans les paiements. [RPC Solana](https://solana.com/docs/rpc/http/getgenesishash) · [Identifiants distincts](https://github.com/solana-foundation/solana-com/blob/8141920bcea59263c7efcdee1950cd27d1815c69/apps/docs/content/docs/en/payments/agentic-payments/x402/index.mdx) |

Après une restauration autorisée, produire une seconde exportation sur le nœud restauré. Conserver le réseau attendu d’origine.

```sh
python -m cryptogenesis.blockchain_integration ethereum-mainnet avant.json --restored apres.json
```

Deux services partageant une genèse peuvent avoir des états divergents ou périmés. Une bifurcation peut conserver la même genèse et le même identifiant. Avant l’admission, vérifier séparément la version et les règles actives du client, la continuité des archives, un point suffisamment confirmé ou finalisé, ainsi que les pouvoirs réellement accordés. En cas d’écart, suspendre l’admission, conserver les deux exportations et comparer les configurations avec un ancrage obtenu séparément.

## Dépendances, migration et reprise

| Écosystème | Sécurité, garde et gouvernance | Recherches et comparaison avec les outils natifs |
|---|---|---|
| Bitcoin | Le script d’une sortie détermine ses conditions de dépense. ECDSA et Schnorr BIP 340 utilisent secp256k1. Les nœuds valident indépendamment blocs et scripts et choisissent la chaîne valide cumulant le plus de travail. La garde du matériel de restauration et du pouvoir de signer appartient au détenteur. | Le brouillon BIP 360 propose une sortie à racine de Merkle par une évolution rétrocompatible des règles de consensus (« soft fork »). BIP 361 est un brouillon informatif sur la migration. Les règles effectivement appliquées doivent être vérifiées dans les clients déployés. Utiliser les contrôles natifs de genèse et de travail cumulé. [BIP 340](https://bips.dev/340/) · [BIP 360](https://bips.dev/360/) · [BIP 361](https://bips.dev/361/) · [Validation Core](https://bitcoin.org/en/bitcoin-core/features/validation) |
| Ethereum | Les comptes externes dépendent de secp256k1. Un compte contractuel peut prévoir d’autres règles d’autorisation. Les validateurs utilisent BLS et les données blob utilisent les engagements KZG. L’exploitation réunit client d’exécution, client de consensus, point finalisé authentifié et historique de protection du validateur contre le double vote. | La feuille de route de l’EF traite séparément signatures des comptes, signatures de consensus et engagements des données. Après une migration, comparer les coordonnées avec le client natif, conserver la protection contre les fautes de validation et vérifier séparément les règles de récupération du compte. [Programme postquantique](https://pq.ethereum.org/) · [Point de contrôle de confiance](https://ethereum.org/developers/docs/consensus-mechanisms/pos/weak-subjectivity/) · [EIP-3076](https://eips.ethereum.org/EIPS/eip-3076) |
| Solana | Les opérations ordinaires utilisent Ed25519. Les autorités des comptes, des programmes et des mises à niveau peuvent être différentes. Les niveaux traité, confirmé et finalisé décrivent des garanties distinctes. Pour une reprise, conserver la genèse du cluster, un slot ou instantané authentifié et les fonctionnalités actives du validateur. | Les travaux proposés pour la garde et le consensus comprennent Quantumglow d’Anza. Confirmer toute activation sur la version et le profil réellement exploités. Les contrôles natifs de genèse et de slot finalisé restent essentiels. [Confirmation Solana](https://solana.com/developers/docs/core/transactions/confirmation) · [Recherche Anza](https://www.anza.xyz/blog/securing-solana-against-a-powerful-quantum-adversary) · [Quantumglow](https://www.anza.xyz/blog/quantumglow-will-solana%E2%80%99s-performance-survive-quantum-computing) |

## Comparaison reproductible et participation

Le 3 décembre 2026, les trois fichiers ont correspondu aux champs reconstruits depuis les sources publiques figées. Pour Bitcoin, les paramètres de Core reproduisent exactement l’en-tête public de 80 octets. Pour Ethereum, le bloc zéro public de Blockscout concorde avec le hachage et l’identifiant de Geth. Pour Solana, l’exemple de réponse RPC concorde avec le hachage complet documenté dans un second document de la fondation et avec la valeur correspondante du SDK Solana publié par Anza. Les huit tests couvrent les trois correspondances, une exportation reformatée, les mauvais réseaux ou paramètres, un en-tête modifié, un identifiant Solana tronqué, les entrées ambiguës ou excessives et les tubes nommés sur les plateformes compatibles. [Provenance et rejeu](../examples/blockchain-integration/PROVENANCE.md)

Sur un seul réseau, un client natif de confiance sait déjà effectuer ce contrôle. Le bénéfice observé porte sur le format commun du reçu hors ligne utilisable par une équipe qui restaure plusieurs services. La réduction des dépenses, la supériorité de performance et le déploiement chez un partenaire doivent être mesurés sur le terrain.

Pour une adoption, demander un essai encadré par un exploitant autorisé, comparer le client natif et l’outil, relever les divergences, la charge réelle et les conditions de reprise, puis soumettre les résultats à un évaluateur distinct. Un changement de protocole suivrait respectivement BIP 3, EIP 1 ou SIMD 0001. [Processus Bitcoin](https://bips.dev/3/) · [Processus Ethereum](https://eips.ethereum.org/EIPS/eip-1) · [Processus Solana](https://github.com/solana-foundation/solana-improvement-documents/blob/84d9b495da43121f6b140e7663e90006f0f15abb/proposals/0001-simd-process.md)

Le paquet wheel construit localement a réussi les trois comparaisons de restauration depuis un environnement Python isolé extérieur au dépôt. La restauration visant un autre réseau a quitté avec le code 1. Le rejeu installé a reproduit l’enregistrement public octet pour octet. [Preuve d’installation](../evidence/blockchain-integration/installed-consumption.json)

### Correction proposée à la documentation Solana

Le 3 décembre 2026, nous avons signalé une incohérence dans la référence RPC du réseau de développement Solana. Les quatre clients interrogeaient devnet, alors que la réponse publiée présentait un autre hachage de genèse. Une requête en lecture seule à 16 h 16 UTC a retourné le hachage complet de `ClusterType::Devnet` dans le SDK Solana. Le signalement contient la correction d’une ligne. Le ticket 2579 était ouvert, dans l’attente de l’examen des responsables. Les comparaisons Bitcoin et Ethereum n’ont révélé aucun écart équivalent. L’adoption, la mise en service et la suite donnée par les responsables doivent être attestées séparément. [Ticket Solana 2579](https://github.com/solana-foundation/solana-com/issues/2579) · [SDK à la révision inspectée](https://github.com/anza-xyz/solana-sdk/blob/916c242ffb0dd7318de6ff6b8996bf13aceb50ae/cluster-type/src/lib.rs#L49-L52)
