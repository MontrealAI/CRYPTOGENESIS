# CIVILIZATION Ω — authenticated domain authority cutover

**PASS_SINGLE_FENCE_LAB_ONLY (local).** Stacked on PR #42. The candidate adds a real cryptographic and durable transaction boundary to the earlier state-composition model. It does not change RC.8 consensus or financial authority.

## Experiment

Start with uniform toy balances (one unit per logical identity) over 100 trillion and 100 quintillion IDs. No individual keys/records for this population. Five disposable authority identities per run each hold ML-DSA-65 and SLH-DSA-SHA2-128f credentials. Exact commands bind chain, current registry commitment, operation, domain, epoch and arguments. Incoming and outgoing authorities and governor sign cutover; one domain-role signature bundle authorizes each local transfer (individual owner authorization remains abstracted).

An SQLite WAL/FULL transaction consumes parent authority, installs canonical disjoint child intervals and fresh epochs, and commits the signed journal with the state. A second concurrent submission must refuse. After local writes, merge consumes both child authorities and installs a new parent epoch and role. Reject stale or retired epochs, old role signatures, cross-domain transfer, missing PQ family and substituted arguments. Kill an actual child process after staging SQL changes before COMMIT; restart and verify the current commitment is unchanged before resubmission. Recompute every accepted transition and compare a separately written sparse per-ID balance/nonce and range/epoch oracle. The oracle reuses the adaptive commitment implementation, not an independent cryptographic implementation.

A fresh current pin must be supplied externally for every committing operation. A restored stale store refuses against that pin. A deliberate adverse control uses a stale store AND stale anchor and successfully replays the old split. That is why a distributed successor needs a qualified non-equivocating quorum and independently retained current epoch/checkpoint anchors; the local registry alone cannot guarantee resistance to simultaneous rollback. A commit whose resulting anchor update is uncertain must stop until authenticated reconciliation. This research does not implement a distributed monotonic anchor.

## Measured scope

| Population | Signed accepted events | Replayed individual PQ signatures | Negative controls | Public signed receipt | Final state checkpoint |
|---:|---:|---:|---:|---:|---:|
| 100,000,000,000,000 | 6 | 24 | 11 | 343,926 B | 276 B |
| 100,000,000,000,000,000,000 | 6 | 24 | 11 | 343,962 B | 306 B |

Both local cases conserve exactly their initial toy supply, reject stale authority, admit one racing split, recover from the actual pre-commit process exit, and reproduce the state from public signed events in a new process. Total observed time 3.66 s, peak RSS 107,552 KiB (single Linux sandbox observation). Local evidence includes Git blob, receipt hashes and separately recorded pins. The public receipt cap is 1 MiB per experiment. This is not native consensus, dense wallet activity, production storage or measured economic throughput. The small terminal checkpoints result from very few diverging accounts. No GPU or huge archives.

## Reproduce on Linux, Python 3.12+ and OpenSSL 3.5+ with both PQ families

```sh
python qualification/adaptive_authority.py --public /tmp/authority-public
python qualification/adaptive_authority.py --verify RECEIPT GENESIS_PIN FINAL_PIN
```

Get the two expected pins via a separately trusted channel. The hosted laboratory derives its fresh pins under common administration; it does not establish organizational independence. Disposable secret keys and SQLite stores stay in a temporary directory. Only public signed receipts and reports are retained. Fresh ceremonies produce different keys and roots. The local observed receipt hashes in the evidence record are not claimed to be included in this branch; hosted CI produces its own public bundles.

## Required native successor (NO-GO until qualified)

1. Replace the single serial fence with authenticated quorum-authorized parent freeze/child activation over exact state and obligation roots. Prevent either old or overlapping authorities spending; preserve all live escrow, contracts, rights, nonces and history. Preserve independent local operation for stable domains without a global registry transaction per transfer.
2. Qualify monotonic recovery and non-equivocation under actual administrative independence, conflicting proposals, delayed delivery, partial deployment, stale restore, signer loss and partitions. Refuse unsafe timeout refunds; preserve unresolved obligations.
3. Add actual owner signatures, real native wallets/fees, native domain proof transport, membership rules, and full admission/consensus/replay qualification.
4. Test sparse and dense heterogeneous activity, load hot spots, state fragmentation, multiple nested cutovers and many separately operated domains. Compare against strong conventional authenticated trees/packed state and measure all costs. Bind every operation; expand resource profiles by governance, not by silently lifting limits.

## Français

Le laboratoire utilise de véritables signatures post-quantiques et une clôture transactionnelle SQLite pour transférer l'autorité d'un domaine aux domaines enfants puis au successeur. Les soldes sont simulés et les identités logiques sont représentées de façon compacte. La reprise exige un engagement courant obtenu par un canal de confiance distinct; un ancien état accompagné d'un ancien engagement peut rejouer la transition. La qualification distribuée, les droits individuels, l'admission native et la capacité physique restent à établir.
