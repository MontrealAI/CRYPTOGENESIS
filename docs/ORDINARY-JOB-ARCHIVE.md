# Reclaiming reserved bytes from completed ordinary Jobs

A fresh, valueless research chain admitted its **258th funded Job** under the same signed limit of 17 application pages and 526,336 bytes that refused it immediately beforehand. The sponsors retired one paid Job and one refunded Job. Each remained verifiable against the new state and its original certified history. The same chain refused Job 259. The previously issued 257-Job history still has 257 retained active-table rows.

| Certified height | Event | Live-table rows | Terminal rows | Reserved bytes | Unsettled units |
|---:|---|---:|---:|---:|---:|
| 258 | Original 257 funded, Job 258 refused | 257 | 0 | 526,336 | 277 |
| 263 | Paid 17 and returned 5, Job 258 still refused | 257 | 0 | 526,336 | 255 |
| 264 | Sponsor retired the paid Job | 256 | 1 | 525,230 | 255 |
| 265 | Sponsor retired the refunded Job | 255 | 2 | 523,749 | 255 |
| 266 | Funded Job 258 with 7 units | 256 | 2 | 525,797 | 262 |
| 522 | All 258 resolved, Job 259 refused | 256 | 2 | 525,797 | 0 |

Four ordinary sponsors funded 284 units. Workers received 17, sponsors recovered 267, and the fee collector received 1,563 for 521 application actions. Genesis allocated 260,000 units. All 260,000 ended in native accounts. Height 1 installed the consensus rules using the existing governed transition.

## What the writer preserves

The new signed genesis option `ordinary_job_archive = sponsor-terminal-pages-v1` requires the strict valueless sponsor-bound Job profile. The original sponsor can submit `job_retire` with the commitment of the complete settled or refunded Job. The writer requires zero escrow. It retains the complete row and original typed ID in authenticated terminal pages. The live Job’s 2,048-byte allowance is released. Each terminal page is charged its complete canonical row array, including brackets and separators. A retirement that would exceed the shared page or byte limit is refused atomically.

A second, smaller chain started with a 6,096-byte budget. Before retirement it refused a third Job both while 22 units were escrowed and after both Jobs were resolved. Retiring the pair reduced usage from 4,096 to 1,505 bytes. Two new signed Jobs then held 18 units, including a different sponsor funding the same opportunity. A two-of-three witness checkpoint restored that state and the remaining certified blocks returned all 18. The keyless reader reached the identical height-13 head. Signed controls preserved the original sponsor’s exclusivity across both identifier forms and refused further payout.

An eight-block Asset trial registered a qualification against the paid Job before retirement. After retirement the Asset’s bundled membership proof retained the same qualification, and its original reviewer successfully invalidated it. SQLite retrieved both exact historical rows by primary key. When an operator changed a row in SQLite, comparison with the independently authenticated state detected the difference.

The exercise covered both terminal outcomes, signing and review authority, missing or changed pages, a stale root, a wrong target, withheld and relabelled witness signatures, expiry, an understated byte meter and protected-entitlement reuse. The older 523-block, 257-Job archive was independently replayed under its original rules. Its 1,090 units reconciled to 4 paid and 1,086 refunded, with 1,560 native fees.

## Reproduce from public inputs

The evidence packet supplies the candidate wheel, Git source bundle, four detached checkpoint-pin files, all public certificates, the checkpoint pages, and the original 257-Job archive. Verify the public-input ZIP against SHA-256 `4cde53f903a87f9f7180e394025bf49fa887011182b534884fe44e2c0ecf3b44`. In a Linux environment with CPython 3.12 or later, Wasmtime 51.0.0 and an OpenSSL 3.5 provider, extract the outer qualification packet and run this command from its root. Use a fresh output directory and the path to the provider on your machine.

```sh
python replay.py --inputs Native_Job_Archive_Public_Histories.zip \
  --witness-script witness.py --work replay-work \
  --libcrypto /usr/lib/x86_64-linux-gnu/libcrypto.so.3
```

The reader installs the included wheel without fetching packages, verifies each input and writes four JSON receipts. The qualification used CPython 3.12.16 and OpenSSL 3.5.9. The source bundle contains the criterion commit `74e5de4e2079adc1f9b98155389da3473fc4a09f` and writer `28ba5691f94398a9b2c7e4df5b09f954b39c2e7f`, with prerequisite `2cac66b797d044c3d6ba751f424926f1819c352b`. The additional witness verifier is pinned separately at `2ea58f839d042227c2670228323e5be0bce922e0`.

All validators and witnesses operated under common administration. Terminal rows, membership pages and block history still consume storage. The measured next refusal belongs to this exact mix of rows and budget. The opt-in profile applies to fresh research chains. Existing issued histories, independent-service commissioning and monetary authority retain their existing status.
