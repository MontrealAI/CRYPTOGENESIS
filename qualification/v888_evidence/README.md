# 🌌♾️ SOVEREIGN Ω v8.8.8 — CONSTITUTIONAL TESTNET

**Qualification is non-negotiable.** Every change must preserve ownership, obligations and independently verifiable history. The v8.8.8 designation identifies the proposed TEST environment. The original v3.3.3 reference remains fixed.

*Beyond Quantum Resistance. Toward Superintelligent Cryptographic Resilience.*

This is a research ambition. No claim of protection against unknown adversaries or future capabilities is warranted. Require measured performance, independent review and a demonstrated ability to replace technology under constitutional authority.

## Evidence required before a qualification claim

Each named case requires a separate record. Publish redacted reproducible evidence in #188 and coordinate decisions in #184. Reject unresolved failures, expired evidence and incomplete scope. The following minimums supplement the full native suites and constitutional review.

| Area | Acceptance cases |
|---|---|
| constitution | **allocation** independently reconstruct the approved five allocations and nine decimals. **conservation** reconcile 1 billion valueless TEST through fees and recovery with zero new issuance. **authority** enforce the approved TEST instrument and reject unauthorized decisions. **succession** demonstrate a legitimate handover preserving outstanding obligations. |
| resilience | **migration** rehearse a governed change of verification technology with independent implementations. **downgrade** reject retired policy for new actions. **incident** demonstrate suspension, containment and authorized resumption against declared deadlines. **replay** independently verify historical receipts under the policy applicable at each height. |
| operations | **custody** restore encrypted state independently with exclusive signing. **renewal** observe consecutive witness renewals with both Founder computers offline. **replacement** replace a host and reconcile journals under the same conditions. **shutdown** demonstrate automatic and manual STOP, cleanup and cost reconciliation. |
| SOVEREIGN Ω NODE ∞ (node) | **bootstrap** verify an authenticated clean installation. **finality** verify native quorum and reject insufficient approvals. **partition** demonstrate safe interruption and convergence. **archive** restore certified history from an independent archive after gateway withdrawal. |
| SOVEREIGN Ω WALLET ∞ (wallet) | **english** and **french** independently exercise Open → Discover → Watch → Get TEST → Send → Verify over trusted HTTPS. **recovery** recover the same wallet and receipts on another device across renewal. **duplicates** lose a response and reconcile exactly once. |
| settlement | **native** reconcile a real TEST receipt and balances. **independent** verify from a separate browser and clean native verifier. **isolation** demonstrate disjoint identities and rejection of Community and financial SOV records. **continuity** verify the same receipt after upgrade and infrastructure replacement. |
| productivity | **baseline** preregister a useful scientific or infrastructure task, units, comparison and success threshold. **outcome** measure independently accepted output. **cost** account for energy, compute, materials, labor and failures. **rights** document ownership, consent and authorized reinvestment. **replication** repeat independently and publish uncertainty and negative results. |

For example, compare verified simulation results per kWh for a fixed accuracy target on the same hardware. Count failed runs. Require a second operator to reproduce the gain and report total energy as well as efficiency. Track any reinvestment through the next measured cycle. TEST transfers and projected gains have no realized financial value.

## Qualification non négociable

Une seule Genèse. Une évolution infinie. Chaque évolution doit préserver la propriété, les obligations et l’historique certifié. La résilience face aux technologies futures demeure un objectif de recherche. Aucune immunité universelle n’est démontrée.

Exiger une preuve distincte pour chacun des 29 cas ci-dessus. Vérifier la répartition et la conservation du milliard de TEST, les pouvoirs constitutionnels, la succession, la migration cryptographique et la validité des anciens reçus. Rétablir la garde exclusive, renouveler les attestations et remplacer un hôte avec les deux ordinateurs du fondateur hors ligne. Vérifier les arrêts et les coûts.

NODE ∞ doit démontrer le démarrage, la finalité, la convergence et la restauration indépendante. WALLET ∞ doit permettre en français et en anglais d’ouvrir le portefeuille, de découvrir les nœuds, de suivre les blocs, d’obtenir des TEST, d’envoyer et de vérifier. Confirmer la récupération sur un autre appareil et l’absence de doublon. Vérifier le règlement après remplacement et l’isolement des réseaux.

Mesurer une production utile à précision constante par kWh, publier les coûts complets, vérifier les droits et reproduire le résultat indépendamment. Documenter le réinvestissement et son effet mesuré. Les TEST ne constituent pas un revenu.

## Offline review / Vérification hors ligne

Run from this directory / Exécuter depuis ce dossier.

```sh
python3 -B -m unittest -v
python3 -ISB inventory.py DIRECTORY INDEPENDENT_INVENTORY_SHA256
```

inventory.json contains network (exact title without emoji), genesis and build (lowercase SHA-256), and records mapping case names such as wallet.french to SHA-256 of wallet.french.json. Each case repeats network, genesis and build with gate, environment live-test, result pass, artifact and review digests. Use an independently authenticated inventory pin. Exit 2 means missing records, 1 invalid, 0 structurally complete.

The checker compares declarations and file hashes only. It cannot verify artifact contents, reviewer independence, signatures, freshness or live execution. Independently retrieve and authenticate each artifact and review. Bind approvals to the exact chain and build. Never automate launch from this exit code.

Le contrôle compare uniquement les déclarations et les empreintes des fichiers. Vérifier séparément les pièces, les signatures, la date, l’indépendance des évaluateurs et l’exécution réelle. Un code de sortie nul indique un inventaire complet et ne confère aucun pouvoir de lancement.

*One Genesis. Infinite Evolution.*

## Supplementary signed review / Contrôle complémentaire des signatures

Use Python 3.12 and cryptography 50.0.0 in a trusted environment. Run from this directory with a read-only evidence snapshot, a trusted clock and separately authenticated current policy and inventory digests. Never accept a policy pin supplied only by the evidence producer.

```sh
python3 -B -m unittest -v
python3 -B verify_reviews.py DIRECTORY INVENTORY_SHA256 POLICY POLICY_SHA256
```

The policy JSON has exactly genesis, build, producer, reviewer, start and end. The first two are the approved TEST hashes. The next two are distinct raw Ed25519 public keys encoded as lowercase hex. Times are integer UTC epoch seconds. The start is inclusive and end exclusive. A single policy covers all 29 gates in one review cycle.

For each gate, add the exact artifact bytes at GATE.artifact, the independent report at GATE.report and the review envelope at GATE.review.json. The row's artifact and review fields hash the artifact and envelope respectively. The envelope holds issued, expires, report (report SHA-256), producer and reviewer (hex signatures). Both parties sign the row without review, extended with policy (policy SHA-256), issued, expires, report and their respective role string. Use the exact domain and JSON encoding in verify_reviews.message. See test_reviews.py for an ephemeral fixture. Never use TEST custody keys as review credentials.

This classical signature check supplements the native verification process. It cannot certify post-quantum security. Check independence, current authority, revocation, underlying native signatures, reproducibility, adverse results and scientific validity separately. Even a fully signed synthetic bundle returns HOLD. Never use process success as launch authority.

Utiliser Python 3.12 et cryptography 50.0.0 sur une copie en lecture seule. Authentifier séparément les empreintes de la politique et de l’inventaire. Vérifier l’horloge, les habilitations, les révocations et l’indépendance des personnes. Deux clés distinctes signent chaque dossier et l’empreinte du rapport. Ces signatures classiques ne démontrent aucune résistance postquantique. Vérifier les preuves natives et reproduire les résultats avant toute décision. Même un dossier complet reste en attente de qualification.

## Continuous operation review supplement

See the [private placement and native replay procedure / essai privé](FIELD.md)
for the seven-seat schedule, custody records and staged evidence checks.
The [infrastructure study protocol](STUDY.md) specifies a proposed productive
baseline before any field measurements.

Run from this directory against a read-only, independently obtained bundle.
Use the separately authenticated policy and inventory digests described above.

```sh
python3 -B continuity.py DIRECTORY INVENTORY_SHA256 POLICY POLICY_SHA256
```

This additional check requires the full set of 29 producer and reviewer
signature pairs. The signed `operations.renewal.artifact` must be a JSON
object with schema `sovereign.test.observed-window.v2` (v1 for legacy trials), genesis and build
matching the signed policy, links and intervals. The links object maps each
name in `continuity.LINKS` to the exact artifact digest in the same inventory.
It binds the custody, replacement, shutdown, continuity, independent
settlement and finality records to the window. Never use operational keys
for review signatures. Keep raw private material outside the evidence bundle.

Each interval contains these fields.

| Fields | Meaning |
|---|---|
| begin, end | Integer UTC epoch seconds for adjoining half-open intervals. Include every interruption. |
| from_height, to_height, from_tip, to_tip | Certified heights and native two-part block commitments. The next interval starts at the preceding end. |
| mac_offline, ubuntu_offline, exclusive_signer | Boolean declarations covering the entire interval. Review independent device power records, signer exclusion and restore evidence. |
| renewals | Count consecutive completed witness renewals in this interval only. Verify signatures and expiry against the underlying receipts. |
| outage_seconds, incremental_cents | Nonnegative integers. Any service outage or incremental cost invalidates this window. |
| observation | SHA-256 of the distinct redacted evidence file named DIGEST.observation in the same directory. Include probe times, independent clocks, availability, failed probes and source references. |

Record actual uninterrupted seconds. Only historical v1 requires 259,200 seconds.
The Founder decides when qualification ends. Require chain progress, both computers offline, zero
incremental cost and at least two renewals. Do not add time across networks,
builds, gaps or simulated clocks. Restart the observation window after a break.
This checker validates signed declarations, attached bytes and interval
consistency. It cannot establish the truth of the underlying logs, omission
of incidents, reviewer independence, hardware power state, actual custody,
or validity of native proofs. Reproduce these separately. A successful review
still returns HOLD and no authorization.

La vérification exige 29 paires de signatures. Seule la version historique v1
exige 72 heures. En v2, mesurer la durée réelle sans interruption
sur la même installation. Les deux ordinateurs doivent rester hors ligne.
Examiner séparément les journaux, les preuves de garde exclusive, les coûts
et les reçus natifs. Le résultat ne permet aucune mise en service.
