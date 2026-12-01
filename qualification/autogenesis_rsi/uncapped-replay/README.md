# Dual-TITAN numerical invention transfer: null result

On 1 December 2026, two separate local GPT-OSS-20B MXFP4 instances on NVIDIA TITAN RTX cards generated structured, bounded integer-arithmetic test inputs. The source was exact apportionment; the target was exact selection among six synthetic route costs. Generated responses were data, not executable code. No external inference API, production security target, wallet or credentials participated.

The final run used the same model and request policy on both cards: no per-response token cap, a 12,288-token runtime context, and a 480-second stalled-request watchdog. The target experiment compared conventional coverage search, an expanded conventional generator grammar, fresh model proposals, and proposals made with up to four source recipes. Both model arms received source development aggregates; only the inherited arm received recipes. Held cases were committed before the run and were not used for selection, but were not under external evaluator custody.

The final run lasted 1 h 51 min 41 s and produced 47 request pairs. Reported completion tokens totaled 946,773. Usable responses per source arm: 7/22 and 3/22; target: 2/25 and 6/25. Both model arms retained the conventional policy on both domains.

| Unseen cohort | Synthetic discrepancies observed out of 432 (every arm) | Probes per arm |
| --- | ---: | ---: |
| Apportionment, first | 414 | 1,815 |
| Apportionment, second | 419 | 1,726 |
| Routes, first | 340 | 2,957 |
| Routes, second | 346 | 2,844 |

Each cohort also contained 48 correct cases. No false claims. No inherited advantage, no lower verified workload, no RSI. This does not rule out other representations, models or task families. Energy and full costs were not measured. No model training or weight change occurred.

Earlier attempt: 114 source pairs completed, followed by four target pairs whose eight replies were all truncated; the trial stopped without held scoring. A separately frozen intermediate retry was interrupted before held scoring when the owner requested no response-token cap. Neither is pooled with the final run.

## Replay on CPU

Run from this directory with Python 3.12 or later:

```sh
sha256sum -c runtime/frozen-source-sha256.txt
python3 research/run.py judge
sha256sum runtime/verdict.json
```

Expected verdict SHA-256: `f12d98b30002db8cde7dc162734263e6e1611f4083d6d8fe118605aefa1384b3`. The evaluator regenerates all four committed synthetic cohorts, checks each reported witness against exact arithmetic, and writes the complete verdict. The frozen protocol and selected policies are supplied. Raw model transcripts, private runtime details and keys are not included. CPU replay reproduced the verdict byte for byte.
