# Restoring the prespecified comparison

The [protocol](protocol.json) and the scoring program at
[f94eff2](https://github.com/MontrealAI/CRYPTOGENESIS/commit/f94eff2d7c07de7eb062809396484a88dd39ef54)
stay fixed. An interrupted planning run left seven complete weeks of unscored
forecasts, plans and per-method timings, without a final seal. A restart using
the same frozen code saved one week before its worker exited. The cause is
unconfirmed. The 70 repeated schedules, forecasts and hashes matched exactly,
excluding CPU and wall time. Keep those measurements as a separate receipt.

Use the earliest intact week of each number. Complete weeks eight through
twelve in chronological order with the original Node worker under a bounded
heap. Restore the rotational counter using empty queues before continuing.
Never use a repeated result to choose the quicker run. All timed decisions
include the full computation inside the policy. Record the resumed process
cost separately from the sum of measured calls in the original run. Overall
RSS, elapsed time and CPU for the original interrupted process are unavailable.
The two sets of timings reflect changing host load and worker state. Report
fixed-plan cost sensitivity, including zero compute charges, separately from
the unchanged, timed gate. Preserve partial runs as such. Commit the complete
set of predictions and appointments before playing them against observations.

The separate meter audit ran while scheduling was incomplete, ahead of the
intended sequence. The protocol, thresholds, forecast code and scoring rule
already existed. The audit uses later dates, has no compute jobs and cannot
alter any schedule or rescue a failed qualification.

## Additional test of a separate use for retained meter maxima

Freeze this question before extracting the two unstudied complete days
between the decisions and the meter audit. Use Home H meter 2, 4–5 November
2016, after 3 November and before the repeated clock hour on 6 November.
Keep all 2,880 consecutive recorded one-minute means in the source archive.
No imputation, outages or outcome selection. Stop on a gap.

For each nominal day, retrospectively check all ten-minute-aligned windows
of 30, 60 and 120 minutes that fit within that day. Consider constant
additional loads of 0, 250, 500 and 1,000 W and both 2,200 and 2,500 W
thresholds. Compare a record of ten-minute maxima and a record of exact
ten-minute means against all original minutes. A window passes if every
measured minute plus the modeled addition is at most the limit. Report all
false clearances, false refusals, and maximum headroom overstatement. The
test passes only if the maxima classify every window exactly and the means
give at least one false clearance on each day. Otherwise report failure.
Sliding windows overlap. This is a deterministic archive test with no
statistical, commercial, forecasting or safety claim. It does not test any
new scheduling rule. It has no bearing on the policy gate.
