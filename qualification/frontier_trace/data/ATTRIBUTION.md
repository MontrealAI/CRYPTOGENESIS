# PM100 derivative used for offline TEST

## Provenance and rights

Francesco Antici, Mohsen Seyedkazemi Ardebili, Andrea Bartolini and Zeynep Kiziltan, University of Bologna. *PM100: A Job Power Consumption Dataset of a Large-Scale HPC System*. Zenodo, 2023. Data from CINECA’s Marconi100, May through October 2020. The authors retained jobs with exclusive use of their assigned resources.

The requested [version 1.0](https://doi.org/10.5281/zenodo.8129258) was published on July 21, 2023. [Version 2](https://doi.org/10.5281/zenodo.10047645) followed on October 27. The historical SWF file used here cites [version 3](https://doi.org/10.5281/zenodo.10127767), published on November 24. This study uses that **third-party conversion**. It cannot establish results for version 1.0 or certify equivalence to either original Parquet file.

The [v3 publisher record](https://zenodo.org/records/10127767) lists [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/). Retain credit to the creators, source and licence links, and a description of changes when sharing these data. No endorsement is implied. The data licence does not establish a licence for the converter or other software.

The conversion by **nhan2892005** is pinned to [DOGES-BERT commit 20a727c](https://github.com/nhan2892005/DOGES-BERT/tree/20a727cdaf8219cc0ef9f3fa85f528fa58dd28eb/data). Its [PM100.swf](https://github.com/nhan2892005/DOGES-BERT/blob/20a727cdaf8219cc0ef9f3fa85f528fa58dd28eb/data/PM100.swf) has **231,238** data rows. The v3 catalogue description says **231,116** jobs. A [separate PM100 data card](https://github.com/NatLabRockies/hpc-oda-commons/blob/d5e1bcd7a459052c28f522537ed3780fd38a6803/docs/datasets/cards/pm100.md) also reports 231,238. The 122-row discrepancy is unresolved. The checks below start at the exact SWF bytes. Later revisions of that repository rescale watts and must not be substituted.

## Field meanings and selection

The [historical converter](https://github.com/nhan2892005/DOGES-BERT/blob/20a727cdaf8219cc0ef9f3fa85f528fa58dd28eb/data/extractPM100.py) sorts by submission, replaces identities with ordinals, drops records missing submission time, runtime, allocated cores or power, and truncates numeric fields to integers. It clips negative waits to zero. The [PM100 field definitions](https://github.com/francescoantici/PM100-data/blob/849a25910dc2de7c97a733cef2a075c309d94d99/documentation/job_features.md#L13-L38) and [power aggregation](https://github.com/francescoantici/PM100-data/blob/849a25910dc2de7c97a733cef2a075c309d94d99/extract_data.py#L107-L119) explain the upstream quantities.

| CSV column | SWF index, zero-based | Meaning |
|---|---:|---|
| id | 0 | Letter j followed by the one-based SWF row ordinal, independent of the original Slurm job ID |
| submitted | 1 | Seconds from the earliest submission, before dropping incomplete records |
| cores | 7 | Requested CPU cores |
| limit | 8 | Maximum runtime in minutes, with no implied completion deadline |
| wait | 2 | Seconds between submission and start, clipped at zero |
| seconds | 3 | Recorded runtime in seconds |
| watts | 18 | Truncated arithmetic mean of total sampled node input watts for the job |
| status | 10 | 1 for a state containing COMPLETED, 5 for CANCEL, 0 for other states |
| allocated | 4 | Allocated CPU cores |

The two input power channels are summed across assigned nodes at each timestamp. The mean already includes those nodes. Multiplying it by runtime estimates job-associated energy. It does not measure a peak, guarantee sample coverage, or predict physical consumption after a schedule change.

Days are consecutive 86,400-second bins relative to the earliest submission. They do not identify calendar days. On each day from 0 through 152 inclusive, take the first 24 records in file order requesting 1–32 CPU cores and a time limit of 30–180 minutes, inclusive. Keep all qualifying records if fewer than 24 exist. Equal timestamps retain the order in this particular SWF. There are 29,460 eligible rows before the daily cap and 3,174 afterwards. Of 153 bins, 118 have 24 selected offers, 25 have fewer and 10 are empty. No gap is filled.

The extract uses no outcome filter. All statuses remain. The offer file contains only the identifier, relative submission, requested cores and time limit. The separate outcome file carries the same IDs in the same order. Availability masking for a decision belongs to the evaluation protocol. Both files omit user and group fields. They use ASCII with LF line endings.

## Reproduction

[provenance.json](provenance.json) records source and converter paths, Git object IDs, SHA-256 receipts, selection counts and CSV digests. For optional source acquisition, use a fresh directory and a Git client with partial clone support. Run these commands from the CRYPTOGENESIS checkout root.

```sh
scratch=$(mktemp -d)
rev=20a727cdaf8219cc0ef9f3fa85f528fa58dd28eb
git clone --filter=blob:none --no-checkout --depth=1 https://github.com/nhan2892005/DOGES-BERT.git "$scratch/source"
git -C "$scratch/source" fetch --depth=1 --filter=blob:none origin "$rev"
git -C "$scratch/source" show "$rev:data/PM100.swf" > "$scratch/PM100.swf"
python3 -BS -m qualification.frontier_trace.extract "$scratch/PM100.swf"
```

The Python command runs offline. It checks the historical file, reconstructs both CSVs and compares every byte to the included copies without writing anything. Add `--output "$scratch/verified"` to create a fresh directory containing the verified CSVs. No converter or other code from DOGES-BERT needs to run.
