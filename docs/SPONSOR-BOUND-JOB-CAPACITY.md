# Sponsor-bound Job capacity and historical receipts

[Français](SPONSOR-BOUND-JOB-CAPACITY-FR.md)

Settling or refunding an ordinary sponsor-bound Frontier Capture Job leaves its identity and terms in native state. A closed Job continues to consume the signed storage reservation. A new agreement for the same sponsor can use a distinct milestone with its own funded principal. Changing the original agreement revision leaves its entitlement slot occupied. The sponsor, opportunity, class and milestone determine the stable slot.

Four separately keyed ordinary sponsors funded the same valueless opportunity in the measured cohort. Each signed its own native commission. The first paid lookup proved the original Job was open with two units at the first full page. Its independently funded successor proved the original Job was settled with zero escrow after growth. Both compared a public native membership proof against the directly replayed state. A single fixture operator administered the signing keys.

| Signed boundary | Actual native behavior |
|---|---|
| One page and 34,816 reserved bytes | Sixteen Jobs filled the page. The seventeenth was refused, including after one payment and one refund. |
| Two pages and the same 34,816 bytes | A fresh dependent milestone from the original sponsor became the seventeenth Job. The eighteenth exceeded the byte reservation. |
| Seventeen pages and 526,336 bytes | The cohort reached 257 Jobs. The 258th exceeded the byte reservation both before and after all 257 were resolved. |
| Historical receipt lookup | Only 32 Compute receipts remained in the live window. A keyless verifier recovered the original signed commission, award and refund from the archived native blocks and authenticated them at the retained checkpoint and terminal root. |

The native format packs 16 Job records per page and reserves 2,048 bytes per Job. Canonical JSON size, reserved bytes, the signed page count and disk footprint measure different things. The older unpooled layout checks a separate 256-Job ceiling. The governed pooled schema supports a qualification envelope of up to 160 application pages. Other record types can share those pages and bytes. This trial exercised 17 pages with Jobs only. [Native layout](../cryptogenesis/state_pages.py) · [Governed envelope](../cryptogenesis/application_storage.py)

The contribution-pool and reserve institution use a separate native mandate, a specifically designated custody account and an authenticated commission archive. The institutional regression suite also exercised its separate endowment/sponsored funding and return-receipt pruning/rebuild paths. The four ordinary sponsors here establish independently funded account positions under the same administrator. The results do not measure four independently governed institutions, live demand or a market for the work. [Institutional archive](COMMISSION-ARCHIVE-INDEX.md) · [Pool funding](COMMISSION-POOL.md)

## Measured cohort

Code revision `3cd4377bb0c65587df09ceed83e7c65a2759f845` produced and independently cold-verified 523 certified blocks, including 520 charged native Job actions. All 257 distinct entitlements resolved. The early checkpoint was height 22. The first worker earned two units at height 21 and two more for the dependent milestone at height 269. Nine signed negative controls preserved the certified head and native custody. All 22 targeted and adjacent tests passed.

| Sponsor | Funded units | Worker payments | Returned to sponsor |
|---|---:|---:|---:|
| sponsor-0 | 130 | 4 | 126 |
| sponsor-1 | 192 | 0 | 192 |
| sponsor-2 | 320 | 0 | 320 |
| sponsor-3 | 448 | 0 | 448 |
| **Total** | **1,090** | **4** | **1,086** |

The collector received 1,560 units in transaction fees, three for each charged action. At the cohort checkpoint, 255 Jobs still held 1,085 units. At the terminal checkpoint, accounts held all 260,000 genesis units and outstanding escrow was zero. All 257 terminal records took 145,952 canonical JSON bytes while consuming 526,336 reserved Job bytes.

| One-host measurement | Result |
|---|---:|
| Complete producer command, including certificate construction and historical replay | 84.757 s, equivalent to 3.03 fully resolved entitlements/s for this mixed workload |
| Independent full cold command from installed wheel | 14.809 s, peak process RSS 42,396 KiB |
| SQLite index construction, including verification of all 257 native proofs | 1.777 s, 13,832,192 bytes on disk |
| Native proof generation and verification, median / 95th percentile | 5.249 / 7.519 ms |
| Warm SQLite retrieval, decoding and identical native verification, median / 95th percentile | 1.261 / 1.888 ms |

The lookup comparison measured one query per Job per arm. Both arms used the same terminal root. The portable cohort contains all 523 seals, the historical and terminal pins, every signed financial phase, a 257-row funding and identity export, the public proof cache and the locally installable wheel. The ZIP contains 53,280,846 bytes with SHA-256 `788e476cd00bcd54abb158461f1d561941f8385f139a95c047d63e0e95b8ba9d`. The complete source, pin and result digests are in the [measurement record](evidence/sponsor-bound-capacity-local.json).

## Reproduce on a local valueless fixture

Use a source checkout for generation, the pinned Compute/PQ dependencies and an OpenSSL libcrypto with the two required signing families. Verification and indexing can run outside the checkout using the installed wheel. Set `OUT` to an unused directory outside the checkout and `CRYPTO` to the local libcrypto path. The commands use local files.

```bash
set -eu
: "${OUT:?set a new output directory}" "${CRYPTO:?set the libcrypto path}"
SOURCE=$(git rev-parse HEAD)
mkdir -p "$OUT/pins"
python -m qualification.sponsor_bound_capacity certify "$OUT/history" --libcrypto "$CRYPTO"
cp "$OUT/history/head.json" "$OUT/history/archive-head.json" "$OUT/pins/"
pins=(--source "$SOURCE" --head "$OUT/pins/head.json" --archive-head "$OUT/pins/archive-head.json" --libcrypto "$CRYPTO")
python -m qualification.sponsor_bound_capacity verify "$OUT/history" "${pins[@]}" \
  --ids-output "$OUT/funding-identifiers.json" > "$OUT/verification.json"
python -m qualification.sponsor_bound_capacity_index "$OUT/history" "$OUT/proofs.sqlite" \
  "${pins[@]}" > "$OUT/index-measurement.json"
python -m unittest tests.test_sponsor_bound_capacity tests.test_frontier_capture tests.test_monetary_institution
```

The default cohort size is 257. Pass `--jobs 33` to all three commands for a smaller rehearsal. The consumer needs the selected generating source and independently retained terminal and historical pins. Copies made by the original operator support local repetition. The SQLite comparator issues the same proof-verification challenge as direct generation. It alternates query order on one local host after the index has been built, measures index construction separately and rejects a substituted state root or Job identity.
