# TEST committee certification

[Authenticated registry predecessor](VALIDATOR-REGISTRY-TEST.md) · [Public handoff archive](../evidence/validation-transcendence/committee-handoffs.json) · [Measured costs](../evidence/validation-transcendence/committee-handoff-metrics.json)

The isolated TEST profile certifies transitions between bounded committees drawn from the authenticated registry. It retains an exact application state through handoff and publishes the evidence required for a keyless verifier to advance from an independently pinned checkpoint. It carries both native signature families, ML-DSA-65 and SLH-DSA-SHA2-128f, for every vote.

## Handoff rule

The checkpoint names the previous checkpoint, exact state root, active committee and admission authority. The handoff signs the network, predecessor, successor state and both ordered committees. Each committee binds the registry snapshot, exact budget, epoch, selection input and selected credential witnesses.

1. Three of four pre-enrolled admission governors sign the exact handoff, including the successor registry root and duty assignment. Governor keys cannot also serve in either signing committee.
2. An outgoing quorum signs the same handoff under an outgoing-role transcript. An honest voter records one decision for that height and role in its local durable journal before its signature is returned.
3. An incoming voter independently verifies the governor and outgoing quorums, checks and durably retains the exact state bytes, then signs under the incoming-role transcript. Activation requires the incoming quorum.
4. A keyless observer verifies all three quorums and advances the authority and state checkpoint together. The signature set and input bytes are independently replayable from the public archive.

For a fixed predecessor and quorum containment, any two outgoing quorums in a 3f+1 committee share at least f+1 signers. With at most f Byzantine members and non-rollback, exclusive journals for honest voters, conflicting successors cannot both gather outgoing quorums. This argument does not depend on overlap with the incoming committee. The verifier checks an ordered chain of handoff certificates. It does not implement a transaction ordering pacemaker, view change, rescue quorum, cross-domain atomicity or an independent proof system for general execution. A split vote can halt this TEST handoff. Exclusive custody and protection against restored or cloned signing journals require separately qualified infrastructure.

Registry witnesses establish which credentials were selected by the specified rule. The governors' signatures authorize the selected successor root. Verifiers check the sampled credentials against that root and reject shared signing keys or a single declared administrator or infrastructure label with enough seats to exceed the committee fault budget. The declaration must be independently authenticated to reflect real control. This profile does not establish global eligibility uniqueness across self-described operators, validate individual admission deltas, supply distributed registry availability or generate unbiased randomness. The test uses fixed, reproducible seeds. An epoch whose first draw fails the domain check is refused, without drawing replacements.

## Sizing and wire format

For equal-weight eligible identities and a specified maximum adversarial count, the planner selects the first permitted 3f+1 size satisfying the exact hypergeometric upper bound over the admitted total draws. The signed lifetime profile stays fixed across this campaign's rotations. The chooser refuses infeasible inputs. Its risk estimate assumes a uniform sample from an admissible registry. It excludes adaptive corruption, concentration across multiple correlated domains, adversarial seed selection and proof-system failure.

For illustration, one trillion eligibility slots, an assumed 20% adversarial share, and one trillion draws with a total sampling failure budget of 2⁻²⁵ yield 856 seats. The example with 30% adversarial eligibility and a 2⁻⁶⁴ bound is infeasible under the current 1,024-seat TEST profile. That bound is a resource limit for this verifier profile. These examples neither prescribe an operating budget nor demonstrate a network at either size.

Each certificate encodes an exact-quorum bitmap followed by the original raw signatures in seat and suite order. The largest page contains 24 signers or 489,528 bytes and the reader consumes one frame without reading into the next. Checks cover unused bitmap bits, exact page lengths, short reads, truncation, role separation and both signatures. Packing removes text overhead and retains linear signature count and verification cost. At the 856-seat illustrative size, one 571-vote certificate would carry about 11.65 MB and require 1,142 native verifications. Bounded framing does not by itself solve dissemination.

## Local qualification

The Linux campaign exercised 17 eligible fixture slots, two rotations between seven-seat committees, one governed snapshot change, and 12 durable signing journals. The outgoing and incoming committees shared four identities at the first rotation and five at the second. The 1,000 TEST in the frozen state stayed split 700 and 300 across two application records. No transfer or domain-local finality is claimed. All roles were operated on one host.

| Measurement | Observation |
|---|---:|
| Five dual-PQ votes, binary | 101,990 bytes |
| Same five votes, canonical JSON | 136,201 bytes |
| Same five votes, gzip JSON | 103,062–103,097 bytes |
| Five-vote frame transferred and verified over a local socket | 65.97–70.50 ms |
| Full three-certificate formation per handoff | 1.41–1.65 s |
| Cold keyless replay of both handoffs | 364.11 ms |
| Durable journal storage | 802,816 bytes across 12 files |

The binary representation saved 25.12% against uncompressed JSON and about 1% against gzip JSON. The matched native verification timings show no systematic CPU improvement. This measurement excludes WAN broadcast, network view changes, economic costs and infrastructure failures.

## Stronger protocol comparators

| Design | Relevant advantage and qualification boundary |
|---|---|
| [HotStuff](https://arxiv.org/abs/1803.05069) and [DiemBFT](https://developers.diem.com/docs/technical-papers/state-machine-replication-paper/) | HotStuff provides responsive Byzantine replication under partial synchrony. DiemBFT supports reconfiguration through committed epoch boundaries. A meaningful comparison must match transaction ordering, recovery and leader changes. The handoff fixture here measures none of those network guarantees. |
| [drand threshold beacon](https://drand.love/docs/cryptography) | Threshold BLS is a benchmark for public unique beacon outputs. Its pairing assumption cannot substitute for native post-quantum trust. The TEST handoff certifies the supplied input and does not prove uniqueness, unpredictability, or resistance to withholding. |
| [NIST multi-party threshold call](https://csrc.nist.gov/pubs/ir/8214/c/final) | Threshold signing could replace linear certificates under reviewed assumptions. Compact threshold signing with one family alone would change the existing dual-family trust policy. This profile leaves the original signatures verifiable. |
| [RISC Zero recursive proofs](https://dev.risczero.com/api/3.0/recursion) | A real recursion comparator should prove the same signature verification and transition constraints and account for prover and availability costs. The pairing-based Groth16 wrapper has a separate trust assumption. The public archive here verifies each original vote without recursion. |

## Verify the public archive

The fingerprint in this command must be obtained through an independently authenticated source. Running the verifier on a fresh checkout uses the exact recorded sources, public keys, state and votes. It needs the repository's existing OpenSSL 3.5+ environment. Campaign timing observations are local measurements.

```sh
python -m unittest -v tests.test_committee_certification tests.test_validator_registry
python -m qualification.committee_certification_campaign verify \
  evidence/validation-transcendence/committee-handoffs.json \
  --pin beb2b330dc08617a0239259ac143d86f23e4d8fa18c4c62676dff62b41e48316cc0eddfb490897d94bcfe243eafe97be
```

The verified successor is `61c1c4f467430662af8eb4fd3c1cada38d759ed511171c81de368a05d616aa3a1377c2a850f1f108a8daee5003fca77b`. To reproduce the campaign using disposable fixture keys, run `python -m qualification.committee_certification_campaign run handoffs.json metrics.json`. New keys produce a new checkpoint fingerprint. No code here changes the active founding profile, authorizes financial activation or alters RC.13.
