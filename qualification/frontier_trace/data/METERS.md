# Measured background profiles for offline TEST

The two CSV files contain historical residential demand. Pairing them with compute
jobs is a simulation. The meters and the jobs were collected separately. No
measurement establishes that the jobs ran in these homes, or that an electrical
installation could support them.

Both publishers specify [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).
Retain the credits, source links, licence link and transformation notes below when
sharing these adapted data. The providers do not endorse the experiment.

| File | First complete days retained | Source lines | Ten-minute rows |
| --- | --- | --- | ---: |
| [belgium.csv](belgium.csv) | 112 days, 2016-01-12 through 2016-05-02 | 44–16,171 | 16,128 |
| [homeh.csv](homeh.csv) | 49 days, 2016-06-10 through 2016-07-28 | 587–71,146 | 7,056 |

Line numbers start at 1 and include the header. The first date in each archive
member is incomplete. Selection starts at the following midnight and keeps a
fixed number of consecutive whole days. Each date has 144 rows. The header is
`date,time,watts`. Times run from 00:00 to 23:50 in steps of ten minutes.

The source clock labels have no UTC offset. This TEST treats each as an interval
start and uses the published clock grid without time-zone correction. The exact
start versus end convention is unverified. The Belgian series includes a full
grid on the spring daylight-saving change date. Treat these as nominal days.
No selected reading was missing, skipped or filled by the extractor. That check
cannot identify upstream gap filling. Interval means can hide short peaks.

## Belgium

Luis Candanedo (2017). [Appliances Energy Prediction](https://doi.org/10.24432/C5VC8G).
UCI Machine Learning Repository. [Dataset description, units and licence](https://archive.ics.uci.edu/dataset/374/appliances%2Benergy%2Bprediction).
[Original ZIP](https://archive.ics.uci.edu/static/public/374/appliances+energy+prediction.zip).
See also Candanedo, Feldheim and Deramaix (2017), [Data driven prediction models
of energy use of appliances in a low-energy house](https://doi.org/10.1016/j.enbuild.2017.01.083).

The archive member `energydata_complete.csv` matches the [author's pinned CSV](https://github.com/LuisM78/Appliances-energy-prediction-data/blob/e3e4c27a4ae2b41b21f84b4c9ac2d822d3d0ace1/energydata_complete.csv)
with Git blob ID `7535108143b2f78a0fbaa38b99ff20be5f475f96`. UCI describes
M-Bus energy metering every ten minutes. Only the date and `Appliances` channel
are used. Multiplying Wh per ten minutes by six gives mean W. The separate
lighting, environmental and artificial variables are excluded. This represents
appliance demand and should not be interpreted as an entire site's load.

## UMass Smart* Home H

[University of Massachusetts Amherst, Smart* Data Set for Sustainability](https://traces.cs.umass.edu/docs/traces/smartstar/),
2017 release, Home H [electrical archive](https://lass.cs.umass.edu/smarttraces/2017/HomeH-electrical.tar.gz).
See Sean Barker, Aditya Mishra, David Irwin, Emmanuel Cecchet,
Prashant Shenoy and Jeannie Albrecht (2012). Smart\* — An Open Data Set and Tools
for Enabling Research in Sustainable Homes. SustKDD 2012.

The archive's `SUMMARY_HomeH-meter2.txt` specifies one-minute frequency.
Use `Usage [kW]` from `HomeH/2016/HomeH-meter2_2016.csv`. Meter 1's usage
column is all zero. For each ten-minute block, average the ten original
decimal kW readings, multiply by 1,000 and round once to the nearest whole W,
with half watts rounded up. The rounding error is at most 0.5 W per block.
The repeated clock hour on 2016-11-06 falls outside the selected window.

## ADRENALIN investigation

Bengtsson, Amos, Gomez Garcia and Lien (2025). [ADRENALIN, version 1.0](https://doi.org/10.5281/zenodo.15012288).
RISE Research Institutes of Sweden. The [DataCite record](https://api.datacite.org/dois/10.5281/zenodo.15012288)
lists CC BY 4.0 and describes UTC timestamp/value CSVs grouped by building.
The Zenodo record API returned HTTP 403 in this environment. We could verify
the version metadata only. No building archive, meter units, sample coverage
or file hashes from that dataset were verified. No ADRENALIN observations are
included here.

## Verify the conversion

[meters.json](meters.json) records the archive URLs, byte counts, SHA-256 pins,
member names, line ranges, source units and output hashes. To check the included
files, use the two original archives locally, in the order shown below. Run
from the repository root. The conversion requires only the Python standard
library and repository code. It performs no network access.

```sh
python3 -BS -m qualification.frontier_trace.meters /path/to/uci.zip /path/to/HomeH.tar.gz
```

The command verifies each archive before reading its selected member in memory.
It checks the channel, timestamps and measurements, then compares both CSVs
and the manifest byte for byte. Adding `--output NEWDIR` writes a fresh copy of
those three files instead. An existing output directory is rejected.
