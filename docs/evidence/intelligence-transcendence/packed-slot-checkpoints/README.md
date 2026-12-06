# Authenticated slot checkpoint comparison

The prototype stores sorted 256-bit slot keys and values in a fixed-width stream. The receiver rebuilds the original native Patricia tree, verifies its root against an independently retained commitment, and enforces the supplied word budget. The compressed stock control stores every branch and leaf as NDJSON. Both arms use gzip level 3 and reconstruct identical native node documents.

| Enrolled workload layout | Live words | Compressed stock | Compressed pack | Stock restore | Pack restore |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1,000-Job lower bound | 5,000 | 1,422,445 B | 62,394 B | 0.370 s | 0.139 s |
| 10,000-Job lower bound | 50,000 | 14,222,937 B | 633,190 B | 3.731 s | 1.551 s |

Restore measurements are medians from three new Linux processes using ordinary operating-system file caching. The 50,000-word sample reconstructed all 99,999 canonical tree objects. Membership and absence proofs matched the stock tree. The maximum 256-branch case and empty tree both round-tripped. Eight malformed inputs were refused. [Raw observations](comparison.json)

The source is a compiled AGIJobManager storage layout with synthetic employer words. The stock reader from the authenticated RC.12 public wheel verified the original nodes. The trial exercises checkpoint encoding and recovery outside the ledger. The certified application storage reservation, economic state and deployment policy remain governed by RC.12. The full enrolled Job campaign still needs an admitted resource profile covering at least 50,000 words plus other live state. [Enrolled plan](plan-10000-terminal.json) · [Compiled-layout storage bound](storage-layout-bound.json)

From a source checkout containing this branch and the installed RC.12 runtime, use `python qualification/slot_snapshot_comparison.py /path/to/stock-inputs /path/to/new-output`. Supply the stock compressed fixture and observation record for each population. The standalone evidence bundle includes both input archives, the packed archives and the protocol pins. Output goes to a new directory.
