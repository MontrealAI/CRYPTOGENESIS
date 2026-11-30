# Operation TRANSCENDENCE

The first qualification derives cryptographic dependencies from a certified archive, asks which policy can preserve ownership and signing after a modeled loss, and checks a proposed consensus handover against the fixed-lock incumbent. The observed chain, hypothetical defenses and protocol candidate each have their own evidence.

[Frontier Event 001 and successor investigation](FRONTIER-EVENT-001.md)

## What the evidence supports

| Capability | Verdict | Evidence and conditions |
| --- | --- | --- |
| Correlated classical failure | VERIFIED | The seven-block disposable PQ-only archive has authenticated spending and validator enrollments. Both approved families remain available under the modeled classical failure. |
| Threat Graph | PARTIALLY VERIFIED | Pinned archives supply the role, family, version, threshold and retirement data. The graph propagates abstract incidents and assesses spending, prepared recovery, governance, finality and native retirement separately. Platform, entropy, custody, network and witness independence require separate evidence. |
| Policy Foundry | VERIFIED | Within the three-credential finite model, the synthesized authorization rule agrees with an exhaustive truth table across 2,048 availability and threat-policy pairs. The conventional assumption-group policy ties it on the measured cases. |
| Post-quantum regeneration | NOT VERIFIED | If a qualified third family were independently enrolled, two surviving families could authorize in the single-loss model. A second loss still exceeds the remaining margin. If the reserve shares the modeled lattice assumption, the safe policy loses availability after a hash-signature failure. The current PQ-only genesis blocks retiring either family. |
| Native BFT and distributed operation | PARTIALLY VERIFIED | The bounded handover candidate recovers from 200 more split-lock states than fixed locks across 4,011 explored states. A four-validator offline prototype also verifies 24 native PQ signatures across four quorum proofs and preserves its state across two SQLite reopenings. Distributed scheduling, interrupted writes, roster transitions and independent operators remain open. [Round handover model](ROUND-HANDOVER.md) · [Signed transcript](ROUND-TRANSCRIPT.md) |
| Research inheritance | PARTIALLY VERIFIED | The pinned FRONTIER workflow and a conventional persistent verifier agree on the four outcomes and tie in native verification calls. Both qualify their own retained prefix and reject incompatible dependencies. The evidence establishes exact reuse on these successor missions. [Reproduction](SOVEREIGN-RESEARCH.md) |
| Autonomous invention, recursive improvement and meta-improvement | NOT VERIFIED | Each requires an accepted construction or improved research procedure on fresh tasks against the strongest applicable matched control. |
| Historical integrity | PARTIALLY VERIFIED | All five original archives retain their original signed interpretation. The new analysis verifies genesis and terminal commitments before reporting. Independent anchor distribution and freshness remain operational dependencies. [Historical replay](HISTORICAL-COMPATIBILITY.md) |
| Governance firewall and launch infrastructure | PARTIALLY VERIFIED | The research programs consume public archives and emit local advisory reports. Activation still uses the native protocol and signing paths. Independent host administration, physical custody, and sustained fault and recovery tests remain open. [Launch and custody gates](SOVEREIGN-GATES.md) |
| External review | BLOCKED | Requires independent cryptographic, distributed-protocol and custody assessment against an identified release, plus closure and retest of release-blocking findings. [Audit packet](SOVEREIGN-EXTERNAL-REVIEW.md) |

## Reproduce

OpenSSL 3.5+, libsodium and Python 3.12+ are required for the native signed fixture. Use fresh output directories.

```sh
make pq-only adaptive-resilience PQ_NETWORK_DIR=runs/transcendence-pq \
  TRANSCENDENCE_OUTPUT=runs/transcendence-evidence
make round-handover
python -m unittest tests.test_transcendence tests.test_round_handover -v
```

The first command generates a valueless four-validator history with test keys. The second phase replays the public fixture using its expected commitments and emits `threat-graph.json`, `policy-foundry.json`, `round-handover.json` and `qualification.json`. The fixture commitments identify the test input. On an operator archive, obtain both commitments through an independent trust channel.

```sh
make threat-graph policy-foundry THREAT_ARCHIVE=public/ledger.jsonl \
  THREAT_CHAIN_ID="$CHAIN_ID" THREAT_TIP="$FINAL_TIP" THREAT_ACCOUNT=alice
```

Compare the ownership bound with the available clean quorum. Availability depends on healthy transport, compatible locks and an admissible proposal. Verify enrollment and possession proofs for the destination policy before relying on a migration. The witnessed English and French explorer displays the modeled bounds at its pinned checkpoint. It labels the conditions separately from certified history.

## Research traceability

| Source and mechanism | Applied in | Qualification |
| --- | --- | --- |
| *Surf the Exponential — The Missing Move*, research edition 1.2.0. Turn a material claim failure into a discriminating experiment. | Policy Foundry treats simultaneous safety and liveness under a shared lattice assumption as the claim to test. | The fallback required after hash-family loss is the pair excluded by the shared-compromise assumption. Both the synthesized rule and the conventional assumption-group rule preserve the safety floor. |
| *Learning to Build*, research edition 1.1.0. Retain a verified means and evaluate it on successor work. | Replay the same archived prefix through the pinned FRONTIER components and an independently populated conventional verifier memo. | The controls replay fresh successor signatures and discard evidence when the input or verifier scope changes. Both persistent implementations tie on verification calls. |
| *Transformational Autonomous Enterprises*, executable edition of October 23, 2026. Revalidate evidence against the changed mission and establish authority separately. | Bind retained history assurance to the verifier, public prefix, source observation and qualification scope. | The altered-dependency case requires fresh verification. The retained memo and its advisory verdict have no approval role. |
| *Out-Reflect*, revised edition of October 21, 2026. Challenge the evaluator with an independently structured test. | Check the policy synthesizer against a finite truth table and exercise the round-handover model with the proof requirement removed. | The truth table agrees on the declared universe. The lock-control test detects the unsafe relaxation. |
| *ALPHA GENESIS FLYWHEEL Ω*. Couple discovery, qualification and retained executable capability. | Execute the pinned HARNESS selector, evidence Graph, Successor workflow and Flywheel retention functions in the archive study. | Native call counts cover the initial and successor missions. The conventional baseline is retained. [Pinned implementation](https://github.com/MontrealAI/AGI-Alpha-Invention-Flywheel-Lab/tree/edbbbbe5c20e1bc8a61b599c6419c3727ba2f368) |

## Français

La première qualification relie les inscriptions certifiées aux hypothèses cryptographiques, mesure le quorum disponible et examine les règles natives de retrait. Le graphe et l’explorateur utilisent un historique rejoué avec des empreintes de confiance. Les scénarios du rapport reposent sur les hypothèses indiquées et exigent un transport fonctionnel et des verrous compatibles.

Les sept blocs de l’essai postquantique permettent de vérifier une distinction opérationnelle. La perte de ML-DSA ou de SLH-DSA suspend l’autorisation propre tout en laissant la compromission modélisée sous le seuil de propriété. Une troisième famille indépendante permettrait de continuer après une seule perte dans le modèle. Le rétablissement de la marge exige ensuite une nouvelle défense qualifiée et une migration authentifiée. Le profil actuel bloque le retrait de l’une de ses deux familles.

Le modèle de relève couvre 4 011 états et ajoute 200 cas de reprise au contrôle à verrous fixes. L’intégration du protocole de ronde, la garde matérielle, la conservation et la distribution indépendantes des points de contrôle et l’audit externe demeurent à établir. Les deux méthodes de réutilisation des signatures donnent les mêmes résultats et requièrent le même nombre de vérifications natives sur les missions exercées. La qualification autonome d’un nouvel instrument ou d’une méthode de recherche améliorée exige des cas inédits.

Les commandes ci-dessus produisent des rapports JSON reproductibles et une option de consultation dans l’explorateur attesté. Les empreintes du fichier d’essai servent à identifier le jeu de qualification. En exploitation, obtenir l’engagement de genèse et la tête certifiée auprès d’une source indépendante.
