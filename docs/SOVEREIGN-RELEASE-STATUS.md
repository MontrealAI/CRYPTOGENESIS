# SOVEREIGN Ω · RC.9 release control / Contrôle de publication RC.9

[English](#english) · [Français](#français) · [41-gate register / Registre des 41 critères](evidence/civilization-genesis/acceptance/RELEASE-GENESIS.json) · [Open PR dispositions / État des demandes de fusion](evidence/civilization-genesis/acceptance/PR-DISPOSITIONS-RC9.json)

## English

**Hosted RC.9 qualification has passed on both frozen PR heads. Publication remains blocked.** The GitHub approval records are empty for both candidates. An authorized administrator still needs to record the live immutable-release setting. The available public release is the immutable RC.8 with 38 assets. [RC.8 release](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.8)

| Deliverable | Accountable role | Decision | Next required evidence |
| --- | --- | --- | --- |
| Original h46 settlement | Original operator and independent replay reviewer | BLOCKED | Reattach the original execution session and verify live readiness. Publish the terminal certificate and economic reconciliation when the time gate and quorum pass. |
| RC.9 PR qualification | Release engineering lead | PASS | Preserve the two hosted rosters and four independently replayed ceremony bundles. |
| Review and ordered integration | Independent GitHub reviewers and release maintainer | BLOCKED | GitHub approvals on both exact candidates, followed by the canonical merge receipt. |
| Final main-push qualification | Release engineering lead | NOT RUN | Obtain the final main commit, then verify its 25 workflows and 87 enrolled job records. |
| Immutability and publication | Repository administrator and authorized publisher | BLOCKED | Verify the live setting, stage the scoped Actions credential, and obtain the official signed manifest, immutable release ID and asset inventory. |
| Public installations and valueless operation | Independent consumer verifiers and enrolled Ubuntu operator | NOT RUN | Fresh Linux, macOS and Windows receipts and an isolated, durable operating environment. |
| Acceleration and production commissioning | Advancement lead, independent security reviewer and independently administered operators | BLOCKED | Independent acceptance, supported-host and distributed operation. Duration-based evidence requires actual elapsed operation. |

### Exact review and integration

| Object | Commit | Tree | Evidence |
| --- | --- | --- | --- |
| Canonical main at the inspection | `3dc9812dacf9587ade1e024d2c55e30bbde80f24` | `5995d35093508d4a4e08d3a88775a9250a51f48c` | [Main commit](https://github.com/MontrealAI/CRYPTOGENESIS/commit/3dc9812dacf9587ade1e024d2c55e30bbde80f24) |
| PR #67, integration | `ecf8be531443c00cf091953695e32a4a5b3835ce` | `3490b6728b76474f434c593231f469fe7c237e45` | [17/17 workflows](https://github.com/MontrealAI/CRYPTOGENESIS/pull/67/checks) · [Full exact diff](https://github.com/MontrealAI/CRYPTOGENESIS/compare/3dc9812dacf9587ade1e024d2c55e30bbde80f24...ecf8be531443c00cf091953695e32a4a5b3835ce) |
| PR #68, packaging | `60aa6ff1ac8005ecbcca39502bd5581cb4861ddb` | `1a1d3643f57619e924005d6840133b14d547a025` | [13/13 workflows](https://github.com/MontrealAI/CRYPTOGENESIS/pull/68/checks) · [Full exact diff](https://github.com/MontrealAI/CRYPTOGENESIS/compare/ecf8be531443c00cf091953695e32a4a5b3835ce...60aa6ff1ac8005ecbcca39502bd5581cb4861ddb) |

Both final ceremonies passed 18 jobs each. Offline replay authenticated 17 signed validator and witness receipts per run. The installed state checks matched 649 files per candidate against Git and matched both historical readbacks. The three reported findings were resolved. [Ceremony 212](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47490359311) · [Ceremony 213](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47490361037) · [Hosted installed integration](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47490359150/artifacts/15919643945) · [Hosted installed packaging](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47490360937/artifacts/15920546219)

The owner delegated reviewer selection and coordination to the release team on December 5. The team checks the authenticated repository collaborator roster for a qualified reviewer who took no part in developing the changes, then requests `APPROVED` in GitHub on each exact head. Neither PR has a requested reviewer or an independent approval. The public records identified only MontrealAI as a contributor and PR author. The available GitHub connection cannot list collaborators or read the administrator-only live immutability setting. A repository administrator with that access can check the roster, arrange enrollment of an eligible reviewer if needed, and verify immutability through the procedure below. [Delegation on #67](https://github.com/MontrealAI/CRYPTOGENESIS/pull/67#issuecomment-7436276266) · [Delegation on #68](https://github.com/MontrealAI/CRYPTOGENESIS/pull/68#issuecomment-7436276676)

Review the wallet scratch-state and native authorization paths, clock activation and UI labeling, slot authentication and public serialization, conservation of balances and fees, continuity of historical replay, and publisher provenance and cross-platform consumption. The anchored preview uses the earliest executable slot and labels its projected UTC time. Certified time, economic state and the enrolled execution fingerprints retain their authority. [Wallet activation patch and regression](https://github.com/MontrealAI/CRYPTOGENESIS/blob/9bdb3adf81e604cd6ca956b923f976c2cedd56db/docs/evidence/release-ascension/wallet-activation-preview.md) · [V5 state and replay evidence](https://github.com/MontrealAI/CRYPTOGENESIS/blob/047b6d9356fd83de876288682d7977677e247e3f/docs/evidence/release-ascension/v5-node-state-review.md)

The local ordered merge rehearsal reproduced the two qualified trees. After both approvals, merge #67 into `main` through GitHub with its expected head. Verify the resulting tree and ancestry. Confirm #68’s base transition to `main`, the retained head and packaging diff, and the applicable reviews and checks. Use an ancestry-preserving merge, then record the actual canonical commit and tree. The combined tree on the inspected base is the qualified #68 tree shown above. Refresh review and qualification when the actual source or required context changes.

### Publish, authenticate and install

1. On the final main push, verify the exact canonical source against the 25 active registered workflows and 87 job records. The roster names two conditional jobs, Explorer `deploy` and `optional-full-native-history`. Verify their actual dispositions under the existing policy. Retain raw results and artifacts.
2. The repository administrator verifies live Immutable Releases in Settings under Releases and confirms the existing Actions secret `IMMUTABILITY_READ_TOKEN` is configured with repository-scoped `Administration: read`. Record the approved revision, repository, UTC observation time, observed Boolean setting and secret presence without secret values. Post the authenticated record on #68 and retain the publisher run that checks immutability before draft creation and again before public promotion. [Administrator setting](https://github.com/MontrealAI/CRYPTOGENESIS/settings) · [Actions secret settings](https://github.com/MontrealAI/CRYPTOGENESIS/settings/secrets/actions)
3. Once the gates pass, point `release/sovereign-testnet-v0.1.0-rc.9` at the exact qualified canonical commit. Use the existing publisher. Its enrolled inventory calls for 38 assets, including validator and OCI image, three desktop wallet packages, Compute and SDK in the wheel and source, operator kits, histories, SBOMs, checksums and provenance. Source-named assets use the final canonical commit. Retain the draft’s numeric ID if publication needs to resume.
4. From an independent trusted record obtain the tag, full approved source and manifest SHA-256. Verify the actual public release, detached publisher attestation and full asset inventory. Dispatch **Verify published valueless RC on clean machines** on the release-specific verification ref with the approved `source_commit`. Retain the fresh Linux, macOS and Windows receipts and the installed Prague, wallet, historical replay and accounting outcomes. [Exact English and French release procedure](https://github.com/MontrealAI/CRYPTOGENESIS/blob/60aa6ff1ac8005ecbcca39502bd5581cb4861ddb/docs/TESTNET-PRERELEASE-RC9.md)
5. For persistent operation, attach the existing authorized MONTREAL.AI Ubuntu session with systemd service authority. Stage the independently authenticated wheel, runtime, public enrollment and retained checkpoint on a deployment separate from h46. Qualify start, monitoring, restart, backup, keyless restore and operator recovery on that host. [Ubuntu operator runbook](https://github.com/MontrealAI/CRYPTOGENESIS/blob/60aa6ff1ac8005ecbcca39502bd5581cb4861ddb/docs/UBUNTU-TESTNET-SERVICES.md)

Fresh verification of the previous immutable RC.8 authenticated the publisher attestation and linked manifest. The actual downloaded Linux validator and wheel produced identical h2 replay receipts, and the installed wheel reproduced the official CIVILIZATION GENESIS h29 result. The standalone ELF launched with the checksum-verified CPython 3.14.10 runtime. The installed wallet completed funding, transfer, exact retry, rotation, recovery and QR verification through h6 on a disposable four-validator mTLS fixture. The recorded Ubuntu commissioning attempts and their adverse outcomes remain in the operating docket. [RC.8 assets](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.8) · [Fresh verifier receipts](evidence/civilization-genesis/acceptance/RELEASE-GENESIS-READBACKS.json) · [Ubuntu operating evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/38)

### Original h46 settlement

The certified h46 pin and unspent schedule match the retained digests. The last public heartbeat was December 4 at 18:57 Montréal time. The present session only establishes the boot binding and can read the public records. Live supervisor, fence, permit and quorum checks require the original process and mount namespace with the same pinned R12 checkout, installed interpreter, reviewed probe and on-host operator locator. The original operator reattaches that session and runs the pinned launcher in read-only preflight mode. Observe a held fence. Resume a retained unspent campaign only through its existing guarded supervisor. Reconcile an uncertain submission against the original journal, intake and certified history before any further action.

The December 5 prewarm remains scheduled for **16:32 Montréal time**. The preserved certified cutoff is **16:40:14**, and the conservative projected earliest attempt and separate verification are **16:40:42**. Require the original boot, elapsed 86,400 seconds, original permit and authenticated quorum of at least three of the four enrolled peers. The public approval certificate remains pending. Close OPS-05, OPS-06 and OPS-07 against their enrolled acceptance and independently replay the actual payments, bonds, fees, balances, escrow, ownership and liabilities. [Operational evidence and recovery](https://github.com/MontrealAI/CRYPTOGENESIS/blob/245e4389d23981fdd517f349fd9758130e8cbe93/docs/OPERATIONAL-SOVEREIGNTY.md)

### Next release and acceptance

The acceleration evidence retains 9.22× signed production, 16.5× keyless replay and approximately 35× focused worker exchange. The 43 certificates, 28 outcomes and four expected refusals remain pinned. The maintained stock one-shot worker is the qualified execution fallback. The new local maximum-slot test authenticated 7,201 writes, returned 15,967 expected capacity refusals and matched the stock result after load. Independent security disposition and independently administered hosts remain required for production promotion. Enroll those operators for the 72-hour stress and 30-day sustained runs on the exact profile. [Acceleration evidence](https://github.com/MontrealAI/CRYPTOGENESIS/blob/c044936ebb5dcc20f828f9f9f91e7fe3ae39e4d4/docs/evidence/producer-transcendence/NEXT-RELEASE.md) · [Independent operator docket](https://github.com/MontrealAI/CRYPTOGENESIS/issues/13)

The unchanged AGIJobManager constructor retains its documented Geth Prague portability result. The separate adapted comparison retains all 28 matched economic outcomes, including the adverse constructor evidence. The distributed service and full-cost comparison awaits independent operators. [Matched comparison](https://github.com/MontrealAI/CRYPTOGENESIS/tree/f4900cee901fb209f21a15240bfb5b0ee905a37c/docs/evidence/civilization-genesis/adapted-comparison)

The complete open inventory covers 28 PRs. Seven are exact ancestors of the frozen stack. Four product RPC branches have superseded behavior with separately retained research evidence and 12 passing comparison tests. #54 and #56 are next-release source candidates with clean merge rehearsals and combined qualification pending. #51 requires conflict resolution. The audit preserves ten research-only PRs and the negative findings in #44 and #59. Close incorporated or superseded PRs only after verifying final inclusion and preserving the historical evidence. The 41 master decisions retain 10 PASS, 19 BLOCKED, 9 NOT RUN and 3 ABSTAIN. [PR dispositions](evidence/civilization-genesis/acceptance/PR-DISPOSITIONS-RC9.json) · [Current gate evidence](evidence/civilization-genesis/acceptance/RELEASE-GENESIS.json)

## Français

**Les deux révisions RC.9 ont réussi la qualification hébergée. La publication demeure bloquée.** Les approbations GitHub indépendantes et la vérification du réglage immuable en vigueur sont nécessaires. La RC.8 demeure la version publique immuable avec 38 fichiers. [Version RC.8](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.8)

| Livrable | Responsable | Décision | Preuve ou action requise |
| --- | --- | --- | --- |
| Règlement h46 d’origine | Exploitant d’origine et vérificateur indépendant | BLOCKED | Rattacher la session d’origine, vérifier l’état opérationnel et publier le certificat terminal et le rapprochement après satisfaction des conditions. |
| Qualification hébergée RC.9 | Responsable de la publication | PASS | Conserver les flux réussis sur les deux révisions et les quatre preuves de cérémonie rejouées. |
| Examen et intégration | Examinateurs indépendants et mainteneur | BLOCKED | Approuver les deux révisions exactes dans GitHub, puis conserver le reçu de fusion canonique. |
| Qualification sur `main` | Responsable de la publication | NOT RUN | Vérifier les 25 flux et les 87 résultats de travaux à la révision canonique finale. |
| Immuabilité et publication | Administrateur du dépôt et éditeur autorisé | BLOCKED | Confirmer le réglage et l’accès de lecture, puis obtenir le manifeste signé, l’identifiant immuable et l’inventaire. |
| Installation et exploitation | Vérificateurs indépendants et exploitant Ubuntu inscrit | NOT RUN | Reçus Linux, macOS et Windows, puis essai d’exploitation isolé et durable. |
| Accélération et mise en service | Responsable de qualification, examinateur de sécurité et exploitants indépendants | BLOCKED | Revue et exploitation distribuée, avec observations sur la durée réelle. |

Les révisions exactes et leurs arbres figurent dans le tableau commun ci-dessus. La PR #67 a réussi **17 flux sur 17** et la PR #68 **13 sur 13**, y compris les rejeux x86-64 et Arm64. Les deux cérémonies ont réussi **18 travaux sur 18**. Le rejeu hors ligne a authentifié 17 reçus de participants par cérémonie. Les trois constats ont été résolus. L’aperçu v4 et V5 au créneau initial affiche l’horodatage UTC projeté du premier créneau exécutable. Les essais ont vérifié la conservation de l’horloge certifiée, des soldes, de l’engagement d’état et des profils d’exécution. [PR #67](https://github.com/MontrealAI/CRYPTOGENESIS/pull/67) · [PR #68](https://github.com/MontrealAI/CRYPTOGENESIS/pull/68) · [Correctif et essais](https://github.com/MontrealAI/CRYPTOGENESIS/blob/9bdb3adf81e604cd6ca956b923f976c2cedd56db/docs/evidence/release-ascension/wallet-activation-preview.md)

Le 5 décembre, le propriétaire a délégué à l’équipe de publication la sélection et la coordination des examinateurs. L’équipe consulte la liste authentifiée des collaborateurs pour trouver une personne qualifiée qui n’a pas participé à la réalisation, puis lui demande de consigner `APPROVED` dans GitHub sur chacune des deux révisions exactes. Aucune demande d’examen ni approbation indépendante ne figure sur les deux demandes de fusion. Les données publiques ne montrent que MontrealAI comme contributeur et auteur des demandes de fusion. La connexion GitHub disponible ne permet ni de consulter la liste des collaborateurs ni de vérifier le réglage d’immuabilité réservé à l’administration. Une personne disposant des droits d’administration peut consulter la liste, accorder l’accès à un examinateur admissible au besoin, puis vérifier l’immuabilité selon la procédure ci-dessous. [Délégation sur #67](https://github.com/MontrealAI/CRYPTOGENESIS/pull/67#issuecomment-7436276266) · [Délégation sur #68](https://github.com/MontrealAI/CRYPTOGENESIS/pull/68#issuecomment-7436276676)

L’examen couvre la simulation en mémoire, l’activation de l’horloge, l’autorisation native, le stockage authentifié, la réponse d’état publique, les invariants économiques, le rejeu historique et la chaîne d’approvisionnement. Fusionnez #67 dans `main` en préservant sa filiation. Vérifiez ensuite le transfert de la base de #68 vers `main`, la révision et les approbations applicables, puis la fusion. L’essai local a reproduit les deux arbres qualifiés. Consignez le véritable SHA canonique et son arbre.

Après la fusion, vérifiez les **25 flux et 87 résultats de travaux** sur la poussée exacte de `main`. Appliquez les deux exceptions conditionnelles prévues pour l’explorateur et l’historique complet d’état. L’administrateur vérifie en direct l’immuabilité et la présence du secret Actions `IMMUTABILITY_READ_TOKEN` doté de l’accès `Administration: read` limité au dépôt. Consignez le dépôt, la révision, l’heure UTC et le réglage, puis conservez les vérifications du flux avant l’ébauche et avant la promotion publique. Le flux prévoit 38 fichiers. Vérifiez la signature, l’attestation, l’inventaire et les installations téléchargées sur Linux, macOS et Windows. [Procédure de publication bilingue](https://github.com/MontrealAI/CRYPTOGENESIS/blob/60aa6ff1ac8005ecbcca39502bd5581cb4861ddb/docs/TESTNET-PRERELEASE-RC9.md)

Pour l’exploitation durable, rattachez la session Ubuntu autorisée de MONTREAL.AI avec accès à systemd. Utilisez le paquet authentifié, le moteur vérifié, les fichiers publics d’inscription et un point de contrôle indépendant. Éprouvez le démarrage, le redémarrage, la surveillance, les sauvegardes et la restauration dans un environnement distinct du règlement h46. [Manuel Ubuntu](https://github.com/MontrealAI/CRYPTOGENESIS/blob/60aa6ff1ac8005ecbcca39502bd5581cb4861ddb/docs/UBUNTU-TESTNET-SERVICES-FR.md)

Une nouvelle installation Linux de la RC.8 immuable a authentifié l’attestation et le manifeste. Le validateur et le paquet téléchargés ont produit des reçus identiques pour le rejeu au point h2. Le paquet installé a reproduit le résultat officiel de CIVILIZATION GENESIS au point h29. Le validateur autonome a utilisé CPython 3.14.10 après vérification de l’empreinte. Le portefeuille a mené à bien le financement, le virement, la relance exacte, la rotation, la récupération et la vérification QR jusqu’au point h6 dans un réseau d’essai mTLS de quatre validateurs. [Fichiers RC.8](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.8) · [Nouveaux reçus](evidence/civilization-genesis/acceptance/RELEASE-GENESIS-READBACKS.json) · [Essais Ubuntu](https://github.com/MontrealAI/CRYPTOGENESIS/issues/38)

Le point de contrôle h46 et le calendrier non consommé correspondent aux empreintes conservées. Le dernier signal public date du **4 décembre à 18 h 57**, heure de Montréal. L’exploitant rattache la session d’origine et ses espaces de processus et de montage. Vérifiez sur place le superviseur, le verrou exclusif, le permis, le quorum de trois pairs sur quatre et les ancrages temporels. Le préchauffage est prévu le **5 décembre à 16 h 32**. L’échéance certifiée demeure **16 h 40 min 14 s**. La première tentative conservatrice projetée et le suivi indépendant sont à **16 h 40 min 42 s**. Après certification réelle, vérifiez le règlement sans clé et publiez le rapprochement économique. [Dossier opérationnel](https://github.com/MontrealAI/CRYPTOGENESIS/blob/245e4389d23981fdd517f349fd9758130e8cbe93/docs/OPERATIONAL-SOVEREIGNTY.md)

Les mesures d’accélération conservées sont **9,22× en production signée**, **16,5× au rejeu sans clé** et **environ 35× pour l’échange ciblé avec le processus d’exécution**. Le banc local à capacité maximale a authentifié 7 201 écritures et appliqué 15 967 refus de capacité attendus. La revue indépendante, le déploiement distribué et les durées réelles de 72 heures et de 30 jours restent requis. L’inventaire des 28 demandes de fusion et les 41 décisions sont consultables avec leurs preuves. [Accélération](https://github.com/MontrealAI/CRYPTOGENESIS/blob/c044936ebb5dcc20f828f9f9f91e7fe3ae39e4d4/docs/evidence/producer-transcendence/NEXT-RELEASE.md) · [Inventaire](evidence/civilization-genesis/acceptance/PR-DISPOSITIONS-RC9.json) · [Registre](evidence/civilization-genesis/acceptance/RELEASE-GENESIS.json)

Le résultat de portabilité du constructeur AGIJobManager inchangé sur Geth Prague est conservé. La comparaison adaptée conserve les 28 résultats économiques et les refus observés au déploiement. La comparaison des services distribués et des coûts complets attend la participation d’exploitants indépendants. [Comparaison](https://github.com/MontrealAI/CRYPTOGENESIS/tree/f4900cee901fb209f21a15240bfb5b0ee905a37c/docs/evidence/civilization-genesis/adapted-comparison)

## Administrator commands / Commandes administrateur

Run these in the administrator’s authenticated GitHub CLI. The output contains the setting and the secret metadata only.

Exécutez les commandes dans la session GitHub CLI authentifiée de l’administrateur. Seuls le réglage et les métadonnées du secret sont affichés.

```sh
gh api --method GET \
  -H 'Accept: application/vnd.github+json' \
  -H 'X-GitHub-Api-Version: 2026-03-10' \
  repos/MontrealAI/CRYPTOGENESIS/immutable-releases \
  --jq '{enabled, enforced_by_owner}'

gh secret list --repo MontrealAI/CRYPTOGENESIS --app actions \
  --json name,updatedAt \
  --jq 'map(select(.name == "IMMUTABILITY_READ_TOKEN"))'
```

After publication, dispatch the clean-consumer workflow from an authorized Actions account using the independently retained canonical revision.

Après la publication, lancez la vérification depuis un compte Actions autorisé en utilisant la révision canonique retenue de façon indépendante.

```sh
gh workflow run testnet-published-consumer.yml \
  --repo MontrealAI/CRYPTOGENESIS \
  --ref verification/sovereign-testnet-v0.1.0-rc.9 \
  --raw-field "source_commit=$APPROVED_MAIN_SHA"
```
