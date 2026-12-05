# SOVEREIGN Ω — Release Ascension

**RC.9 publication and installation decision — NO-GO at the recorded hosted checkpoint.** The two exact candidates passed 28 of 30 hosted workflows. Both cross-host ceremonies are pending and both PRs remain draft with zero submitted or requested reviews. The shared queue is advancing. Sequences 192 and 193 passed, and sequence 194 began the first cohort. The RC.9 sequences 203 and 205 stayed in their existing positions. No eligible integration or immutable release was asserted.

| Gate | Verified identity and result |
| --- | --- |
| Canonical main | `3dc9812dacf9587ade1e024d2c55e30bbde80f24` |
| Integration PR #67 | `598302b4f7b965f8a4efb46e7ffeb2928da7e932` with 16 of 17 workflows passed |
| Packaging PR #68 | `f382ebdb4e08bd86d5ac25726ddae378324a2029` stacked on exact #67, with 12 of 13 passed |
| Exact ceremonies | #67 run `47449689504` and #68 run `47458711673`, both pending |
| Independent approval | Zero submitted reviews or individual/team requests on either candidate |
| Exact canonical main-push qualification | Awaiting reviewed integration, with 25 workflows and 87 registered jobs |
| RC.9 public registry | Release endpoint returned 404 and the Git tag was absent at readback |
| RC.8 public predecessor | Existing immutable release `468665808`, tag points to `4c0d79cc1a5766e151ebe001aa6554a8da9dffe5`, 38 assets |

[Exact #67 ceremony](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47449689504) · [Exact #68 ceremony](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47458711673) · [Shared queue](https://github.com/MontrealAI/CRYPTOGENESIS/actions/workflows/436227295) · [Machine-readable gate and PR inventory](hosted-gates.json)

The 22:46 Montréal readback on December 4 verified both exact heads again. Each ceremony was pending with zero started jobs and no submitted review. [Fresh hosted readback](hosted-refresh.json)

## Final Release Closure readback

At 23:15 Montréal time on December 4, 2026, the exact RC.9 candidates still had 28 of 30 successful hosted workflows. Both ceremonies were pending with zero jobs and zero artifacts. Both PRs remained drafts with no review submissions or requests. Sequence 195 passed both cohorts. Sequence 196, the exact PR #64 source, was running. [Exact-source run and review record](final-closure-readback.json)

- Run 197 was pending with zero jobs. Its cross-host inputs match successful run 195. The intervening change is confined to the separate qualification workflow, and run 198 covers the current PR #65 head. An Actions maintainer can cancel [run 197](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47433681572) after verifying it is still pending with zero jobs and that [run 198](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47434548752) still matches PR #65. Use GitHub's Cancel workflow action and retain the run records.
- Local execution of the exact admission checks rejected the old #67 and #68 revisions at sequences 202 and 204. The same tests admitted the pinned revisions at sequences 203 and 205. Those local results verify the admission logic. Hosted jobs and artifacts remain the basis of the ceremony gate. The h123 archive source at sequence 199 and the cold-start evidence source at sequence 200 were preserved.
- The release remains **NO-GO**. Both pinned heads still need independent approval and successful completion of their enrolled ceremonies. After ordered integration, the final canonical main push must complete its 25-workflow, 87-job roster. The administrator immutability check, signed provenance, public release and clean verification across the supported environments remain open.

### Vérification du 4 décembre 2026 à 23 h 15, heure de Montréal

Les deux révisions RC.9 totalisent **28 procédures réussies sur 30**. Leur cérémonie respective attend encore dans la file, sans tâche lancée ni artefact. Aucune revue indépendante n'a été demandée ou soumise. La séquence 195 a réussi avec les deux cohortes et la séquence 196 est en cours. Un responsable Actions peut annuler la séquence 197 après avoir confirmé qu'aucune tâche n'a commencé et que la séquence 198 couvre toujours la révision actuelle de la PR nº 65. Les contrôles d'admission locaux ont refusé les anciennes révisions des PR nº 67 et nº 68. La décision de publication et d'installation de RC.9 demeure **NO-GO**. [Données vérifiables](final-closure-readback.json)

## Independent review opened on the pinned heads

At 23:45 Montréal time on December 4, both pinned PRs were ready for review and their ceremonies remained enrolled. Sequence 197 passed all 17 jobs, closing its cancellation handoff. Sequence 198 passed its own 17 jobs, and a local offline replay of its downloaded proof bundles authenticated 7 and 10 signed participant receipts and each three-block archive. [Current source and queue record](review-open-readback.json) · [PR #67 review brief](https://github.com/MontrealAI/CRYPTOGENESIS/pull/67#issuecomment-7431734317) · [PR #68 review brief](https://github.com/MontrealAI/CRYPTOGENESIS/pull/68#issuecomment-7431943388)

The Prague v4 wallet preview finding was reproduced and a targeted correction passed source and installed-wheel regression checks. The correction awaits integration and renewed hosted qualification on its exact source. [Review finding, tested patch and reproduction](temporal-wallet-preview.md)

Les deux révisions épinglées sont ouvertes à l’examen indépendant. La séquence 197 a réussi et sa demande d’annulation a été retirée. Le correctif du portefeuille Prague v4 a réussi les essais dans les deux arbres de sources et dans un paquet Linux installé. La décision de publication demeure **NO-GO**. [Résultats et correctif](temporal-wallet-preview.md)

## V5 public node state finding

The current exact heads passed the installed historical state and domain checks. A new public-state serialization finding also has a reproduced failure, tested patch and installed-wheel evidence. [Current finding and evidence](v5-node-state-review.md)

## Completed qualification

- Exact #68 passed all **31 release-control tests**. Two builds from source tree `00aba0a1ccb1da06c4120d877fcc54e641a017c1` gave identical wheel SHA-256 `75b80945af91c9b2a7c2f1d213e5a9631d0278306af4bd05e5da415a19176c59`. A fresh Linux environment installed that local candidate and passed the actual four governed Prague V5 storage, fee, resource-limit and replay tests. [Release tests](rc9-release-tests.log) · [Installed candidate tests](installed-candidate-prague-v5.log)
- The public immutable RC.8 wheel was freshly downloaded and verified against its pinned manifest and the GitHub attestation constrained to the publisher, repository and hosted source. The Linux installation opened the wallet launcher and independently verified the same h3 certified history through both the public wheel and validator executable. The validator initially refused the bare host because CPython 3.14 shared libraries were unavailable. The released OCI runtime supplied the matching ABI and recovered the test. The replay checked the supplied anchor, history and tip. Anchor freshness was outside that check. The existing hosted public RC.8 verification also records successful Linux, macOS and Windows lanes. [Wheel history](rc8-wheel-history.json) · [Validator history](rc8-validator-history.json) · [Initial ABI refusal](rc8-validator-initial.log) · [Public RC.8 installed verification](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/47262557374)
- Producer Transcendence stays in the separate preview channel. It observed **9.22×** faster local signed production of the frozen 28-call AGIJobManager workload and provides a reproducible installed Linux wheel. The exact public wheel installed in a fresh Linux environment and replayed all 43 frozen certified heights and 28 outcomes. Independent security review, supported-host qualification and governed production adoption remain open. [Producer evidence and preview download](../producer-transcendence/README.md)

[Download existing RC.8 assets](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.8) · [RC.8 release API record](https://api.github.com/repos/MontrealAI/CRYPTOGENESIS/releases/468665808)

## Published releases / Versions publiées

All 11 public release identities match their exact Git tags. The asset register includes every download URL and GitHub’s recorded digest where available. The fresh public installation check in this report applies to RC.8. [Complete asset register](published-releases.json)

| Release / Version | Source | Assets / Fichiers | Immutable / Immuable |
| --- | --- | ---: | --- |
| [sovereign-testnet-v0.1.0-rc.8](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.8) | `4c0d79cc1a57` | 38 | Yes / Oui |
| [sovereign-testnet-v0.1.0-rc.7](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.7) | `c28c8b96ee8a` | 34 | Yes / Oui |
| [stellar-state-evidence-2026-12-03-run-47189721250](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/stellar-state-evidence-2026-12-03-run-47189721250) | `10bd8cbb7bf8` | 8 | Yes / Oui |
| [sovereign-testnet-v0.1.0-rc.6](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.6) | `04df8a947cb3` | 30 | Yes / Oui |
| [sovereign-testnet-v0.1.0-rc.5](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.5) | `2804e9019a70` | 27 | Yes / Oui |
| [sovereign-testnet-v0.1.0-rc.4](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.4) | `fc7292966425` | 27 | Yes / Oui |
| [sovereign-testnet-v0.1.0-rc.3](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.3) | `75fac79ccd18` | 25 | Yes / Oui |
| [sovereign-testnet-v0.1.0-rc.2](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.2) | `b8bf59a10fcd` | 24 | Yes / Oui |
| [sovereign-testnet-v0.1.0-rc.1](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.1) | `c8598d668386` | 23 | Yes / Oui |
| [sovereign-foundation-v0.1.0-alpha.1](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-foundation-v0.1.0-alpha.1) | `08562f88484b` | 15 | Yes / Oui |
| [emergence-evidence-bd17c8c](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/emergence-evidence-bd17c8c) | `bd17c8cc1ae6` | 1 | No / Non |

**RC.8 direct downloads / Téléchargements RC.8**

[Python wheel](https://github.com/MontrealAI/CRYPTOGENESIS/releases/download/sovereign-testnet-v0.1.0-rc.8/cryptogenesis_omega-0.1.0-py3-none-any.whl) · [Linux validator](https://github.com/MontrealAI/CRYPTOGENESIS/releases/download/sovereign-testnet-v0.1.0-rc.8/sovereign-validator-linux-amd64) · [Linux wallet](https://github.com/MontrealAI/CRYPTOGENESIS/releases/download/sovereign-testnet-v0.1.0-rc.8/SOVEREIGN-WALLET-4c0d79cc1a57.tar.gz) · [macOS wallet](https://github.com/MontrealAI/CRYPTOGENESIS/releases/download/sovereign-testnet-v0.1.0-rc.8/SOVEREIGN-WALLET-4c0d79cc1a57-macos.zip) · [Windows wallet](https://github.com/MontrealAI/CRYPTOGENESIS/releases/download/sovereign-testnet-v0.1.0-rc.8/SOVEREIGN-WALLET-4c0d79cc1a57-windows-x64.zip) · [Operator kit](https://github.com/MontrealAI/CRYPTOGENESIS/releases/download/sovereign-testnet-v0.1.0-rc.8/worldwide-operator-kit.zip) · [Checksum manifest](https://github.com/MontrealAI/CRYPTOGENESIS/releases/download/sovereign-testnet-v0.1.0-rc.8/SHA256SUMS) · [Sigstore bundle](https://github.com/MontrealAI/CRYPTOGENESIS/releases/download/sovereign-testnet-v0.1.0-rc.8/SHA256SUMS.sigstore.json)

[RC.8 install and verification / Installation et vérification](https://github.com/MontrealAI/CRYPTOGENESIS/blob/4c0d79cc1a5766e151ebe001aa6554a8da9dffe5/docs/TESTNET-PRERELEASE-RC8.md)

## Reconciled PR dispositions

The machine-readable inventory records the exact head, base, submitted or requested review status, mechanical mergeability, workflow roster and proposed disposition for all 28 open PRs. No open head is an ancestor of current canonical main.

- Exact heads #46, #47, #61 and #63–66 are already ancestors of #67 and #68. Preserve them until the approved canonical result can be checked for closure or linkage.
- Preserve the separate research paths #41–45, #48–49, #52, #55 and #57–59. Reconcile #50, #53, #60 and #62 against the overlapping integrated certified RPC work. Retain #51, #54 and #56 as scoped follow-ups. The snapshot records direct Git blob or parsed-code checks for specific overlaps.
- Keep release candidates #67 and #68 at their enrolled revisions through the queued ceremonies. Neither candidate has completed independent review. No PR was merged or closed as part of this evidence publication.

## Next authorized gates

1. Allow both enrolled ceremonies to complete. Check the 18 jobs for each exact run and validate their artifacts. An independent reviewer must record an approval on each exact PR head. Resolve any material failure on the appropriate candidate using the retained logs and source.
2. Integrate #67 through the authorized repository process. Reconcile #68 against the accepted canonical result and verify which exact-head evidence still applies. Complete the exact canonical main-push roster, including the required 25 workflows and 87 jobs and only the already documented conditional skip cases.
3. An authorized repository administrator must independently check live immutable-release settings. Historical immutable RC.8 metadata describes that release. The current publisher separately requires its narrowly scoped `IMMUTABILITY_READ_TOKEN` of type Administration read.
4. Once the canonical source and authorization are verified, use the official publisher on `release/sovereign-testnet-v0.1.0-rc.9` to build, attest and publish that exact source. Download the resulting GitHub Release assets into clean supported environments and verify provenance, install and actual operational journeys through the public consumer gate.

The administrator can check the live setting through the documented endpoint. Keep the token in approved credential storage.

```bash
gh api --method GET \
  -H 'Accept: application/vnd.github+json' \
  -H 'X-GitHub-Api-Version: 2026-03-10' \
  repos/MontrealAI/CRYPTOGENESIS/immutable-releases --jq .enabled
```

An unauthenticated request returned HTTP 401. The authorized result must be `true`. [GitHub immutability endpoint](https://docs.github.com/en/rest/repos/repos?apiVersion=2026-03-10#check-if-immutable-releases-are-enabled-for-a-repository)

## Rapport français

**RC.9 — décision NO-GO au point de contrôle.** Les deux révisions exactes totalisent **28 procédures réussies sur 30**. Les cérémonies interhôtes de #67 et #68 attendent dans la file active. Les deux demandes sont à l'état de brouillon, sans approbation indépendante. L'inventaire enregistre les 28 demandes ouvertes, leurs révisions, leurs bases, leurs vérifications exactes et les dispositions proposées.

Le paquet local de #68 a été reproduit à l'identique et installé sous Linux. Les **31 contrôles de publication** et les **quatre essais V5** ont réussi. RC.8 demeure la dernière version publique immuable. Son paquet public a été téléchargé de nouveau, authentifié et installé. [Télécharger RC.8](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.8)

Il reste à terminer les deux cérémonies, recueillir l'approbation indépendante, intégrer #67 puis réconcilier #68, valider les **25 procédures et 87 tâches** sur la révision canonique exacte, obtenir la preuve d'immuabilité de l'administrateur, puis publier et installer les vrais artefacts publics sur les systèmes pris en charge. La campagne h46 a conservé son circuit opérationnel distinct.
