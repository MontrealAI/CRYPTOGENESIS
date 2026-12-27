# ♾️ SOVEREIGN Ω — Final TESTnet stack

**CONSTITUTIONAL TESTNET ∞** · *Beyond Quantum Resistance. Toward Superintelligent Cryptographic Resilience.*

[English](#english) · [Français](#français) · [Constitution and parity register](README.md)

> **Status: isolated qualification, not a public network.** No live custody, public address, financial SOV, or opening authorization is supplied by this package.

## English

### One integrated product, two isolated networks

The constitutional rehearsal is the final pre-production TESTnet. Community TEST 00001 keeps its original 10,000 TEST and history; the proposed constitutional network has a separate origin and 1 billion **valueless TEST** (nine decimals). Never point a constitutional operator or wallet at the Community ledger. Financial SOV remains inactive.

| Component | Reusable source | Final acceptance |
| --- | --- | --- |
| Constitution & Dynasty Charter | [Exact reference and 158-clause register](README.md) | Reviewed TEST-only native authority; exact clause-level evidence and actual independence, adoption and authority separately established. |
| ♾️ SOVEREIGN Ω NODE ∞ | [Native core](../../../cryptogenesis/node.py), [existing NODE guide](../node/README.md), [native replay](../../../qualification/native_history.py) | Authenticated validator, gateway, observer, relay, discovery and built-in self-hosted IPFS roles, appropriately isolated; restart, trusted checkpoint and replacement without loss. |
| ♾️ SOVEREIGN Ω WALLET ∞ | [Native SDK](../../../cryptogenesis/wallet_sdk.py), [browser adapter](../../../wallet-adapters/browser), [wallet guide](../../../docs/WALLET-EN.md) | Browser-first bilingual creation, recovery, receive, transfer, explicit signing, verified receipts and history across network changes; desktop and mobile optional. |
| Explorer & verifier | [Native SDK](../../../cryptogenesis/sdk.py), [observer replay](../../../qualification/native_observer_replay.py) | Independent, keyless verification from an authenticated chain identity; clear live/stale/unavailable status and no false finality. |
| Deployment & operations | [Release operations](../../../docs/SOVEREIGN-RELEASE-OPERATIONS.md), [existing isolated Docker kit](../../../deploy/community-test-portable/README.md) | Authenticated reproducible final Docker and native distributions; AWS-only default, optional hybrid/self-hosted; authorized operator and custody; clear LAUNCH/STOP, recovery and upgrade. |
| Public entrance | [Historical browser visitor service](../browser_visitor_service/README.md) | One real HTTPS link, EN/FR, no account/invitation/install for visitors. Open → Discover → Watch Live Blocks → Get TEST → Send → Verify. |

These links identify reusable source, not a qualified constitutional build. A single infrastructure owner is not independent custody. The historical Community tools and fixtures do not authorize operating either live network.

### Reproduce the integrated native stack

From the repository root in a disposable Linux environment (Git, Python 3.12+, OpenSSL 3.5+, libsodium):

~~~sh
git fetch --no-tags origin refs/tags/sovereign-validator-v3.3.3-test-f7cd5ed
python3 -I -B research/genesis_test/constitutional_testnet/qualify_stack.py --repo .
~~~

The test extracts the exact stock source, creates two independent disposable TEST profiles, restores each encrypted wallet, prepares a network-bound transfer using the actual wallet SDK, produces a native 3-of-4 proof, independently verifies the wallet receipt and uses native replay to restore a fresh keyless SQLite NODE. Both stores are closed and independently reopened. Supply, fees and final states are checked. Foreign-network wallet handoffs, transactions, store origins, proof sources and trust anchors are refused; foreign receipt IDs return no certificate. No hosts, listeners, deployed origins, real keys or third-party accounts are involved. The Community comparison is **not** a copy of the live Community ledger.

[Retained aggregate stack receipt](stack-fixture-receipt.json) records only results, never keys, transaction signatures, account identities, or private state. This test exercises actual native code, not browser UX, IPFS, live services, transport or constitutional authority. A complete implementation must add and qualify all of these. Separately, the exact stock historical charter returning-wallet test passed across two procedure changes and a third proposal. It is a disposable SOV-shaped fixture, not proof of the new Constitution candidate or its adoption; see the [stock governance fixture receipt](stock-governance-fixture-receipt.json).

### Browser WALLET ∞: actual native proof interoperability

The exact Python native proof producers and the repository's unmodified browser
verification modules now interoperate for both disposable TEST profiles.
The browser modules validate the independently provided profile pin, two
synthetic witness approvals, exact account balances and settlement inclusion;
18 invalid, expired, or other-network inputs are refused. All amounts use
integer atoms: one billion TEST with nine decimals is displayed exactly,
without JavaScript floating-point conversion. The retained
[browser-module receipt](browser-fixture-receipt.json) contains aggregate
counts only. This is **not** a live browser payment or a qualified constitutional
authority profile.

Reproduce from the clean candidate checkout, after fetching the pinned stock
tag as above (Node.js 24, Python 3.12+, OpenSSL 3.5+, libsodium):

~~~sh
npm --prefix wallet-adapters/browser ci --ignore-scripts --no-audit --no-fund
python3 -I -B research/genesis_test/constitutional_testnet/qualify_stack.py --repo . --browser
~~~

The optional `--browser-ui` mode builds the unchanged packaged browser wallet
and runs the EN/FR proof-import, receipt display and wrong-network rejection
tests in offline Chromium using a fixed synthetic clock. It requires
Playwright 1.62.0 and a working Chromium headless installation;
`--chromium /path/to/chromium` selects an existing executable. The local
module test passed; at candidate head `12d6eb11d25e939ab29541f54559fd27a3dd1a9e`
the [hosted Chromium job](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/51656438808/job/159674862860)
verified four receipt displays across EN/FR and rejected six wrong-network
receipt/profile attempts. The local Chromium executable was unavailable;
the hosted result is real browser execution, not physical Safari or visitor
creation, funding, or payment submission.
No fixture proof data, identities or credentials are included in the
published aggregate receipts. The test does not open a live service.

### NODE ∞: real private IPFS proof transport

The existing [H7 CAR archive codec](../../../docs/continuity/source/hybrid-h7/README.md)
is reused without relaxing its historical archived-proof admission rules.
The new isolated fixture actually transfers both networks' disposable public
native proofs over a fresh three-peer private Kubo swarm. The origin imports
the CAR; the replica retrieves and pins it from the origin, not from disk.
The origin stops and the replica is restarted; a new, previously empty reader
retrieves the exact two proof files via the surviving replica and independently
replays their native finality, original state commitments, receipts and
conserved supplies without signing keys. Repacking the downloaded files
reproduces the exact content root. This is actual peer retrieval on one
machine, not distributed independent custody or public IPFS availability.

The [retained peer qualification](ipfs-fixture-receipt.json) contains aggregate
results only. The [hosted IPFS job](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/51665587852/job/159705127986) at exact head `f8e736d6c65389304e568a5fcc6db77f89646ece` independently reproduced both replays and all peer-recovery checks. The qualification uses the exact official
[Kubo v0.43.2](https://github.com/ipfs/kubo/releases/tag/v0.43.2) linux-amd64
release, verifying the archive SHA-256 and the extracted executable before
use. No existing IPFS state is touched; all APIs and peers are bound to
loopback, private swarm only, with public discovery, routing, forwarding
and automatic configuration disabled. All processes terminate on exit.

To reproduce in a disposable Linux amd64 environment after the stock tag is
fetched, verify the [official binary archive](https://github.com/ipfs/kubo/releases/tag/v0.43.2)
against SHA-256
`94b3199660350530438be8bebf51e1e995d0bfae57184294c2f35b9a128378ca`.
Extract it separately. Substitute the path to its `kubo/ipfs` binary below:

~~~sh
python3 -I -B research/genesis_test/constitutional_testnet/qualify_stack.py --repo . --ipfs /path/to/kubo/ipfs
~~~

An independent public peer, deployment integration, discovery, long-term
availability, qualified runtime updates and real operational custody remain
separate gates. No external IPFS router is required for this isolated test.

### Evidence-bound productive capability

[FRONTIER.md](FRONTIER.md) now includes the exact stock native
Compute / Job / Frontier Capture qualification on a distinct disposable
one-billion TEST fixture: real historical meter calculations independently
checked, two native settlements, earned TEST-funded successor, six refusals
and complete keyless replay. This does not enable public programming,
financial SOV, constitutional mandates or external economic activity.

### Final opening and production gates

Before claiming this final TESTnet has launched:

1. Review and approve the isolated TEST authority profile without modifying the existing financial SOV gate. Bind the exact Constitution/Charter instrument, proposed monetary profile, independently authorized origin and accountable roster.
2. Prove the native governance, reserve, challenge, succession, amendment and recovery rules against the clause register. Prove two successive genuinely effective procedure changes and the next discriminating proposal under Article 18; preserve pending obligations and ownership. Independently qualify external legal and institutional facts that code cannot establish.
3. Bind the exact releases for NODE, WALLET, verifier and website. Separate network identities, data roots, keys, trust pins, routes, funding and receipts. Rehearse wrong-network selection and simultaneous operation on disposable instances. Restore from an independent device and replace a NODE without reissuing balances or repeating a transaction.
4. Qualify the one-click deployment using authorized state/custody supplied separately. Demonstrate safe stop, verified cost coverage (C$0 incremental), rollback without history rewriting, authenticated replacement and operating without the original machine. Publish only the verified stable public HTTPS entrance once authorized.
5. Verify a real new visitor from a separate ordinary network: create/recover a wallet, request authorized TEST, send, independently verify finality, reopen the wallet and retrieve the same receipt. Exercise interruption and recovery, and accrue observed public reliability after opening. Report actual scope and dates.
6. **Production is a different acceptance decision**: final TESTnet evidence does not adopt the Constitution, endorse legal title, authorize Financial Genesis, establish independent custodians, or activate SOV. Require separately qualified decisions and protected publication for production; do not treat TEST balances as convertible.

## Français

### Un produit intégré, deux réseaux distincts

Community TEST 00001 conserve son historique et ses 10 000 TEST. Le réseau constitutionnel proposé utilise une origine distincte, **un milliard de TEST sans valeur** et neuf décimales. Le SOV financier demeure inactif.

- **NODE ∞** : validation native, relais, découverte, observateur, passerelle et IPFS auto-hébergé; reprise à partir de preuves authentifiées.
- **WALLET ∞** : création et récupération bilingues dans le navigateur, réception, confirmation explicite des paiements, vérification indépendante des reçus et historique; applications natives facultatives.
- **Explorateur/vérificateur** : données attestées, état en direct ou indisponible affiché honnêtement, aucune clé de signature.
- **Déploiement** : lots Docker et natifs reproductibles, AWS par défaut ou modèle hybride/autohébergé, LAUNCH et STOP simples, garde autorisée et coût supplémentaire C$0.

Le tableau en anglais identifie les sources réutilisables, non des composants déjà qualifiés pour le réseau final. Exécutez la commande ci-dessus pour vérifier deux réseaux de démonstration distincts : reprise de portefeuilles chiffrés, paiement de test, finalité native 3 sur 4, vérification de reçus, restauration NODE sans clés et refus des données du mauvais réseau. Le [reçu agrégé](stack-fixture-receipt.json) ne contient aucun secret. Ces essais ne prouvent ni IPFS, ni l'interface navigateur, ni l'exploitation publique, ni l'autorité constitutionnelle complète.

Avant l'ouverture : profil natif TEST examiné sans affaiblir le verrou financier; preuve de chaque exigence constitutionnelle; séparation des identités, de l'état et de la garde; reprise indépendante, déploiement autonome protégé et HTTPS; essai réel de bout en bout avec un visiteur. Publier les preuves, pas les secrets. L'ouverture financière, l'adoption de la Constitution et le lancement de production restent des décisions distinctes.

### Vérification navigateur WALLET ∞

Les modules de vérification du portefeuille ont accepté les deux profils
TEST de démonstration et leurs preuves natives attestées, quatre soldes et
deux reçus; 18 entrées invalides, expirées ou provenant de l'autre réseau
ont été refusées. Le milliard de TEST à neuf décimales est représenté en
unités entières exactes. Le mode `--browser` reproduit ces contrôles hors
ligne. Le mode facultatif `--browser-ui` vérifie l'interface bilingue dans
Chromium avec des données et une horloge de démonstration; l'exécution
locale était bloquée par l'absence du navigateur, mais le
[test hébergé](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/51656438808/job/159674862860)
a validé quatre reçus et six refus inter-réseaux au niveau de l'interface. Aucune signature financière, ouverture publique ou
preuve d'adoption constitutionnelle n'en découle.


### Transport IPFS NODE ∞

L'essai sur un essaim Kubo privé et local a transféré les preuves publiques
des deux réseaux. Après l'arrêt du nœud d'origine et le redémarrage de la
réplique, un lecteur vierge a récupéré les preuves et vérifié sans clés
les deux historiques natifs. Le CAR et son CID sont reproduits à l'identique.
Le mode `--ipfs` exige le binaire Linux amd64 authentifié de Kubo 0.43.2.
Il ne publie aucune donnée ni ne qualifie une disponibilité sur Internet;
le déploiement et la découverte indépendants restent à démontrer.
