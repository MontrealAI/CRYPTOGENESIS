# SOVEREIGN Ω · RC.12 owner acceptance

Updated December 6, 2026, Montréal time  
[English](#english) · [Français](#français) · [Distribution receipt](RC12-DISTRIBUTION.json) · [Canonical qualification](RC12-CANONICAL-QUALIFICATION.json) · [Operator handoff](RC12-OPERATIONS-HANDOFF.md) · [Controlled launch policy](RC12-CONTROLLED-LAUNCH-POLICY.md) · [Ecosystem delivery register](ECOSYSTEM-DELIVERY-REGISTER.json) · [Checksums](SHA256SUMS)

## English

**RC.12 is the software candidate for the controlled, valueless four-validator launch review.** It is published and immutable. Clean public installations passed on Linux, macOS and Windows. RC.11 remains the tested fallback. Authorized site commissioning and owner acceptance are pending. [RC.12](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.12) · [RC.11](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.11) · [RC.11 clean-machine receipts](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47581915426)

### Software evidence

| Check | Observed result |
| --- | --- |
| Canonical source | `86b5dbd2a4f0d455a1c33411423fd4a91e31b2aa`. All 25 enrolled workflows passed. 86 jobs passed and the optional full-native-history job skipped as allowed by the roster. All 22 producer inputs matched the exact source and signed release provenance. |
| Publication | Release **470867218** is immutable and contains 38 assets. The exact tag, publisher identity, manifest signature and full digest inventory were verified. The manifest SHA-256 is `25019a9f03a69bb274c15c676adbf396c19a0549964ca85f2a1b22781971684e`. |
| Public download and local installation | The public RC.12 wheel installed in a fresh Linux environment and passed diagnostic and independently pinned block-3 replay. The Linux wallet installer and launcher ran. The macOS and Windows wallet archives matched their authenticated digests and ZIP integrity checks. |
| Standalone Linux validator | The clean Linux x86-64 runner installed and diagnosed the authenticated public ELF and replayed its pinned fixture at block 2. Separately, the owner reported an isolated test of the authenticated RC.12 ELF on the Ubuntu workstation with Python 3.14 and OpenSSL 3.5.9. The diagnostic passed and the copied backup restored keylessly to the trusted block-3 checkpoint. The four running validators and the original backup were preserved. |
| Clean Linux, macOS and Windows | Linux x86-64, macOS Arm64 and Windows x64 passed the dedicated run from the pinned branch. The receipt archives were independently downloaded and matched GitHub’s recorded SHA-256 digests. Installed wheel replays matched the same historical block 2 and all three wallet journeys reached certified block 6. [Run](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47642658807) · [Linux](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47642658807/artifacts/15985482947) · [macOS](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47642658807/artifacts/15984598584) · [Windows](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47642658807/artifacts/15984299219) |

The published wheel and operator deployment kit match the earlier local build byte for byte. The RC.11 wheel and the RC.12 wheel in stock and supervised modes restored the same valueless archive to block 19. The initial installer rehearsal validated one role in a disposable Debian root and passed systemd unit verification. Both canonical hosted archives authenticated 17 signed role receipts against the pins in their returning-validator logs. [Checks](https://github.com/MontrealAI/CRYPTOGENESIS/commit/86b5dbd2a4f0d455a1c33411423fd4a91e31b2aa/checks) · [Publisher](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47601905376) · [Hosted source ceremony](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47599392012) · [Public consumer run](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47642658807)

### Four-validator commissioning

The owner selected four validator identities for the controlled launch profile. The hosted four-seat ceremony verified a quorum of three. Site enrollment and key custody require their own records on the authorized deployment. Network expansion follows launch through qualified governed evolution. [Four-seat ceremony](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47599392012/job/145923911120)

| Acceptance item | Evidence required at the authorized site |
| --- | --- |
| Enrollment and continuity | Bind the four designated validator identities, signed proof of possession and authenticated transport topology to the authorized genesis, release and trusted checkpoint. Preserve the incumbent validator histories and backup infrastructure. |
| Durable signing custody | Verify one active signer per enrolled identity and continuity of its live journal. For any planned replacement of a signer, fence the incumbent before another process uses that identity. |
| Independent observation | Use a separately administered, keyless observer with its own enrolled transport credential and independently retained checkpoint. Record its authenticated view of certified progress. |
| Persistent operation and recovery | Record actual service status and advancing certified checkpoints. Verify a scheduled backup by restoring it into a fresh keyless destination against the observer’s checkpoint. Preserve the existing backup and retain the operator and observer receipts. |
| Acceptance | Obtain the independent review and the owner’s integrated acceptance under the December 6 controlled valueless policy. The owner moved the project’s 72-hour and 30-day programmes to post-launch reliability for this profile. Applicable external requirements retain their authority. |

The RC.11 Ubuntu receipt records an isolated installation and keyless recovery at block 3 with 1,000 TEST. The owner’s later Ubuntu report covers the isolated RC.12 ELF diagnostic and block-3 recovery. Both preserved the four running validators and the original backup. Site records for enrolled successor topology, exclusive custody, separately administered observation, persistent service, certified progress and scheduled recovery are pending. [RC.11 Ubuntu receipt](https://github.com/MontrealAI/CRYPTOGENESIS/issues/13#issuecomment-7447834458) · [Enrollment handoff](https://github.com/MontrealAI/CRYPTOGENESIS/issues/13#issuecomment-7450501337) · [Ubuntu runbook](https://github.com/MontrealAI/CRYPTOGENESIS/blob/86b5dbd2a4f0d455a1c33411423fd4a91e31b2aa/docs/UBUNTU-TESTNET-SERVICES.md) · [Commissioning review](COMMISSIONING-EQUIVALENCE-REVIEW.md) · [Read-only operator evidence collection](RC12-OPERATIONS-HANDOFF.md)

### Integrated evidence through December 6

The authenticated public RC.12 wheel passed 20 checks across five sustained blocks and four disposable TLS validator processes under one administration. The test stopped the first scheduled leader, certified a changed round, restarted the validator, verified peer catch-up and restored a keyless observer. All 5,000 valueless units were preserved. [Isolated quorum rehearsal](RC12-ISOLATED-QUORUM-REHEARSAL.json)

TOKENOGENESIS R3/R4 and R5 are merged with their qualification evidence and unfavorable measurements. VALIDATION INTELLIGENCE R1 is merged and its attested wheel independently reproduced the same signed 11-block TEST payment and keyless recovery. The official bilingual Validation Studio is deployed. An independent HTTPS readback matched all 41 published files. RC.12 is the frozen launch candidate. [R3/R4](https://github.com/MontrealAI/CRYPTOGENESIS/pull/90) · [R5](https://github.com/MontrealAI/CRYPTOGENESIS/pull/91) · [Validation R1](https://github.com/MontrealAI/CRYPTOGENESIS/pull/92) · [Studio readback](RC12-STUDIO-READBACK.json)

### Contract and performance evidence

REVM 43.0.3 matched the output, gas, logs and authenticated storage changes on 12 signed zero-native-value vault calls and passed the 14-case static baseline. EELS applied the certified effects. Full native REVM activation, comprehensive OpenZeppelin compatibility and comparable distributed superiority remain separate work. [Signed replay comparison](https://github.com/MontrealAI/CRYPTOGENESIS/blob/e4961b8559e563a713c3bbf72f1df5bdcd43b207/docs/CONTRACT-PERFORMANCE-ASCENSION.md)

Subsequent qualification merged into the development branch. The isolated REVM worker applied 11 signed
OpenZeppelin UUPS transactions. Stock EELS, supervised EELS and REVM recovered the same state from all
16 certificates. The hosted median replay took 0.453 s with REVM and 1.543 s with supervised EELS on
this archive. These are development receipts for the next qualification cycle. RC.12 is frozen for the
controlled launch. [Merged PR](https://github.com/MontrealAI/CRYPTOGENESIS/pull/96) · [Attested trial](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47666480268)

Verify this package from its authenticated Git revision with `sha256sum --strict -c SHA256SUMS` in this directory.
The list covers the reviewed evidence files and guidance in this package.

## Français

**La RC.12 est la version logicielle soumise à la revue du lancement contrôlé avec quatre validateurs sur le réseau d’essai sans valeur.** Elle est publique et immuable. Les installations publiques de la RC.12 ont réussi sur Linux, macOS et Windows. La RC.11 demeure la version de repli vérifiée. La mise en service sur le site autorisé et la revue du propriétaire demeurent en attente. [RC.12](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.12) · [Essais RC.11](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47581915426)

Les 25 flux canoniques ont réussi à la révision `86b5dbd2a4f0d455a1c33411423fd4a91e31b2aa`. Sur les 87 tâches inscrites, 86 ont réussi et une tâche facultative a été omise conformément au registre. Le manifeste signé des 38 actifs correspond aux données publiques et à l’attestation du flux de publication. Les installations à partir des téléchargements publics ont réussi sur Linux x86-64, macOS Arm64 et Windows x64 à partir de la branche épinglée. Les trois archives de reçus ont été téléchargées indépendamment et authentifiées à l’aide des empreintes SHA-256 de GitHub. Les paquets Python installés ont rejoué le même bloc historique 2 et les trois parcours de portefeuille ont atteint le bloc certifié 6. L’exécutable Linux autonome a aussi réussi le diagnostic et la relecture du bloc 2 sur le banc d’essai Linux. [Contrôles](https://github.com/MontrealAI/CRYPTOGENESIS/commit/86b5dbd2a4f0d455a1c33411423fd4a91e31b2aa/checks) · [Publication](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47601905376) · [Essais publics](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47642658807) · [Linux](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47642658807/artifacts/15985482947) · [macOS](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47642658807/artifacts/15984598584) · [Windows](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47642658807/artifacts/15984299219)

Selon le compte rendu du propriétaire, le diagnostic de l’exécutable public authentifié a réussi séparément sur le poste Ubuntu avec Python 3.14 et OpenSSL 3.5.9. La copie de la sauvegarde a été restaurée sans clé de signature jusqu’au bloc 3 de confiance. Les quatre validateurs en service et la sauvegarde originale ont été préservés.

Les quatre rôles doivent être liés à la genèse et au point de contrôle autorisés par l’inscription et la preuve de possession. Préserver les validateurs, leurs journaux et leurs sauvegardes. Chaque identité conserve un seul signataire actif. Un observateur sans clé de signature sous administration distincte conserve son propre point de contrôle et atteste la progression des blocs certifiés. Une sauvegarde planifiée doit être restaurée dans un nouvel environnement sans clé et vérifiée sur ce point de contrôle. La directive du 6 décembre reporte les programmes de 72 heures et de 30 jours à la qualification après le lancement contrôlé sans valeur. La revue indépendante du site, l’acceptation du propriétaire et les obligations externes applicables demeurent requises. L’expansion suit le lancement selon l’évolution gouvernée. [Politique du lancement contrôlé](RC12-CONTROLLED-LAUNCH-POLICY.md) · [Inscription](https://github.com/MontrealAI/CRYPTOGENESIS/issues/13#issuecomment-7450501337) · [Guide Ubuntu](https://github.com/MontrealAI/CRYPTOGENESIS/blob/86b5dbd2a4f0d455a1c33411423fd4a91e31b2aa/docs/UBUNTU-TESTNET-SERVICES-FR.md) · [Revue historique](COMMISSIONING-EQUIVALENCE-REVIEW.md)

L’essai isolé du paquet Python public de la RC.12 a réussi 20 contrôles sur cinq blocs avec quatre processus de validation. Il a vérifié le changement de tour, le redémarrage, le rattrapage et la restauration sans clés. Tous les processus relevaient de la même administration. Les prolongements TOKENOGENESIS R3 à R5 et VALIDATION INTELLIGENCE R1 sont fusionnés. Les 41 fichiers du site officiel ont été vérifiés indépendamment. La RC.12 demeure la version retenue pour la mise en service contrôlée. [Essai isolé](RC12-ISOLATED-QUORUM-REHEARSAL.json) · [Vérification du site](RC12-STUDIO-READBACK.json) · [Relais opérateur](RC12-OPERATIONS-HANDOFF.md)

La qualification ultérieure a exécuté 11 transactions OpenZeppelin UUPS signées avec REVM. EELS de
référence, EELS supervisé et REVM ont reconstitué le même état à partir des 16 certificats. Sur cette
archive, le temps médian était de 0,453 s avec REVM et de 1,543 s avec EELS supervisé. La RC.12 reste
la version retenue pour le lancement contrôlé. Vérifier les fichiers de ce dossier avec
`sha256sum --strict -c SHA256SUMS` depuis la révision Git authentifiée. [Qualification fusionnée](https://github.com/MontrealAI/CRYPTOGENESIS/pull/96) · [Essai attesté](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47666480268)
