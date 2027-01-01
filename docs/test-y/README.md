# TEST-Y · public checkpoint / point de contrôle public

[English](https://montrealai.github.io/CRYPTOGENESIS/test-y/index.html) · [Français](https://montrealai.github.io/CRYPTOGENESIS/test-y/fr.html) · [Field evidence / Preuves de terrain](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-8194268693) · [Constitution Ω](../constitution/README.md)

**29 December 2026 · Block 15 · Public verification only.** Four validator processes on one private host, one coordinator, common administration. No public wallet admission, funding, transaction submission, RPC or validator enrollment. No financial SOV or constitutional adoption. The R3.11 review documents remain proposals.

**29 décembre 2026 · Bloc 15 · Vérification publique uniquement.** Quatre processus de validation sur un hôte privé, un coordonnateur, une seule administration. Aucune inscription publique de portefeuille ou de validateur, distribution, transmission de paiement ou interface RPC publique. Aucun SOV financier ni adoption constitutionnelle. Les documents R3.11 demeurent des propositions.

## Verify a payment / Vérifier un paiement

1. Compare Genesis SHA-256 `49ce73f064d7d091480c608ddfe9df3eef92f33809baa9b979b5b449544f89a8` with the field evidence. Run the signature check. Use the original envelope ID in the block search. An absent result leaves the request unresolved. Do not resubmit.
2. For execution, supply and account balances, follow the [Docker observer guide](observer/README.md). Verify a known prefix independently on a clean machine with just the [31 public ledger records](ledger) or the exact ZIP. Signer state is never needed. A verified prefix cannot tell you whether a higher block exists.

1. Comparez l’empreinte de la Genèse aux preuves de terrain. Lancez la vérification des signatures. Cherchez l’identifiant de l’enveloppe d’origine. Une absence laisse la demande en suspens. Ne la renvoyez pas.
2. Pour vérifier l’exécution, la masse monétaire et les soldes, suivez le [guide Docker](observer/README.md). Rejouez l’historique sur une machine vierge avec les seuls [31 fichiers publics](ledger) ou l’archive exacte. Aucune clé privée n’est requise. Un bloc plus récent pourrait exister.

| Height / Bloc | Operation / Opération | Envelope SHA-256 / Empreinte de l’enveloppe |
| --- | --- | --- |
| 13 | 250 atoms, response lost / 250 atomes, réponse perdue | `352e91686ddb0ad244e843b8bdd6f6845e6d88862f69e4b0cd750287987f31a0` |
| 14 | 700 before shutdown / 700 avant l’arrêt | `58ddcb6fb51760d8479ff2a3f1d4da4a0ea10f622fa74e0c48306a6727c360ed` |
| 15 | 888 after restart / 888 après redémarrage | `d43b97d82079469e4434f9414f0add0323fc5a53cf5c617be0abbbccb265899a` |

### Compare a saved receipt / Comparer un reçu enregistré

[Offline instructions / Marche à suivre hors ligne](identity/README.md)

The reader can save a public JSON receipt for each of the five verified transfers. The unsigned file carries no authority. Both readers derive the transfer from the signed archive. Only use an original ID obtained separately. Run the native observer with `--reconcile` for independent state replay. Its report has a different format. Compare the ID, actor, recipient, amount, fee, height, block and witness digest. No check here establishes the current chain tip.

Le lecteur permet d’enregistrer un reçu public en format JSON pour chacun des cinq transferts vérifiés. Ce fichier non signé ne confère aucun droit. Les deux lecteurs reconstituent le transfert à partir de l’archive signée. Utilisez un identifiant d’origine obtenu séparément. Lancez l’observateur natif avec `--reconcile` pour rejouer les états de façon indépendante. Son rapport est dans un autre format. Comparez l’identifiant, l’expéditeur, le destinataire, le montant, les frais, la hauteur, le bloc et l’empreinte de l’attestation. Ces vérifications ne permettent pas de connaître la hauteur actuelle de la chaîne.

## Constitutional evolution / Évolution constitutionnelle

[Reproduce the native admission result and recover a lost response](observer/README.md) · [Reproduire la décision d’admission et retrouver un paiement](observer/README.md) · [H15 JSON](transition.json)

**HOLD** · The original validator cannot accept a successor instruction. The observer checks the complete witnessed state, inspects all 37 other action tags and confirms that a correctly shaped transfer without signatures still fails. This result does not enable participation. In the [English reader](https://montrealai.github.io/CRYPTOGENESIS/test-y/index.html#blocks), try the lost response at block 13. Verification uses only the public records. Your search stays local.

**EN ATTENTE** · Le validateur d’origine ne peut accepter de changement de protocole. L’observateur vérifie l’état attesté au complet, teste les 37 autres types d’opérations et confirme le refus d’un paiement conforme sans signatures. Ce résultat n’ouvre pas la participation. Dans le [lecteur français](https://montrealai.github.io/CRYPTOGENESIS/test-y/fr.html#blocks), essayez la réponse perdue au bloc 13. Seuls les fichiers publics sont nécessaires. La recherche reste locale.

## Local WALLET ∞ / Portefeuille local

[Create or recover an offline identity](https://montrealai.github.io/CRYPTOGENESIS/test-y/index.html#wallet) · [Créer ou récupérer une identité hors ligne](https://montrealai.github.io/CRYPTOGENESIS/test-y/fr.html#wallet) · [Format and user guide / Format et guide](identity/README.md)

The dedicated TEST-Y wallet binds directly to the original Genesis. It creates local, unregistered identities. The separate unchanged RC9 browser build requires its own authenticated network profile. Never substitute the checkpoint index for a profile.

Le portefeuille TEST-Y dédié s’appuie sur la Genèse d’origine. Il crée des identités locales non inscrites. La version RC9 d’origine requiert un profil réseau authentifié distinct. Ne remplacez jamais ce profil par l’index des blocs.

## Architecture and recovery / Architecture et reprise

- [Installed #426 service](https://github.com/MontrealAI/CRYPTOGENESIS/tree/cf97c8d2372962af6139e35fb7949cb2ed088c83/research/genesis_test/constitutional_experiment/serve) · 3/4 validators and 2/3 witnesses sign with both native families. The original disk unlocked after a cold restart of the **same** instance. The H14 witness digest survived unchanged and H15 then finalized. This proves neither independent custody nor operation after losing the host.
- [Execution guard](../../research/genesis_test/constitutional_experiment/serve/stage.py) and [admission](../../research/genesis_test/constitutional_experiment/serve/continuity.py) · after H12 only one owner-authorized visitor → builder transfer per block with fee 9 and exact height and nonce. No independent spending, public enrollment, new contracts, replacements or general governance operations are available through that path. Changing the client cannot change the Genesis-bound validator rules.
- A returning operator must reconcile the highest authenticated witness and all durable vote records before resuming. If a signer or coordinator is lost, preserve evidence, stop signing, isolate the old instance and prove exclusion under the applicable authority before attempting replacement. Never copy a running signer, reset its journal or create a substitute Genesis. No automatic takeover is approved here.
- The static reader has no operational network access. It checks the ZIP and each record, the original Genesis, block links, two signature families on every authorization and vote, witness statements and the final tip. Native replay separately checks the execution rules. The [machine-readable index](https://montrealai.github.io/CRYPTOGENESIS/test-y/network.json) exposes a historical prefix, empty permissions and no submission endpoints. Treat identifiers as opaque strings. Supply is a string in atoms. A balance grants no right to spend.

Le même disque chiffré a repris sur la même instance. Le point de contrôle 14 est resté identique et le paiement suivant a été finalisé au bloc 15. Une perte de l’hôte et le remplacement indépendant du signataire restent à qualifier. Vérifiez le dernier point authentifié et tous les journaux de vote avant toute reprise. En cas de perte, suspendez la signature et isolez l’ancien hôte. Ne dupliquez jamais un signataire, ne réinitialisez jamais son journal et ne créez pas de Genèse de remplacement. Après le bloc 12, seul le transfert du visiteur inscrit au créateur reste admis. L’index public ne confère aucun droit de dépenser.

## Software and compatibility / Logiciels et compatibilité

| Scope / Portée | Evidence / Preuves |
| --- | --- |
| TEST-Y H4–5 | EVM Osaka register deployment and call / Déploiement et appel du registre Osaka |
| TEST-Y H6–12 | Native Wasm fungible asset and NFT creation, issuance and transfer / Création, émission et transfert d’actifs fongibles et uniques en Wasm natif |
| Laboratory only / Laboratoire | [ERC-20, ERC-721, ERC-1155 and escrow](../../qualification/prague/assets/MATRIX.md) · [Solidity, Vyper, Foundry, Hardhat, ethers.js, viem, web3.js](../../qualification/prague/developer/MIGRATION.md) · [Agent authority and budgets](../../qualification/prague/participants/README.md) |
| RC9 TEST offline / hors ligne | [Exact #427 CI](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52572686841) · [Both unchanged ZIPs](downloads) · [Rebuild and compare](../../research/genesis_test/constitutional_testnet/PAIRED.md). The observer and validator exercises have their own histories. La simulation RC9 est distincte de TEST-Y. |
| Docker | TEST-Y state observer and RC9 supervised validator rehearsal target Linux AMD64. Both use different inputs. Les deux exercices Docker ciblent Linux AMD64 avec des données différentes. |

Use the [RC9 run](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/52572686841) for exact per-platform consumer coverage. A desktop wallet check does not qualify a validator host. Verify both ZIPs against the original build at `531461ada34801c945e6c947523819f7952b7063`. The common TEST wheel is `785925266c7e47f359e506531ecd0d9a6faed6cf8995e5cb2e149cbc4dd3ceaa`. Compare the original source and digests through a trusted channel. A checksum from the same server alone cannot authenticate a publisher.

Vérifiez les plateformes dans le rapport RC9. Un essai de portefeuille sur ordinateur ne qualifie pas un hôte de validation. Comparez les deux archives à la compilation d’origine par un canal de confiance. Une empreinte provenant du même serveur ne suffit pas à authentifier l’éditeur.

## Reproduce / Reproduire

From repository root / À la racine du dépôt

```sh
(cd wallet-adapters/browser && npm ci --ignore-scripts --no-audit --no-fund)
node docs/test-y/source/build-proof.mjs
git diff --exit-code -- docs/test-y/proof.js docs/test-y/proof-notices.txt
node docs/test-y/source/test-proof.mjs
node docs/test-y/identity/source/build.mjs
git diff --exit-code -- docs/test-y/identity/identity.js docs/test-y/identity/notices.txt
node docs/test-y/identity/source/test.mjs
python3 -m unittest tests.test_stellar_explorer
```

The [publication builder](../../scripts/test_y_portal.py) assembles a deterministic uncompressed ZIP with zero input from operator directories. The signed record ZIP is pinned to `c346da8b70b52ff577244aa67aab0d0d9f5f8e8a547bef4c131b8a5d62b5b32d`. The [published manifest](https://montrealai.github.io/CRYPTOGENESIS/test-y/SHA256SUMS) covers both readers, both RC9 downloads and every deployed TEST-Y resource except itself. Preserve the signed files byte for byte.

Le générateur crée une archive non compressée à partir de la liste fermée des fichiers publics. Le manifeste couvre chaque ressource TEST-Y publiée, sauf le manifeste lui-même. Préservez chaque octet des fichiers signés.

### Additional independent checks / Vérifications indépendantes

Run from the repository root. The first check uses only a published zero-entropy interoperability vector with the pinned RC9 package on Debian AMD64 and OpenSSL 3.5+. Never use a public test vector for custody. The second needs Python Playwright, a Chromium executable with sandbox support and the folder containing the downloaded TEST-Y wallet ZIP. It creates only temporary TEST identities, tests recovery in separate contexts and rejects a locally hosted copy. Passing on one machine cannot establish physical second-device acceptance.

Depuis la racine du dépôt, comparez le vecteur public RC9 sous Debian AMD64 avec OpenSSL 3.5 ou plus récent. Ne réutilisez jamais un vecteur public. Le second essai requiert Playwright pour Python, Chromium avec bac à sable et le dossier de l’archive du portefeuille. Il utilise des contextes séparés sur une même machine. La vérification sur deux appareils physiques reste à faire.

```sh
python3 -IB docs/test-y/identity/source/compare_public.py /lib/x86_64-linux-gnu/libcrypto.so.3
python3 -B docs/test-y/identity/source/browser_check.py "$CHROMIUM" "$DOWNLOADS"
```

To check the full handoff, use the same browser with the staged public site. This test downloads the H13 receipt in both languages and compares it in fresh offline profiles. It also checks a changed amount, a different payment ID and an unknown ID.

Pour vérifier tout le parcours, utilisez le même navigateur avec le site préparé localement. Le test télécharge le reçu du bloc 13 dans les deux langues et le compare dans des profils vierges hors ligne. Il vérifie aussi les cas d’un montant modifié, d’un autre paiement et d’un identifiant inconnu.

```sh
python3 -B docs/test-y/source/check_receipt.py "$CHROMIUM" "$STAGED_SITE/test-y"
```
