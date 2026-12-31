# Acceptance policy 1 · Offline TEST-Y archive

**Beneficiary.** SOVEREIGN Ω participants restoring public proof data on a metered connection. Provide an ordinary lossless archive for each consecutive five-height range. The first range starts with Genesis. Each next range should restore onto the prior directory without re-downloading older bytes. A later range alone cannot authenticate the chain.

**Pinned source.** https://github.com/MontrealAI/CRYPTOGENESIS/tree/e182f87cda44834c68e74d972fd1a9135703f575/docs/test-y/ledger — the full 31 records as published. The order in work.json is Genesis once, then each block and its corresponding witness in increasing height. H05 covers 1–5, H10 covers 6–10 and H15 covers 11–15. Test the choice of method on H05 before applying to H10 and H15.

**Acceptance rule frozen before production.** Each order must restore every expected basename in its batch, byte for byte, as ordinary files. No links, extra files, duplicates, subdirectories, encryption or alternate names. SHA-256, byte length and Git blob identity must agree with the pinned inventory. The number of transferred bytes must be at most the smaller of the two competent baselines. Directories, URLs and extracted file paths from an archive are never trusted. Only ZIP Deflate, tar.gz and tar.xz are eligible. No special client, external dictionary or network request may be needed for restoration.

**Deterministic controls.** Use Python 3.12 stdlib ZIP Deflate level 9 with fixed DOS epoch or USTAR wrapped with gzip level 9, mtime 0. Add ordinary files in work.json order, permissions 0644, uid/gid 0, no owner text, tar mtime 0. Record both sizes before adjudication. An exact tie qualifies. A larger or altered delivery must fail. Effort, failures and retries are recorded separately from transfer volume.

**Authority boundary.** A separate checker determines technical conformity only. This internal task has no external customer, autonomous signing right, acceptance of sale, or claim of independent custody. These inputs are historic public evidence. No delivery advances TEST-Y or changes any settlement.
