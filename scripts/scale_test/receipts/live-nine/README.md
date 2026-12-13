# Nine live TEST workers · indexed return adapter

**Local integration GO. Hosted 250 HOLD.** One Debian machine, one administrator, nine independent disposable worker processes. A fresh chain under the installed public TEST profile, with a single draw and no retries after startup. This exercises the [return worker](../../return_worker.py) with real operator startup and the ordinary bounded follower implementation. It is separate from the [combined follower experiment](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7672036934) and the [eight-reader pressure misses](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7672178574). It gives no live 250 speedup estimate.

## Results

* [Verified score](verified.json) from 33 signed blocks, eight committee elections and the original 4 → 5 → 4 fault sequence. Operators stopped below quorum at h12. The campaign checked that height stayed fixed during the two-second hold. The queued transfer settled after restart at h13. The next committee handoff was disjoint at h15. The exact queued 17 TEST offer appeared once at h16, 5.804 s after submission.
* [Cold return](cold-proof-recovery.json) at h18 in 1.571 s, with seat-0 unavailable, a corrupt page rejected, both missing seals fetched and retained journal and certificate digests unchanged. [Parked return](parked-restart.json) at h30 took 1.859 s, verified all 30 entries and kept seven journal files unchanged with zero wallet calls and no signing keys loaded.
* [Window h19–30](duty-coverage.json) lasted 58.173 s. All nine distinct worker PIDs were stable across the twelve observations and held each recorded tip with the correct active set. Verified 58/58 duties from nine performers. Application certificates included 46 duties from eight identities. Twelve additional valid signed outbox votes include six from seat-8. A report at each height does not establish continuous process liveness between observations.
* Seat-4 exited at h31 and retained 12 TEST through h33. [Fencing](observed-refusals.json) refused the retired transport credential, restart and former signing credentials. Seat-0 rotated at h32 and signed the h33 application certificate with its new credentials. A fresh process replayed both round phases, native certificates, votes, witness evidence, balances and registry changes without private state. All 1,000 TEST accounted for. The disposable witness is under the same administration.
* [18 negative checks](refusals.json) on copies include independent ML-DSA-65 and SLH-DSA-SHA2-128f changes to the h21 seat-8 vote. Other checks change the audit or observed service records, then restore and recheck the original. Private journal and retirement observations remain producer evidence. Public replay cannot independently inspect private files.

## Build and measurement

The tracked application checkout was `37aacc80373b0c25c6bc535ddb18cdfa29a60dcf`, tree `72d335c4881c4d0fd45ead3b1b33136519346fef`. [Launcher](../../live_nine.py) SHA-256 `653125d7e02cdcdaf5a99dcede4e23ad05e838dcce54a8cfbde80b2487b02e7d` was supplied separately before the receipt commit. CPython 3.12.16, Linux x86-64, compiler GCC 14.2.0. The producer checked the installed 922 files, wheel and provider against [the original build pins](../../host_ladder.py). No change to the application, consensus, registration or independent reader.

[First CPU check](admission-1.txt) deferred before any draw or worker. First launcher SHA-256 `f334ebe5ae4a4baf36b0bce441f96ad651287ee0859e9604e71caab3aa5edfbe`. Original stderr SHA-256 `3eb096f6d2cf6c08813271dfe2d42d8a886cbc6f3716c9668a4ffa21ead83a2e`, with local path prefixes removed here. The revised [plan](plan.json) sampled again and found CPUs 8, 6, 7 and 5 available, using nice +8. Available RAM 7,423,975,424 bytes, memory-backed scratch free 5,225,660,416 bytes. These share memory. [Public proof accounting](public-retention.json) charged 18,250,423 bytes against a measured reservation of 1,741,886,805 bytes. [Producer totals](cost.json) include setup and in-process readback. Wall 166.418 s, driver 17.399 CPU-s and children 271.249 CPU-s. Peak individual child RSS 89,304 KiB. Aggregate peak memory, storage staging and device I/O were not measured by this diagnostic. No capacity extrapolation.

## Recheck the complete public evidence

The separate `SOVEREIGN-184-Nine-Live-TEST-h33.zip` delivered to the operator is 15,504,962 bytes. It contains the original public evidence, plan, costs, duty audit and inventory. The ZIP excludes private state and the code checkout. The small files here allow inspection. Full signature replay requires the ZIP.

From this receipt commit's repository root, set `engine` to the absolute path of the same installed Python and `archive` to the operator ZIP. Use an empty directory. The replay writes only to a temporary copy.

```sh
set -eu
export CRYPTOGENESIS_BUNDLED_LIBCRYPTO=/usr/lib/x86_64-linux-gnu/libcrypto.so.3
base=scripts/scale_test
out=$(mktemp -d)
pin=f803a37dc7cb5d5b94b8efbbf9a10b0dae5665986cbd8b87775fa3609e4278df
printf '%s  %s\n' bea810490cfdab75bd8738ddef9edecd62beacf6591ff72650f354326586785a "$archive" | sha256sum -c -
unzip -q "$archive" -d "$out"
"$engine" -IB "$base/nine_read.py" "$out" "$pin" > "$out.verified"
cmp "$out.verified" "$base/receipts/live-nine/verified.json"
"$engine" -IB "$base/nine_refusals.py" "$out" "$pin" > "$out.negative"
cmp "$out.negative" "$base/receipts/live-nine/refusals.json"
```

For a fresh local integration only, run the separate launcher from the pinned application checkout above. Supply an absolute path to the script in this receipt commit and the authenticated a3 public root with its installed-file list and original wheel. Use a fresh output path on available memory-backed scratch. A new chain has its own keys and must retain its own evidence. Do not replay a failed forecast by drawing again.

```sh
set -eu
export TMPDIR=/dev/shm
run=/dev/shm/vt184-nine-new
"$engine" -IB "$base_absolute/live_nine.py" "$run" "$a3_public"
"$engine" -IB "$base_absolute/audit_duties.py" "$run/native" >"$run/audit.json"
pin=$("$engine" -IB "$base_absolute/ladder_index.py" "$run")
"$engine" -IB "$base_absolute/nine_read.py" "$run" "$pin"
```
