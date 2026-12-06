# VALIDATION TRANSCENDENCE Ω

[Français](#français) · [Roster receipts](evidence/validation-transcendence/roster-campaign.json) · [Upstream pins](evidence/validation-transcendence/frontier-sources.json)

On one valueless mTLS history, seven validators enrolled six new seats and reached 13 active validators. Each addition used the preceding roster’s certified authority, three separately enrolled governor approvals, and both ML-DSA-65 and SLH-DSA proofs from the joining seat. The candidate replaces the eligible roster only after the membership block commits. The next block verifies against the new roster, parent and epoch.

## Qualification readback

| Check | Observation |
|---|---|
| Six admissions | Heights 2–7 grew the roster from 7 to 13. The quorum increased from 5 to 9. |
| Four unavailable | Nine eligible signers certified the height-8 transfer. |
| Five unavailable | The accepted transfer remained queued throughout a six-second observation. It certified at height 9 after the ninth signer returned. |
| Replacement and retirement | Height 10 replaced one seat. The outgoing role retained its final historical tip. The successor roster certified a height-11 transfer. |
| Cold keyless recovery | Replayed the 11 seals against a retained checkpoint in 6.306 s. The restored observer held no signer. Alice held 990 TEST and Bob held 10 TEST. |
| Failure domains | Fourteen staged processes, at most 13 active voters, one host and one administrator. |

The trial ran on the [frozen producer tree](https://github.com/MontrealAI/CRYPTOGENESIS/commit/c9a9ce723a05eb6fb0921aff5be674587ab73883). The source binding, three failed-stage explanations and reconstructed measurements are in the [machine-readable receipt](evidence/validation-transcendence/roster-campaign.json). The successful protocol run reached the checkpoint before the summary writer rejected fractional timings. The harness now stores integer milliseconds. The receipt’s block timings come from producer output checked against the retained seals.

The public acceptance archive contains the genesis, signed seals and checkpoint. For an independent verification, retain the expected checkpoint through a separately authenticated channel.

```sh
python -m qualification.validation_transcendence run "$WORK/roster"
python -m qualification.validation_transcendence replay "$WORK/roster" \
  --trusted-checkpoint "$TRUSTED_CHECKPOINT" --restore "$WORK/recovered"
```

Run the lab from a clean checkout with Python 3.12+, OpenSSL 3.5+ with both PQ families, and the repository’s local TLS tooling. The replay command accepts the same layout from the public archive at `roster/`. Use an empty destination for the new keyless store.

## Restrictions and measurements

| Area | Released RC.11 and canonical code | Experimental disposition |
|---|---|---|
| Roster admission | Genesis and local rounds admit 4 or 7. The existing membership operation replaces one seat. [Released source](https://github.com/MontrealAI/CRYPTOGENESIS/blob/812eb31e81fd5c2fee133b46ed6efe4b5e5065ce/cryptogenesis/ledger.py) | Allow one new seat per certified membership block on genesis that explicitly enrolls the valueless experiment. Initial genesis sizes stay 4 or 7. The trial stops at 13. |
| Quorum and timing | One equal vote per seat. Sustained rounds carry proposal, timeout entry and retained lock evidence. [Safety theorem](EVOLUTION-CONSENSUS.md) | The enumeration independently checks the intersection bound at sizes 7–13. Below-quorum observation is bounded. The 13-seat fault run kept its scheduled leaders online. |
| Signature cost and framing | 192 KiB reserved for the native certificate and a 2 MiB maximum canonical object. [Codec](../cryptogenesis/codec.py) | Bound the experimental candidate body at 256 KiB, require exactly one validator quorum in certificate maps and omit redundant progress objects once a verified decision is available. |
| Dissemination, availability and execution | The sustained peers pull certified state, round progress and authenticated intake from their enrolled topology. [Live peer](../qualification/live_admission.py) | The local test uses full execution and the existing mTLS transport. Geographic link costs, independent data availability, alternative execution and protocol-level latency comparisons are open. |
| Persistence and custody | SQLite retains signing state. A certified height does not reconstruct in-flight locks. [Production guide](worldwide/PRODUCTION-COMMISSIONING-EN.md) | The test restarted existing disposable signer stores and recovered a separate keyless copy. Real device custody, multi-administrator recovery and independent checkpoint observation remain separate commissioning work. |
| Compensation and concentration | The real operator cost ledger and monetary activation require authorized evidence. | The exact-integer budget model estimates coverage and reserve draw from stated inputs. With the observed lab grouping, one domain can form or stop quorum. |

The cold tests and research branch preserve the published RC.11 artifacts. The candidate’s largest complete seal was **990,747 bytes**. Among the trial’s 13-seat transfer blocks, offer-to-observed-cohort confirmation took **9.927–26.399 s**, including the staged loss of quorum and recovery where applicable. Sustained throughput, network p95 and complete cost remain unmeasured.

Two nine-vote quorums in 13 seats share at least five signers. With at most four faulty seats at any one certified parent, the common set contains an honest signer. The trial checks that each handoff is authorized by the roster at its predecessor. The inherited safety theorem also depends on one monotone signing journal per honest seat and deterministic replay. The finite quorum enumeration and the sampled service behavior have separate scopes.

The released wheel generated and verified synthetic dual-PQ vote maps for 4 through 193 seats. At 13 seats the nine-vote map used **245,296 bytes**, above the old certificate reserve. At 193 seats its vote map used **3,515,896 bytes**, above the existing object limit. An offline binary transport of the same 13-seat signed votes used **183,926 bytes including its manifest**, compared with **245,634 bytes** for the framed JSON reference and **185,801 bytes** for paged DEFLATE. The reader verified every original signature. The binary wire format has not been activated in the validator network. [Released-wheel sizing](evidence/validation-transcendence/rc11-dual-pq-sizing.json) · [Matched transport cases](evidence/validation-transcendence/dual-pq-transport.json)

### Matched verification and restoration

Five rotated repetitions verified the same 54 phase and application signatures from the certified height-11 block. The in-process OpenSSL provider reduced median signature verification time from **376.092 ms** to **44.574 ms** in serial. Four verifier threads reduced it to **20.081 ms**, including pool creation and teardown. The four-thread arm used **61.460 ms** of CPU. Eight threads took longer than four on this host.

Three fresh disk-backed restores per arm gave **5.914 s** through the OpenSSL executable and **0.892 s** through in-process libcrypto. Each arm used the same bounded verification cache semantics, checked every seal, reopened the observer without keys and returned the pinned state. The proof covers keyless recovery. Trusted signing custody, hosted consensus and network activation continue under their existing qualification. [Matched raw samples](evidence/validation-transcendence/native-verification-and-restore.json)

```sh
python -m qualification.validation_verification_benchmark "$WORK/roster" \
  --trusted-checkpoint "$TRUSTED_CHECKPOINT" --libcrypto "$LIBCRYPTO"
```

## Historical and economic continuity

The installed RC.11 wheel reproduced the existing [two-domain escrow archive](STELLAR-DOMAIN-ESCROW.md), including its payment, refund and open lot. The new roster experiment is a separate certified history. The historical reader admitted the approved RC.11 dependency profile. Qualification of the larger-roster code as a reader of that archive remains separate. [Installed replay receipt](evidence/validation-transcendence/legacy-domain-replay.json)

`python -m qualification.validator_security_budget INPUT.json` computes fee coverage, reserve runway and quorum dependence from declared operator domains and itemized costs in SOV atomic units. The [example](evidence/validation-transcendence/security-budget-example.json) exercises lower adoption and lower retained fees with zero assumed issuance. Its amounts are hypothetical. Live costs, revenues, security bonds and concentration require attributable operator evidence.

The [pinned reference set](evidence/validation-transcendence/frontier-sources.json) includes Ethereum consensus, CometBFT, Agave, AptosBFT, Sui Mysticeti, Bitcoin Core and HotStuff. The first comparison matrix distinguishes quorum assumptions, availability, payload dissemination and independently verifiable recovery. Matched end-to-end performance comparisons remain open.

## Operator entry

For the established network use the [signed RC.11 packages](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/sovereign-testnet-v0.1.0-rc.11) and [production commissioning guide](worldwide/PRODUCTION-COMMISSIONING-EN.md). For a validator, the [authorized Ubuntu handoff](https://github.com/MontrealAI/CRYPTOGENESIS/issues/13#issuecomment-7447834458) records the tested install and restore. It still requires successor enrollment, authenticated topology, durable signer custody, persistent service operation and a separately administered observer. Keep the current four validators and backups in service. For a keyless observer, retain the chain ID and checkpoint independently before downloading evidence.

## Français

Un historique d’essai avec TLS mutuel est passé de sept à treize validateurs. Chaque admission a été certifiée par le quorum précédent et approuvée par trois gouverneurs. Le nouveau membre a prouvé la possession de ses deux clés postquantiques. Neuf places ont suffi à certifier un transfert malgré quatre indisponibilités. Avec cinq indisponibilités, le transfert est resté en attente pendant six secondes, puis a été certifié au retour du quorum. Un remplacement a ensuite conservé treize places et permis de certifier le bloc 11.

La restauration sans clés a vérifié les onze certificats et retrouvé les 1 000 TEST au point de contrôle retenu. Les processus se trouvaient sur une seule machine sous une seule administration. Le plus gros certificat complet occupait 990 747 octets. L’encodage binaire expérimental a réduit le transport d’un ensemble de neuf votes à 183 926 octets, manifeste inclus. Il reste hors du réseau actif.

Avec les mêmes onze certificats, le temps médian de restauration sans clés est passé de 5,914 s avec l’exécutable OpenSSL à 0,892 s avec libcrypto en mémoire. Les deux parcours ont retrouvé le même point de contrôle.

La RC.11 demeure la version publiée. Suivre les [consignes de mise en service](worldwide/PRODUCTION-COMMISSIONING-FR.md) et le [reçu Ubuntu](https://github.com/MontrealAI/CRYPTOGENESIS/issues/13#issuecomment-7447834458) pour l’exploitation autorisée. L’inscription du successeur, la garde des clés et l’observation sous une administration distincte restent à confirmer. Le modèle financier joint sépare les coûts supposés des recettes mesurées et ne suppose aucune émission supplémentaire.
