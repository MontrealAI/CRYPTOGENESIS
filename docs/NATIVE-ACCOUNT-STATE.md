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

## Funded transition on a populated candidate

The historical RC.5 account campaign and this candidate have different genesis identifiers. RC.5's archived source creates disposable signing keys, enables the original Compute profile and settles its one Job before the published height of 4,692. Continuing the historical chain requires the original authorities and a constitutionally admitted profile transition. The integrated qualification starts a fresh valueless lineage with strict Compute and enrolled component reviewers. It carries a funded Job through account growth, then places a funded Prague vault, accepted Job, refundable Job and licensed Ω Asset on that same ledger before the runtime and storage transitions.

The asset retains an FC-C certificate from published RC.5. Download `frontier-capture.zip` for tag `sovereign-testnet-v0.1.0-rc.5`, verify its SHA-256 `11950ba58dcc230bab2d20d1b5a4524ebf806cbb7eed7050442f5fbd0abb814f`, and extract it into `capture-rc5`. The pinned original checkpoint is in `qualification/populated-capture-head.json`. Its separate [producer artifact](https://github.com/MontrealAI/CRYPTOGENESIS/actions/artifacts/15689963891) has ZIP SHA-256 `334fc9b9f22cd6d70996ef7fe5cccbce10a6d734eb75c9d2ec35dbcf08d11148`. The receipt identifies its original chain, settlement and entitlement. Reuse on the candidate confers no additional reward.

With a clean checkout and the pinned Prague dependencies installed, run the following in Bash. Choose a new output directory. Before independent verification transfer the two public pins through the trusted channel. On other systems, supply the path to the OpenSSL 3.5+ shared library used for qualification.

```bash
python -m pip install -r sovereign_compute/prague-requirements.txt
args=(--capture-history capture-rc5 --capture-head qualification/populated-capture-head.json
      --capture-source 2804e9019a705b4ba2ef26cc6242256f7c985040 --libcrypto /lib/x86_64-linux-gnu/libcrypto.so.3)
python -m qualification.populated_continuity certify ./populated "${args[@]}"
python -m qualification.populated_continuity verify ./populated "${args[@]}" \
  --head ./trusted/head.json --recovery-pin ./trusted/recovery-pin.json
```

The default certifies 32,776 accounts. For a smaller 31-account rehearsal append `--initial 21 --next-capacity 24` to both commands. The verifier replays from genesis, restores a previously certified intermediate state under a disposable witness threshold, replays the same suffix from that checkpoint and requires both terminal roots to match. The report reconciles custody, fees, balances, nonces, refunds, the asset licence and its authorized use. This local rehearsal covers authenticated state recovery with a separately keyed, commonly administered quorum. Independent administration, service outages and financial commissioning require their own evidence.

The RC.6 producer also kills a dedicated keyless follower immediately after it commits the withdrawal. The next process must recover the exact committed head, reject the repeated certificate and finish the outstanding obligations. The Linux release consumer repeats this exercise from `populated-continuity.zip` using the separately retained terminal head and witness policy pin. The archive contains the immutable RC.5 Capture input needed for offline replay.

```sh
python -m qualification.populated_process_interruption ./populated ./new-observer \
  --head ./trusted/head.json --recovery-pin ./trusted/recovery-pin.json \
  --libcrypto /lib/x86_64-linux-gnu/libcrypto.so.3
```

Le réseau publié de la RC.5 et le réseau d’essai peuplé de la RC.6 ont des genèses distinctes. Sur ce dernier réseau, le vérificateur rejoue les certificats depuis la genèse puis depuis le point de contrôle authentifié. Un exercice distinct interrompt l’observateur après le retrait. À la reprise, il doit refuser le certificat déjà exécuté, régler et rembourser les mandats restants et retrouver la même racine finale.
