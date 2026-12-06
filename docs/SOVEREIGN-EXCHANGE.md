# SOVEREIGN EXCHANGE Ω

[English](#english) · [Français](#français)

## English

The first native TEST exchange history runs on the frozen [RC.12 valueless release](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.12) rules. It uses the unchanged Uniswap v2 factory, pair and Router02 execution artifacts, plus three fixed-supply OpenZeppelin ERC-20 fixtures. The separate published-wheel verifier replays all 41 blocks, rechecks each receipt at its original height, recomputes fees and reserves from four certified fills, and reconciles the terminal checkpoint and balances without signing keys. The exchange history is separate from the Ubuntu validator site.

| Milestone | Evidence and scope | Remaining acceptance |
| --- | --- | --- |
| M0 · Source identities and invariants | Pinned Ethereum account and proxy proofs, two-node Solana mint observation, executable per-route accounting model | Independent source finality and full historical backing reconstruction |
| M1 · Native TEST exchange | Two ERC-20 pairs and a separate local AGIALPHA TEST / wrapped native TEST pair. Two providers per campaign, exact input and output, two-hop routing in the ERC-20 campaign and withdrawal of all redeemable shares. | Qualification of the market with an independently backed AGIALPHA representation and public wallet access |
| M2 · Bridge | Reserve coverage and exclusive issue/refund proved in the model | Actual source lock, independent entitlement verification, certified issue, return and recovery on test chains |
| M3 · AGIALPHA unification | Source identities and conversion terms observed | Direct Solana, official Ethereum and historical routes, route-specific exit coverage, unified backing |
| M4 · Valueless product | Native history and replay verifier | Wallet, registry, portfolio, monitoring and live bilingual consumer acceptance |
| M5–M7 · Productive markets and evolution | Acceptance scope recorded | Five-application funded TEST lifecycle, independent financial readiness and comparable successor evidence |

### Native exchange receipts

The campaign recorded 36 native signed actions. Factory calls that create a pair reverted within the existing 2,000,000-gas call envelope and left the pair registry unchanged. A signed creation transaction used the existing higher creation limit to invoke the same factory. Both installed pairs matched the upstream runtime byte-for-byte. Router02 exercised ERC-20 flows with its wrapped-native address set to zero.

| Signed exchange | Raw input | Raw output |
| --- | ---: | ---: |
| Direct, exact input | 100,000 | 98,070 |
| Reverse, exact output | 42,232 | 43,210 |
| Two-hop, first fill | 21,000 | 20,476 |
| Two-hop, second fill | 20,476 | 20,310 |

Two quote refusals left wallet balances and pool reserves unchanged. All provisional ERC-20 supplies and 120,260,000 raw native TEST units reconciled. Each pair retained its mandatory 1,000 permanently locked LP units. The amounts are exact integers in the individual token denominations. They establish neither economic value nor comparable market prices.

The separate payable campaign reached block 26 with 21 signed actions. The wrapper inherited OpenZeppelin ERC-20, `Address` and `ReentrancyGuard`, used the two-decimal TEST genesis precision, and backed every issued raw unit with one raw native unit. Both liquidity providers entered and exited through the unchanged Router02. A native exact-input trade spent 50,000 raw native TEST for 49,439,242 raw units of the local AGIALPHA TEST fixture. A reverse exact-output trade spent 12,203,532 raw fixture units for 12,345 raw native TEST. Excess redemption and an expired payable quote were refused. The installed RC.12 verifier confirmed each signed receipt and native balance, 12,074,676 raw units in settled transaction fees, and the terminal 32 raw units locked as backing of the pool's remaining wrapped balance. The market used a locally issued TEST token without any claim on the historical AGIALPHA assets.

### Source-chain identities and trust boundaries

| Observed identity | Recorded state |
| --- | --- |
| Solana `tWKHzXd5PRmxTF5cMfJkm2Ua3TcjwNNoSRUqx6Apump` | SPL Token, six decimals, `999984900147815` raw units. Decoded mint and freeze authorities are absent at the two reported finalized slots. |
| Interim Ethereum `0x2e8fb54c3ec41f55f06c1f082c081a609eaa4ebe` | Six decimals, `73622468209727` raw units, ERC-1967 beacon `0x8244d6ffe0695b30b2bad424683ee3bc534ea464`. Both providers report implementation `0xcacebe8c354b70fa6e3107f3f6f699e4fbb3a98b` at the recorded block. |
| Official Ethereum `0xa61a3b3a130a9c20768eebf97e21515a6046a1fa` | Eighteen decimals, `68362951948693001000000001` raw units, role counts of three administrators, four minters and four pausers. |
| Ethereum EqualMinterVault `0x27d6fe8668c6f652ac26ffae020d949f03af80d8` | Reports `68363013627693` raw interim units, matching the interim token's balance query. One interim unit previews one official unit. The published interface includes deposits and administrative rescue. It exposes no user redemption method among the checked signatures. |

The Ethereum account witnesses and proxy storage slots are checked offline against a separately supplied state-root pin. The Ethereum header was reported finalized by two providers. Supply, vault balance, roles and the beacon's implementation return value are matching pinned-block calls. The Solana receipt contains both decoded account observations. Independent consensus finality and authentication of RPC view values require separate evidence. A vault balance or a token supply alone cannot account for outstanding redemption claims, other issuance or historical bridge custody.

Any next bridge increment must bind entitlement to the origin network and genesis, authenticated emitter and asset, and canonical source event position. The same event must remain consumed across retries, relayers, routes and upgrades. Source escrow and destination liabilities must reconcile per exit route, including pending deposits, outstanding representation, pending redemption and pending refund. A cancellation must extinguish the right to issue before refund becomes eligible. The SMT model assumes these authenticated, unique events. It proves conservation under its transition rules and exhibits a counterexample to route availability inferred from aggregate backing. It confers no asset admission, custody, issuance or financial authority.

### Replay

Use the [native qualification workflow](../.github/workflows/sovereign-exchange-native.yml) for the exact source tree, independent released-wheel installation, archive, and signed build provenance. The [acceptance register](../qualification/sovereign_exchange/acceptance.json) records the initial archive pins and the paths to reproduce each check. The source-chain observer supports a read-only `observe` command and an offline `verify` command with explicitly supplied Ethereum header and root pins. The only supported bridge artifact in this increment is the reference model, runnable with `z3 -smt2 qualification/sovereign_exchange/bridge-conservation.smt2`.

## Français

Le premier historique natif d’échange sans valeur financière suit les règles de la [version RC.12](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.12). Il réutilise la fabrique, les paires et Router02 d’Uniswap v2, ainsi que trois jetons TEST à offre fixe fondés sur OpenZeppelin ERC-20. La vérification depuis le paquet public installé rejoue les 41 blocs, reproduit les 36 actions signées, recalcule les frais et réserves de quatre exécutions et confirme le point de contrôle et les soldes sans clé de signature. Cet historique est distinct du site Ubuntu.

Deux fournisseurs de liquidité ont alimenté deux paires. Les essais couvrent les échanges dans les deux sens, les ordres à entrée ou à sortie exacte, le routage sur deux paires et le retrait de toutes les parts rachetables. Chaque paire conserve les 1 000 parts LP verrouillées par Uniswap. L’appel ordinaire de création a échoué au plafond de gaz. Une transaction de création signée a appelé la même fabrique avec le plafond de création déjà prévu. L’expiration et le seuil de glissement ont été refusés sans mouvement de jetons.

Un second historique compte 26 blocs et 21 actions signées. Il qualifie le dépôt et le retrait de TEST natif, les échanges dans les deux sens et la sortie de deux fournisseurs de liquidité avec le jeton expérimental AGIALPHA TEST. Le vérificateur RC.12 a reproduit sans clé les frais, les soldes et les 32 unités atomiques qui garantissent la position résiduelle. Les jetons expérimentaux ne donnent aucun droit sur les actifs historiques.

Les preuves Ethereum authentifient les comptes et les emplacements de stockage ERC-1967 par rapport à la racine épinglée. Deux fournisseurs ont signalé la finalité de l’en-tête Ethereum et concordent sur les valeurs d’appels épinglés. Deux observations Solana concordent sur le compte SPL du jeton. Le coffre historique reçoit le jeton intérimaire et émet le jeton officiel. Son interface publiée prévoit un mécanisme de récupération administrative. La réconciliation historique, la finalité indépendante et un parcours de restitution restent à établir.

Le [registre d’acceptation](../qualification/sovereign_exchange/acceptance.json) contient les épingles de vérification et l’état des étapes. Le modèle exécutable vérifie la conservation par route sous ses hypothèses. Le pont bidirectionnel sur réseaux de test, les trois routes AGIALPHA, l’accès public au marché, les parcours bilingues publics et le cycle productif complet restent à qualifier. Aucune autorisation financière n’est conférée.
