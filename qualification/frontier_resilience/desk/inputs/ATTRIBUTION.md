# Two historical interval profiles for offline TEST

Each example uses the first complete day of the first residential channel in its pinned mirror. The Git blobs are public excerpts of larger datasets. The publishing organizations provide the data licences. The code licences of the mirrors do not determine data rights. No endorsement by a data provider is implied.

## Konstanz, Germany

Open Power System Data. 2020. *Data Package Household Data*. Version 2020-04-15. [Publisher and source list](https://data.open-power-system-data.org/household_data/2020-04-15/). Primary data from CoSSMic. The [package metadata](https://data.open-power-system-data.org/household_data/2020-04-15/datapackage.json) specifies [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).

[Exact CSV mirror](https://github.com/Chirag-Kathuria-009/Energy_Stimulator/blob/22659c98865234626809e0f69dd5abb5b9359ec2/data/sample/bronze/opsd/household_data_15min.csv) · [Sampling notes](https://github.com/Chirag-Kathuria-009/Energy_Stimulator/blob/22659c98865234626809e0f69dd5abb5b9359ec2/data/sample/README.md).

The mirror starts at 02:00 local time on May 2. The first full day is May 3, 2016. The raw excerpt preserves the header and lines 90 through 186, including both midnight boundaries. The conversion uses only DE_KN_residential1_grid_import. It maps UTC to local summer time (UTC+2), differences successive cumulative readings in kWh and multiplies each difference by 4,000 to obtain mean W over the preceding 15-minute interval. The 96 intervals sum to 10.245 kWh.

This is public-grid import. On-site generation can make this lower than total building demand. The provider may have interpolated gaps or filled them from prior days. The mirror omits interpolation indicators, so complete timestamps do not establish 96 gap-free observations at the source.

## London, United Kingdom

UK Power Networks, Low Carbon London. [SmartMeter Energy Consumption Data in London Households](https://data.london.gov.uk/dataset/smartmeter-energy-consumption-data-in-london-households-vqm0d). The publisher lists Creative Commons Attribution without a version number on the dataset page.

[Exact RTDIP CSV mirror](https://github.com/rtdip/core/blob/43f14e97a6a2329ce2f62bea449091b2d790afcd/tests/sdk/python/rtdip_sdk/data_models/meters/utils/test_data/smart_meters_london/CC_LCL-FullData.csv) · [TU Delft’s explanation of the end-of-interval convention for Low Carbon London](https://research.tudelft.nl/en/datasets/low-carbon-london-smart-meter-data-refactored/).

The first date in the mirror lacks a complete series. October 13, 2012 is the first day with all 48 half-hour values for MAC000002. The raw excerpt preserves the header and lines 49 through 96 with trailing spaces removed. The conversion treats each timestamp as the end of the preceding half hour, using the supplied clock labels without an additional time-zone shift. Multiplying each interval’s kWh by 2,000 gives mean W. The day sums to 11.086 kWh.

## Replay and limits

Run `python3 -B convert.py` to verify the included excerpt and output digests and reconstruct each CSV in memory. Add `--output NEW_DIRECTORY` to save fresh copies. To repeat the extraction, place the original Git blobs in a separate folder as `opsd.csv` and `london.csv` and add `--mirrors FOLDER`. Commit IDs, file paths, blob IDs and SHA-256 digests appear in sources.json.

The conversions repeat each interval mean across its 15 or 30 minutes. They preserve daily energy exactly. The resulting 1,440 rows per day do not resolve minute-level peaks or constitute 1,440 independent readings. These are two retrospective examples. They cannot certify real operating margins or predict future use. The pinned mirrors were checked for internal consistency. They have not been matched byte for byte to the publishers’ complete archives.
