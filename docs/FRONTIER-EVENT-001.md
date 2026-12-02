# Frontier Event 001 · Structured lattices

**Decision · Retain ML-DSA-65 and SLH-DSA-SHA2-128f. Advance independently grounded reserve and migration work.**

CIRG concluded on November 30, 2026 that the reported quantum method changes the asymptotic assessment for certain structured lattices. At deployed NIST parameters, its estimated resource cost greatly exceeds prior estimates, which are already beyond practical reach. Its degree-scaling regime differs from ML-DSA's fixed degree of 256. The practical ML-DSA-65 compromise trigger remains unmet. [CIRG assessment](https://cirg.org/statements/1/) · [FIPS 204](https://csrc.nist.gov/pubs/fips/204/final)

The four abstracts cover structured-lattice asymptotics, search-problem reductions, low-noise equivalences, and a theoretical foundation for classical public-key encryption. The reviewed Git tree pins the four PDFs and Lean 4 artifacts. Anthropic reports 132 main statements, 190 detailed statements and 63 machine-model statements. Its departures document describes differences between the printed resource measures and the modeled machine steps. Independent Lean kernel replay and independent review of every theorem's assumptions remain open. [Pinned Anthropic research](https://github.com/anthropics/formal-math/tree/487d55985d80f85f6b749248c513ec43eae38336/lattices)

| Stage | Executed result |
| --- | --- |
| Anticipate | Classify the primary release as an asymptotic research watch. Retain the Git tree, four paper digests and formalization scope in the campaign receipt. Future source revisions enter the bounded observer. |
| Invent | Introduce a typed structured-lattice dependency and an executable way to route reviewed evidence to the enrolled policies it affects. Compare the existing policy, an independently enrolled reserve and a reserve with a shared mathematical assumption. |
| Verify | Replay the seven-block valueless PQ-only archive and its fourth block. The recorded preparations support recovery from isolated spending custody loss and are consumed by the certified migration. Under the separate modeled complete lattice-family loss, the existing profile retains the ownership bound and has zero clean validators for signing. Its immutable rules block retirement below two eligible families. |
| Evolve | Retain the existing pair. A future independent reserve could sustain authorization after one modeled loss. At that point it has two clean families and another loss requires a verified replacement. A reserve sharing the lattice assumption cannot meet every required single-loss case while preserving the modeled safety condition. |
| Compound | Reuse the source-to-dependency instrument on an IETF draft for append-only transparency receipts. It routes the signal to historical trust and zero enrolled signing policies. The incumbent archive verifier rejects an earlier commitment presented as the terminal pin. Conventional direct review agrees. The experiment establishes transfer of the instrument and no performance or quality advantage. [IETF draft](https://datatracker.ietf.org/doc/draft-ietf-scitt-receipts-mmr-profile/) · [SCITT architecture](https://www.rfc-editor.org/info/rfc9943/) |

## Reserve qualification

FAEST, SDitH and SQIsign remain Round 3 candidates. The SQIsign lane adds a separately built Rust verifier that shares reference design lineage. On x86-64 it accepted 100 published Level I vectors and three fresh C signatures and rejected all 412 controls. This qualifies one-way interoperability. Independent cryptographic and implementation review, production parameters, Arm64 and custody remain admission gates. [NIST Round 3](https://csrc.nist.gov/projects/pqc-dig-sig/round-3-additional-signatures) · [Measured evidence](../evidence/sovereign-sqisign-rust-interop.json) · [Reproduction](SOVEREIGN-SQISIGN.md)

## Reproduce

```sh
make pq-only frontier-event PQ_NETWORK_DIR=runs/pq-event-history \
  FRONTIER_EVENT_OUTPUT=runs/event-001-evidence
```

Use fresh output directories. The campaign writes its checks and two linked research records to `campaign.json` and `retained/`. The successor evaluates source routing and terminal checkpoint binding. Verifying the proposed IETF receipt encoding and operating an independently witnessed log are separate acceptance tests.

For future publisher revisions, use the existing source observer and the bounded replay command. A changed source reopens the relevant blocker with its prior and current evidence. Human review confirms what the publisher changed before a release decision. [Observer and replay](SOVEREIGN-RESEARCH.md)

## Français

**Décision · Conserver ML-DSA-65 et SLH-DSA-SHA2-128f. Accélérer la qualification d’une réserve indépendante et les essais de migration.**

Selon CIRG, l’étude modifie l’analyse asymptotique de certains réseaux structurés. Pour les paramètres NIST actuels, le coût quantique estimé reste très au-delà de la faisabilité. Les quatre articles et les artefacts Lean sont identifiés par empreinte. La vérification indépendante des preuves Lean reste à faire. [Évaluation de CIRG](https://cirg.org/statements/1/)

L’essai rejoue sept blocs certifiés. Les clés préparées de récupération offrent un chemin distinct lorsque la garde des clés de dépense est indisponible. Une perte complète de la famille fondée sur les réseaux laisse la propriété dans les limites du modèle et prive le réseau d’un quorum de signature. Le profil actuel empêche alors le retrait de la famille sous le seuil de deux.

L’étude suivante applique le même instrument au projet IETF de reçus de transparence. Le résultat concerne les points de contrôle et ne modifie aucune politique de signature. La comparaison avec l’examen direct donne la même décision. La qualification cryptographique complète de SQIsign, l’admission d’une réserve, le réseau permanent et l’amélioration récursive restent à démontrer.
