# SOVEREIGN Ω v8.8.8 · Private field review

**HOLD · No deployment, custody transfer, Genesis, release or spending authority.**
Use paired `sovereign.test.placement.v2` and `sovereign.test.observed-window.v2`
for new observations. The Founder determines closure from evidence. Record the
actual duration. Never extend beyond effective protection or cost coverage.
Preserve historical v1 pairs and their 72-hour exercise unchanged. Never
relabel a signed record. These versions are independent of archive formats. The separate billion-TEST candidate in #354 is a
disposable rehearsal. Never install it as a commissioned network or reuse
Community or financial credentials. No raw operator information belongs in Git.

## Human decisions come first

1. Collect offers through the [existing bilingual call](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-8094245789).
   Ask only for a role, exact UTC availability, independent or shared control
   and explicit consent. A pledge permits no signing, installation or access.
2. Privately confirm the actual control of each host, recovery path, backup,
   administrator and signing service. Trace shared management, emergency access
   and common failure domains. Exclude Founder-controlled seats. Check
   independent reviewers, revocations, conflicts and availability. Keep
   governance, sponsorship, witnesses and validator duties separately accountable.
3. Have independent operators authenticate the adopted TEST instrument, exact
   build, publisher provenance, installation and Genesis. Compare all five
   allocations, decimals and network identifiers. Confirm the cost envelope,
   STOP owner, manual and automatic STOP, cleanup and preservation of state.
   Review separately the resources for the archive and the HTTPS entrance.
4. Before either computer goes offline, require the authorized operators to
   demonstrate independent encrypted restore, former-signer exclusion, a single
   current journal, fresh native settlement, witness renewal and an independent
   receipt replay. Confirm which host is responsible for every dependency.
   Never copy live signing material into a review bundle. Repeat loss and
   replacement under the authorized offline conditions. Preserve adverse results.
5. Use independently clocked evidence covering **both** machines throughout.
   Silence alone is inconclusive. Keep the unabridged probe log, missed samples,
   power or connectivity evidence, native approvals and witness expiries.
   Record actual verification times. Pause claims for any unobserved period,
   missing authority, outage, split history, custody ambiguity or incremental cost.
   Retain failures and start a fresh window after a break. Exercise disruptive
   shutdown tests outside the continuous window. Verify final cleanup.
6. Compare the original receipt, outstanding obligations, balances, fees, nonces
   and pending operations before and after replacement and verifier succession.
   Test English and French HTTPS journeys on physical devices, independent
   browser and native verification, lost responses and restoration across a
   renewal. Use only authorized TEST actions. Preserve the full [29-case list](README.md).

A target start of 28 December 2026 at 00:00 UTC ends 31 December at 00:00 UTC.
That leaves the day for independent review. Entry depends on evidence and
authorization. A planned time is never a start receipt.

## Plan privately

Use a trusted, read-only snapshot and an independently authenticated digest
for each input. Use Python 3.12 with cryptography 50.0.0 from this directory.
No tool here signs, contacts a host or changes a ledger. Do not disclose
private file paths, credentials, names, contact details or access routes.

```sh
python3 -B placement.py DIRECTORY PLACEMENT_SHA256
python3 -B verify_reviews.py --progress DIRECTORY INVENTORY_SHA256 DIRECTORY/policy.json POLICY_SHA256
```

Use [policy.json and the review conventions](README.md) from #351. For
this supplement, genesis is the SHA-256 of the native canonical Genesis bytes.
The policy must remain valid through review. Check the deployed build against
its digest separately. Hash each distinct nonempty redacted supporting file
with SHA-256 and use the name DIGEST.evidence in DIRECTORY. A digest protects
the bytes. Humans must authenticate their origin and claims.

| Private placement.json field | Meaning |
|---|---|
| schema, policy | `sovereign.test.placement.v2` and the policy SHA-256 |
| begin, end | Integer UTC epoch seconds delimiting the proposed operating window, end excluded |
| seats | Reviewed entries for A, B, C, D, W1, W2, W3. Omit unfilled seats. |
| support | Distinct evidence digests for installation, custody, observer, reviewer and shutdown. Omit missing reports. |

Each seat has exactly these fields.

| Field | Meaning |
|---|---|
| control | Opaque 64-character lowercase hexadecimal identifier assigned privately by the reviewer. Use the same identifier for common administration, including shared recovery control. |
| credential | SHA-256 of the native canonical bytes of that seat's initial public validator or witness policy value. Use no private material. |
| consent, independent, non_aws | Booleans. Require explicit consent, confirmed separate control and a non-AWS host for every validator. |
| incremental_cents | Integer zero |
| review | Digest of a distinct independent seat report covering evidence of consent, administration, enrollment, authorized custody and availability. |
| shifts | Nonempty array of [begin, end] pairs in UTC epoch seconds, end excluded. Record guaranteed service intervals. |

For v2 the planner checks the remaining proposed interval through the declared
end. Native review checks the actual contiguous interval within that plan,
including duty for each seat during the observation itself. Recheck protections
through confirmed shutdown separately.

A planned start needs all seven seats documented and scheduled within the run.
At least three validators and two witnesses must overlap at every instant.
This is a quorum floor. Schedule all seats where possible to tolerate a loss.
The output lists **inclusive ranges of possible integer start times**.
Disjoint ranges do not cover the gap between them. Recheck current status and
all handovers before relying on any declared interval. The calculation cannot
establish that two distinct identifiers describe independent people.

## Review the observed interval

Keep the original signed #354 window and all its observations.
Use distinct content for seat reviews, placement support, interval observations,
custody sources and handover reports, even when filenames differ. Attach the
actual review for each artifact. The artifact cannot serve as its own report.
All seven trial reviews must be issued at or after the end of the observation
window. A separate preregistered baseline can precede the window. In this
supplement the signed operations.custody.artifact is a JSON object with
exactly these fields.

| Field | Meaning |
|---|---|
| schema, placement | `sovereign.test.custody-observations.v1` for block archives or `sovereign.test.custody-observations.v2` for full rounds, and the pre-agreed placement.json SHA-256 |
| origin | Initial native witness-policy commitment independently authenticated before observation |
| archive, trust | SHA-256 of archive.jsonl and retained/trust.json, respectively |
| sources | Distinct evidence digests for restore, exclusion, journal, mac, ubuntu, cost, cleanup. Include the complete interval and cross-references to independent source records. |
| handovers | Objects under validators and witnesses, each an ordered list, empty if unchanged. Every change in the set of credential fingerprints needs a record with position, credentials and review. Position is the validator change height or witness-policy version. Credentials is the sorted list of all replacement public policy fingerprints in that group. Review is a distinct evidence digest documenting consent, continuing independence and former-signer exclusion. |

Use only the key-free retained history snapshot with private directory and
file modes required by the native verifier. Keep its evidence subdirectory.
No wallet, signer database, private backup or raw device logs belong here.
Use the authenticated compatible TEST verifier in an isolated environment.
Neither a stock runtime that cannot interpret the candidate nor a modified
runtime of unknown provenance can establish the result.

```sh
python3 -B native_window.py --progress DIRECTORY INVENTORY_SHA256 POLICY_SHA256 PLACEMENT_SHA256 INITIAL_NATIVE_PIN
python3 -B native_window.py DIRECTORY INVENTORY_SHA256 POLICY_SHA256 PLACEMENT_SHA256 INITIAL_NATIVE_PIN
```

The first command requires seven signed records. These are operations.renewal,
its six linked artifacts and all their reports. Every supplied record is checked.
The second requires all 29. The ordinary continuity.py and verify_reviews.py
commands retain their full requirements. A partial set exits 2 in progress mode.
Invalid evidence exits nonzero. Even complete inputs return HOLD and NONE.

For v1 records larger than the ordinary research limits, authenticate the
SHA-256, exact byte length and final height independently. These values apply
to both native passes. For v2 records supply the approved resource ceilings
and use full rounds. Do not infer budgets from untrusted archive headers.
The two modes are mutually exclusive. Insert `--progress` before the option
to check a partial bundle. Use the same installed TEST runtime throughout.

```sh
python3 -B native_window.py --snapshot SHA256 BYTES HEIGHT DIRECTORY INVENTORY_SHA256 POLICY_SHA256 PLACEMENT_SHA256 INITIAL_NATIVE_PIN
python3 -B native_window.py --full MAX_BYTES MAX_BLOCKS DIRECTORY INVENTORY_SHA256 POLICY_SHA256 PLACEMENT_SHA256 INITIAL_NATIVE_PIN
```

A v1 archive cannot demonstrate complete round transcripts. Neither mode
permits a rehearsal Genesis to count as a commissioned network.

The native replay checks the same enrolled Genesis, initial credential sets,
every observation boundary, native finality, witness policies, handovers and
the full retained history. At entry a fresh checkpoint must already be in
force. Subsequent checkpoints count at their recorded verification times,
strictly after entry and before the end, with advancing issue times and
unbroken validity. Policy changes are counted separately. The last verified
checkpoint must cover the window. Preserve the native archive and audit size
limits. If a complete history exceeds them, report the limitation. Do not
truncate the history. A retained timestamp cannot establish the real clock,
hardware state, human independence, physical custody, service quality,
scientific validity or absence of omitted incidents. Review those separately.

## Regression

```sh
python3 -B -m unittest -v
python3 -B rehearse_archive.py DISPOSABLE_FIXTURE_DIRECTORY
```

For the second command use the #353 TEST variant and a disposable copy of the
three key-free checkpoints produced by authority_drill.witnesses at synthetic
time 1000. Supply only retained/ and height-7.jsonl from that exercise.
The rehearsal derives its own pin for regression only. The field command
requires an external pin and rejects the #354 disposable scope.

## Essai privé · Aucune autorisation de mise en service

Une candidature ne donne aucun droit de signer, d’installer un logiciel ou de
transférer la garde. Vérifier en privé les quatre responsables des validateurs
hors AWS, les trois témoins et l’indépendance des personnes chargées de la
vérification. Confirmer la restauration chiffrée, l’exclusion des anciens
signataires, les journaux et l’arrêt automatique et manuel à coût additionnel nul.

Avant la mise hors ligne des deux ordinateurs, confirmer chaque dépendance et
obtenir une preuve indépendante. Utiliser ensemble les versions v2 du plan et de
l’observation. Seul l’ancien exercice v1 impose 72 heures. Le fondateur décide
de la fin de la qualification. Pour toute la période réelle, conserver les
observations horodatées, les renouvellements et les incidents. Ne jamais cumuler
des périodes disjointes. Vérifier le reçu initial après la relève, les parcours
français et anglais sur appareils réels et la conservation des obligations.
Le contrôle partiel indique les pièces manquantes. Même un contrôle complet
ne confère aucune autorisation. Les 29 décisions demeurent distinctes.


Les pièces de préparation, les avis sur les sièges, les observations, les
justificatifs de garde et les rapports de relève doivent avoir des contenus
distincts. Un rapport doit différer de la pièce examinée. Les sept avis
portant sur la période complète doivent être émis après sa clôture ou à cet
instant. La référence enregistrée avant les mesures peut les précéder.

Pour une archive de blocs v1, fournir avec `--snapshot` son empreinte SHA-256,
sa taille exacte en octets et sa hauteur finale, authentifiées indépendamment.
Pour les tours complets v2, utiliser `--full` avec les plafonds approuvés
en octets et en blocs. Ne pas combiner les deux options. Placer `--progress`
en premier pour un contrôle partiel. Une simulation reste exclue de la
qualification opérationnelle.
