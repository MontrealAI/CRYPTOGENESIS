# Historical inputs for the offline uncertainty TEST

The two sources come from different systems and years. This experiment pairs
requests with a residential background in a simulation. It cannot establish
physical safety, site savings, ownership or commercial value. Both archives
were available locally. The separation between planning and scoring is in
software, without external blinding.

## Rebuild and verify

Use Python 3.12 from the repository root. The CSVs and [manifest](provenance.json)
are sufficient for ordinary local replay. No external packages, network access
or credentials are needed. To reproduce the conversion, provide the exact
[historical SWF](https://github.com/nhan2892005/DOGES-BERT/blob/20a727cdaf8219cc0ef9f3fa85f528fa58dd28eb/data/PM100.swf)
and [Home H electrical archive](https://lass.cs.umass.edu/smarttraces/2017/HomeH-electrical.tar.gz).
See the [source acquisition commands](../../frontier_trace/data/ATTRIBUTION.md#reproduction).

```sh
python3 -BS -m qualification.frontier_uncertain.data /path/to/PM100.swf /path/to/HomeH.tar.gz
python3 -BS -m unittest tests.test_frontier_uncertain_data
```

The first command checks both original files, the extracted meter member and
the two prior exclusion lists. It recomputes the four CSV files and manifest
and compares every byte. Add `--output NEWDIR` to copy the verified reconstruction
to an unused path. The tests need only the repository. They exercise the
scoring interface with synthetic labels.

## What the planner can see

Use `sources = data.load()` and pass only `data.request(sources, d)` to the
planner. Reserve `data.outcome(sources, d)` for accounting after the plans
are fixed. It returns recorded seconds, mean watts, status and allocated
cores by job ID plus the full day of 144 meter intervals.

The [previous study](../../../evidence/frontier-trace/) supplies two exclusion
lists. Remove all 3,174 IDs from [its main extract](../../frontier_trace/data/offers.csv),
including training, and all 130 IDs from [its later week](../../../evidence/frontier-trace/transfer/input.json).
The new rows share a source, submitters and relative dates with that research.
No prior job ID or earlier meter day is reused.

In the pinned SWF, a day is a consecutive 86,400-second bin from the first
submission. Keep requests for 1–64 cores and 1–180 whole minutes, inclusive.
Ties retain file order. Keep all job statuses.

* [Training](history.csv) covers days 0–68. All 22,810 eligible unused jobs
  satisfy `submitted + wait + seconds <= 70 * 86400`. Three have zero runtime.
  None have nonpositive watts or more than 100,000 W. Exclude those three
  rows to conform to the original planner's training schema. From the remaining
  22,807 take ranks `floor(i * 22806 / 3599)` for `i = 0..3599`, zero-based.
  These 3,600 observations stay fixed. Day 69 is unused.
* [Offers](offers.csv) contain the first 48 eligible unused requests per
  relative day 70–153, or all if fewer, for 2,967 requests in total.
  Keep empty batches on days 88, 89, 90, 95 and 96. [Outcomes](outcomes.csv)
  have the same keys and ordering. No status, execution or power filter
  determines inclusion.
* `j` plus the SWF ordinal identifies each job for joining records. Use
  `tag` only for equality. The [converter](https://github.com/nhan2892005/DOGES-BERT/blob/20a727cdaf8219cc0ef9f3fa85f528fa58dd28eb/data/extractPM100.py)
  defines zero-based fields 11, 9 and 15 as factorized submitter, requested
  memory and partition. Assign the tuple a token `t1`, `t2`, … on first
  appearance among the sampled training rows, then the selected offers.
  The components are omitted. Equality can link repeated submissions and the
  public source remains linkable. Treat the labels as pseudonymous. Neither
  numeric suffix is a predictive quantity. The planner receives only tags
  for training and the current queue.

Each forecast uses the preceding seven complete [Home H](homeh.csv) days.
Use meter 2, `Usage [kW]`, one-based source lines 81,227–212,266 including
the header in the numbering. This is 131,040 continuous one-minute readings
from 5 August through 3 November 2016. Clock labels have no specified UTC
offset. Treat them as interval starts, without timezone adjustment. For each
ten-minute block, convert the decimal kW mean to W and round once to the
nearest integer, with halves rounded up. No missing minute is filled. Means
can conceal short peaks. The first seven days are forecast history only.

| Cohort | Relative days | Meter dates in 2016 | Modeled cap |
|---|---|---|---:|
| A | 70–111 | 12 Aug – 22 Sep | 2,500 W |
| B | 112–153 | 23 Sep – 3 Nov | 2,200 W |

## Credits and limitations

Both datasets are adapted under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Retain the credits, links, licence and descriptions of changes. No endorsement
is implied. The data licence does not cover third-party software.

* Francesco Antici, Mohsen Seyedkazemi Ardebili, Andrea Bartolini and Zeynep
  Kiziltan (2023), University of Bologna. [PM100](https://doi.org/10.5281/zenodo.10127767),
  CINECA Marconi100. The third-party SWF by nhan2892005 at DOGES-BERT
  `20a727c` cites v3. Its 231,238 rows differ from the catalogue's 231,116.
  Equivalence to the original Parquet or requested v1 is unverified. See
  [field meanings](../../frontier_trace/data/ATTRIBUTION.md#field-meanings-and-selection)
  for upstream omissions, clipped waits, status mapping, integer truncation
  and job power averaged across recorded time samples.
* University of Massachusetts Amherst, [Smart*](https://traces.cs.umass.edu/docs/traces/smartstar/),
  2017 release, Home H meter 2. Sean Barker, Aditya Mishra, David Irwin,
  Emmanuel Cecchet, Prashant Shenoy and Jeannie Albrecht (2012).
  *An Open Data Set and Tools for Enabling Research in Sustainable Homes*.
  [Source details](../../frontier_trace/data/METERS.md).
