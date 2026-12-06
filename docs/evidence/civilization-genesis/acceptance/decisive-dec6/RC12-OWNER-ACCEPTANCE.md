# SOVEREIGN Ω · RC.12 owner acceptance

December 5, 2026 at 22:39 Montréal · December 6 delivery objective  
[English](#english) · [Français](#français) · [Distribution receipt](RC12-DISTRIBUTION.json) · [Canonical qualification](RC12-CANONICAL-QUALIFICATION.json) · [Founding invitation draft](RC12-GENESIS-PIONEERS.md)

## English

**RC.12 is the software candidate for the controlled, valueless four-validator launch review.** It is published and immutable. RC.11 is the public installation fallback with completed clean Linux, macOS and Windows receipts. The controlled launch awaits three-platform RC.12 acceptance, site commissioning and owner review. [RC.12](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.12) · [RC.11](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.11) · [RC.11 clean-machine receipts](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47581915426)

### Software evidence

| Check | Observed result |
| --- | --- |
| Canonical source | `86b5dbd2a4f0d455a1c33411423fd4a91e31b2aa`. All 25 enrolled workflows passed. 86 jobs passed and the optional full-native-history job skipped as allowed by the roster. All 22 producer inputs matched the exact source and signed release provenance. |
| Publication | Release **470867218** is immutable and contains 38 assets. The exact tag, publisher identity, manifest signature and full digest inventory were verified. The manifest SHA-256 is `25019a9f03a69bb274c15c676adbf396c19a0549964ca85f2a1b22781971684e`. |
| Public download and local installation | The public RC.12 wheel installed in a fresh Linux environment and passed diagnostic and independently pinned block-3 replay. The Linux wallet installer and launcher ran. The macOS and Windows wallet archives matched their authenticated digests and ZIP integrity checks. |
| Standalone Linux validator | The ELF matched its authenticated digest. The local loader lacked `libpython3.14.so.1.0`. The workspace disconnected while the required runtime was being retrieved. The standalone ELF diagnostic remains open. |
| Clean Linux, macOS and Windows | The pinned verification branch is ready. A signed-in maintainer still needs to start the dedicated public-consumer run. |

The published wheel and operator deployment kit match the earlier local build byte for byte. The RC.11 wheel and the RC.12 wheel in stock and supervised modes restored the same valueless archive to block 19. The initial installer rehearsal validated one role in a disposable Debian root and passed systemd unit verification. Both canonical hosted archives authenticated 17 signed role receipts against the pins in their returning-validator logs. [Checks](https://github.com/MontrealAI/CRYPTOGENESIS/commit/86b5dbd2a4f0d455a1c33411423fd4a91e31b2aa/checks) · [Publisher](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47601905376) · [Hosted source ceremony](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47599392012) · [Public consumer workflow](https://github.com/MontrealAI/CRYPTOGENESIS/actions/workflows/testnet-published-consumer.yml)

### Four-validator commissioning

The controlled profile has four enrolled validators, with a quorum of three for the verified four-seat ceremony. Network expansion follows launch through qualified governed evolution. [Four-seat ceremony](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47599392012/job/145923911120)

| Acceptance item | Evidence required at the authorized site |
| --- | --- |
| Enrollment and continuity | Bind the four designated validator identities, signed proof of possession and authenticated transport topology to the authorized genesis, release and trusted checkpoint. Preserve the incumbent validator histories and backup infrastructure. |
| Durable signing custody | Verify one active signer per enrolled identity and continuity of its live journal. For any planned replacement of a signer, fence the incumbent before another process uses that identity. |
| Independent observation | Use a separately administered, keyless observer with its own enrolled transport credential and independently retained checkpoint. Record its authenticated view of certified progress. |
| Persistent operation and recovery | Record actual service status and advancing certified checkpoints. Verify a scheduled backup by restoring it into a fresh keyless destination against the observer’s checkpoint. Preserve the existing backup and retain the operator and observer receipts. |
| Acceptance | Obtain the decision on the applicable commissioning requirements and the owner’s integrated review. The enrolled 72-hour stress and 30-day sustained criteria apply pending an independently accepted prospective equivalent. |

The available Ubuntu site receipt confirms an isolated RC.11 installation and keyless recovery at block 3 with 1,000 TEST. The four running validators and their backup were preserved. Site records for enrolled successor topology, exclusive custody, separate observation, actual service start, certified progress and scheduled recovery are pending. [Ubuntu receipt](https://github.com/MontrealAI/CRYPTOGENESIS/issues/13#issuecomment-7447834458) · [Enrollment handoff](https://github.com/MontrealAI/CRYPTOGENESIS/issues/13#issuecomment-7450501337) · [Ubuntu runbook](https://github.com/MontrealAI/CRYPTOGENESIS/blob/86b5dbd2a4f0d455a1c33411423fd4a91e31b2aa/docs/UBUNTU-TESTNET-SERVICES.md) · [Commissioning review](COMMISSIONING-EQUIVALENCE-REVIEW.md)

### Contract and performance evidence

REVM 43.0.3 matched the output, gas, logs and authenticated storage changes on 12 signed zero-native-value vault calls and passed the 14-case static baseline. EELS applied the certified effects. Full native REVM activation, comprehensive OpenZeppelin compatibility and comparable distributed superiority remain separate work. [Signed replay comparison](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e4961b8559e563a713c3bbf72f1df5bdcd43b207/docs/CONTRACT-PERFORMANCE-ASCENSION.md)

## Français

**La RC.12 est la version logicielle soumise à la revue du lancement contrôlé avec quatre validateurs sur le réseau d’essai sans valeur.** Elle est publique et immuable. Les essais d’installation publique de la RC.11 sur Linux, macOS et Windows sont complets. La mise en service attend les essais de la RC.12 sur les trois plateformes, les preuves du site et la revue du propriétaire. [RC.12](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.12) · [Essais RC.11](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47581915426)

Les 25 flux canoniques ont réussi à la révision `86b5dbd2a4f0d455a1c33411423fd4a91e31b2aa`. Sur les 87 tâches inscrites, 86 ont réussi et une tâche facultative a été omise conformément au registre. Le manifeste signé des 38 actifs correspond aux données publiques et à l’attestation du flux de publication. Le paquet Python et le portefeuille Linux publics ont été installés. Le paquet Python a réussi le diagnostic et la relecture du bloc 3. Les archives macOS et Windows ont passé les contrôles d’empreinte et d’intégrité. L’environnement local a été déconnecté pendant la récupération du moteur Python 3.14 nécessaire au diagnostic de l’exécutable autonome Linux. Le flux d’essais sur des systèmes vierges est prêt sur la branche de vérification. [Contrôles](https://github.com/MontrealAI/CRYPTOGENESIS/commit/86b5dbd2a4f0d455a1c33411423fd4a91e31b2aa/checks) · [Publication](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47601905376) · [Essais publics](https://github.com/MontrealAI/CRYPTOGENESIS/actions/workflows/testnet-published-consumer.yml)

Les quatre rôles doivent être liés à la genèse et au point de contrôle autorisés par l’inscription et la preuve de possession. Préserver les validateurs, leurs journaux et leurs sauvegardes. Chaque identité conserve un seul signataire actif. Un observateur sans clé de signature sous administration distincte conserve son propre point de contrôle et atteste la progression des blocs certifiés. Une sauvegarde planifiée doit être restaurée dans un nouvel environnement sans clé et vérifiée sur ce point de contrôle. Les critères inscrits et la revue du propriétaire demeurent applicables. L’expansion du réseau se poursuit après le lancement selon l’évolution gouvernée. [Reçu Ubuntu](https://github.com/MontrealAI/CRYPTOGENESIS/issues/13#issuecomment-7447834458) · [Inscription](https://github.com/MontrealAI/CRYPTOGENESIS/issues/13#issuecomment-7450501337) · [Guide Ubuntu](https://github.com/MontrealAI/CRYPTOGENESIS/blob/86b5dbd2a4f0d455a1c33411423fd4a91e31b2aa/docs/UBUNTU-TESTNET-SERVICES-FR.md) · [Revue de mise en service](COMMISSIONING-EQUIVALENCE-REVIEW.md)
