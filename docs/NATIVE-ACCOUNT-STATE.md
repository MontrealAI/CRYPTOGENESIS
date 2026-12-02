# Governed native account capacity

[Français](NATIVE-ACCOUNT-STATE-FR.md)

Sustained-round valueless histories can activate a native account tree through the enrolled evolution registry. A governor quorum and the separately enrolled storage reviewer authorize each reservation. Validators then certify the exact transition against the outgoing height, block and state root. The same rules apply to subsequent increases.

## State and authorization

| Operation | Protocol rule |
| --- | --- |
| Activate | Admit the `account-state` slot with implementation `radix-native-accounts-v1`. Its predecessor is the certified `storage` descriptor and its reservation must cover every existing account. |
| Expand | Name the exact active `account-state` descriptor and sign a strictly greater account reservation. The next block commits the changed reservation and keeps existing account records and obligations. |
| Enroll | A `sponsor_accounts` intent funds one to seven distinct, ordered accounts. Every new owner proves possession of both enrolled signing families over the exact batch and their account identity. The sponsor authorizes one nonce and the applicable fee for each account. The batch occupies its own block and its envelope fits within 256 KiB. |
| Spend or recover | Existing account operations use the same ownership policies, nonces and proofs. Account IDs assigned to Compute remain stable. The new tree uses a derived credential index to enforce spending and recovery key separation. |
| Observe | A wallet can verify an account against an independently retained certified state root. A keyless observer can restore a witness-authenticated manifest and its content-addressed objects, then resume from that head. |

The tree uses SHA-256 to place ASCII account identities and a domain-separated SHA-384 and SHA3-384 pair to commit each node. Buckets hold up to 16 records. An ordinary account update rewrites the affected paths, and each node tracks the total balance of its descendants. Validators still reconcile custody in accounts, contracts and escrow against the genesis allocation. Legacy blocks keep their original commitments and validation rules.

Reservations govern admission. Operators size memory, disk, transport and recovery windows for each increase. Each validator still maintains the native state locally. Native signer stores retain durable vote locks and certified history. Witnesses retain their own policy and checkpoint pins. The public HTTP gateway retains its 128 KiB limit, so its enrollment requests may contain fewer accounts than the mutually authenticated peer intake.

## Reproduce

Use a clean Git checkout, Python 3.12+, OpenSSL 3.5+ and libsodium. Install the pinned Compute requirements. The following four-peer mTLS campaign certifies migration, registrations, expansions and a settlement. It restarts a validator and exercises keyless checkpoint recovery with disjoint disposable witness keys.

```sh
python -m pip install -r sovereign_compute/requirements.txt
python -m qualification.native_account_expansion certify runs/account-peer --initial 21 --next-capacity 24 --live
python -m qualification.native_account_expansion verify runs/account-peer --head /path/to/retained-peer-head.json --witness-output runs/account-witness-rehearsal
```

Retain `head.json` through a channel separate from the files being verified. For the full capacity campaign, omit `--live`, `--initial` and `--next-capacity` when certifying. The campaign fills 32,768, 32,769 and 32,776 account reservations in order and carries a funded Compute obligation across all three transitions. It writes bounded compressed shards of native certificates, the genesis, content-addressed snapshot objects and a wallet proof. Provision several gigabytes for the public history and recovery and plan for a longer cold replay. The independent verification command uses the same interface with the retained head for that campaign.

The direct quorum profile in the large campaign requires the scheduled validator and a native quorum. It has no view change. The mTLS and witness rehearsals exercise separate disposable credentials on one host. Sustained operation and host independence require their own commissioning records. Financial activation follows its separately authorized release profile.

[Ubuntu services and recovery](UBUNTU-TESTNET-SERVICES.md) · [Historical scale evidence](STELLAR-SCALE.md)
