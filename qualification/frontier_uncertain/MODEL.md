# Offline TEST forecasts

Run the synthetic checks from the checkout root with Node.js 24.

```sh
node qualification/frontier_uncertain/check-forecast.cjs
```

[forecast.js](forecast.js) exposes `Forecast.predict(q)` in a browser and exports
the same object through CommonJS. It reads no files, clock, network or stored
state. The input uses the [prior CSV formats and settings](../../docs/FRONTIER-TRACE.md#csv)
with two changes. An empty queue may contain only its header. A required
`tags` object either maps every history and queue ID to a token such as
`t123`, or is empty when grouping information is unavailable.

The tags supply only an equality test. Changing the token names while preserving
group membership leaves forecasts unchanged. Group membership must be known
before dispatch. Avoid identifiers or tags derived from execution outcomes.
The history must contain 8–5,000 past jobs in chronological order, oldest first,
with all outcomes already observed. There are no timestamps in this file.
The caller must enforce availability and ordering. The parser rejects overlapping
IDs, outcome columns in offers and any meter grid other than the preceding
seven complete dates. It cannot detect a mislabeled past record.

The output contains `jobs` in offer order, the original seven 144-reading
profiles in `week`, and 144 forecast slots in `meter`. Each method reports a
median and a nominal one-sided 90% upper estimate for seconds and mean watts
where applicable. Job success is the fraction with historical status 1,
rounded to the nearest thousandth and encoded from 0 to 1000. It does not
measure completion within the new schedule or capacity. Failures and
cancellations remain in the duration and power samples.

## Job forecasts

Unweighted estimates sort the values separately and take one-based ranks
`ceil(n/2)` and `ceil(9n/10)`. All methods use the same available request fields.

| Method | How it selects observations |
| --- | --- |
| `simple` | Use requested cores rounded up to the next power of two, retaining exact powers, and requested limits grouped as 1–60, 61–120 or 121–1440 minutes. Below eight matches use the core bucket alone, then all history. |
| `series` | Try exact tag, cores and limit together, then exact cores and limit, then the two simple buckets together, then the core bucket, then all history. Skip the tag test if untagged. Use the first group with at least six observations and keep its latest 64 or fewer. The returned `sample` preserves their order as arrays of seconds, watts, status and allocated cores. |
| `calibrated` | Fit the series rule on a fixed earlier prefix and use later residuals to estimate upper limits. The prefix alone determines the median and success fraction. |
| `neighbor` | Use up to 24 closest requests with inverse-distance weights. Take the smallest value whose cumulative weight reaches 50% or 90%, and use the weighted fraction of successes. |

For neighbors, define a relative gap as `floor(1000 * abs(a-b) / max(a,b))`.
Distance adds four times the core gap, twice the limit gap, 1500 for unequal
tags and `floor(400 * age / (n-1))` for age measured in rows since the request.
The newest record has age zero. Prefer newer rows on ties. Each weight is
`ceil(1000000 / (100 + distance))`. These constants are design choices.

## Background demand

Each forecast covers a ten-minute interval on the next nominal day.
The simple rule uses the same slot on all seven days, so its 90th percentile
is the maximum. The series rule pools that slot and up to three slots on
either side from each day. Windows stop at midnight on both ends.

The neighbor rule compares each of the first six full profiles to the seventh
by the sum of absolute watt differences. Select the closest three, preferring
more recent days on ties. Use their already observed **next** days as analogs,
pooling the target slot and one adjacent slot on each side within the day.

## Chronological calibration and limits

For jobs, reserve the latest `max(9, floor(n/4))` observations for calibration.
Below 17 records use the full series forecast unchanged, since a finite
90% conformal rank needs nine residuals and the fit requires eight rows.
For the meter, fit the series rule on the first five days and pool all 288
residuals from the last two days. In both cases freeze the prefix throughout.

For each variable separately, let `p` and `u` denote the fitted median and
empirical upper estimate. Scale by `s = max(u-p, floor)`, where the minimum
width is 60 seconds or 50 W. For each calibration observation `y`, compute
`ceil(1000 * (y-p) / s)`. Among the resulting `m` scores take one-based rank
`ceil(9 * (m+1) / 10)` in ascending order, replacing a negative result with
zero. For a new prediction use its fitted median plus
`ceil(score * s / 1000)`, clipped to the accepted input maximum for that
variable. This may widen or narrow the empirical interval.

The rank targets marginal coverage for each variable. Consecutive readings,
repeated jobs and changing workload mixes can violate exchangeability.
Coverage on the next day, simultaneous coverage across a schedule and
protection against instantaneous peaks are unverified. A slot with zero
recorded background watts can legitimately have a zero forecast.
Use the [protocol](protocol.json) to assess measured errors and coverage
separately from modeled scheduling outcomes. No prediction grants authority
to operate equipment or establishes economic value.
