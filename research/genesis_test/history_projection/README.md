# Read-only TEST history projection

This adapter converts previously certified, witnessed native rounds into the
`node-native-feed-2` content addressed feed and optional portable payment file
used by the bilingual browser reader in #283. It starts no service, publishes
nothing and has no signing role. Use a separate account and only the public
records listed below. Keep the complete output private until separately
authorized. Never point it at a validator's working directory.

## Inputs

Use the independently verified, original v3.3.3 Python environment with
`cryptogenesis` and `qualification` installed. The tested wheel has SHA-256
`ddc362a25a0e2c180ce6591ddffa03506b5bedab456c450f81e862fdd58aaaff`.
Supply the initial checkpoint digest and selected signed head digest separately,
as SHA-256 of native canonical JSON. A file cannot authorize its own pins.

| Source | Public records | Profile pin | Head |
|---|---|---|---|
| Wallet feed | `profile.json`, original `N.json`, `seal-N.json`, `head.json` | Native wallet network profile pin | Selected signed head, including a permitted renewal |
| Native capture | `profile.json`, the original `seal-N.json` input and complete `accept-N.json` output for each height | SHA-256 of canonical operator profile with chain, genesis, policy and pin | Digest of the retained checkpoint at `--through N` |

Retain only each public seal and matching accepted result. The accepted result
alone cannot supply proposal and phase signatures. The approved profile,
witness policy and independent first checkpoint remain authoritative.
Use `--mode v2` for four opening seats with native capacity
`valueless-bounded-validator-expansion-v2`. The explicit `legacy` mode handles
older four-seat evidence without a capacity field. No mode converts one
profile into the other.

```sh
python3 -IB project_wallet_history.py PUBLIC_INPUTS NEW_DIRECTORY \
  --mode v2 --through "$HEIGHT" --profile-pin "$PROFILE" \
  --first "$FIRST" --head "$HEAD"
```

Omit `--through` for a wallet feed. Add `--transaction "$ID" --receipt "$SHA256"`
to require a specific original transfer and export a portable receipt.
The receipt pin is SHA-256 of canonical native settlement bytes. A new output
directory is required. Use an output only after the process succeeds.

## Output and limits

- `feed.json` is written last. It contains the sole latest entry and optionally
  a top-level `sealParts` list of original CID and sidecar CID pairs for large
  v2 seals. Each chunk still commits to the original raw seal CID.
- `ipfs/` holds raw objects by CID. The existing NODE routes for an authorized
  snapshot are `/feed/<room>` and `/ipfs/<cid>?format=raw`. No route is activated.
- `report.json` records historical pins and evidence digests. Compare its
  first-manifest CID to the independently approved reader pin.
- Optional `payment.json` includes public history, addresses and amounts.
  It cannot restore a wallet.

Native replay authenticates the initial policy, each numbered checkpoint at
issuance, every seal against its own parent roster, state roots and original
receipt bytes. The reader separately repeats verification. A renewed head
never overwrites an original receipt. A valid snapshot proves no current
liveness. A later snapshot must still pass the reader's retained history floor.

This revision accepts up to 128 heights, 32 MiB for the feed and fetched
history, 16 KiB for the feed alone, 40 MiB per portable file, 1 MiB for
ordinary content and at most the native 3 MiB v2 seal limit. It does not
implement long-lived synchronization, enrollment, payment submission or service
deployment.

## Offline reproduction

Obtain [the public receipt artifact](https://github.com/MontrealAI/CRYPTOGENESIS/actions/runs/50513887557/artifacts/17321400660)
and the reviewed `candidate/web/field.py` from the validator build. The
regression test pins the ZIP, evidence manifest, all ten files, operator
adapter and expected products. Run it without extracting the ZIP first.

```sh
python3 -IB test_project_wallet_history.py wallet-TEST-isolated-rounds.zip candidate/web/field.py
```

Optionally append `--segments SOVEREIGN-Consensus-25-Evidence.zip` to verify
the five large historical #130 seals at the transport layer. These are
distinct histories. The hosted #197 fixture demonstrates legacy four-seat
replay at original issuance times, including the operator's readback method
with no signer. It supplies no evidence of admission or of a fresh payment
after moving from four to five seats.

## Private NODE storage

The projector also writes a sorted raw-CID inventory in `index.json`. Authenticate
its `retention_cid` from a separate trusted projection and the first-manifest
`pins.cid` from the reviewed reader configuration. Never derive authorization
from a download or a request. Use a read-only projection directory owned by
the reviewer, a private store with an external disk limit and a single writer.

With the separately verified signer-free NODE package, pass the handle from
`replica.mjs` → `openStore(privateDirectory)` to
`retain(store, projectionDirectory, retentionCID, firstManifestCID)`. Close
it with `await store.stop()` even on failure. After restart, call
`const read = await restore(store, retentionCID, firstManifestCID)` first.
If any object is missing or altered the reader stays unavailable. A partial
store may be retried from the same approved input. Discard failed staging
stores under the host's quota policy. Keep the previous verified store until
the successor has passed verification.

Only an authorized host may map the exact approved room to
`read('feed', live, charge)` and approved raw objects to
`read(cid, live, charge)`. A synchronous activity check and a persistent byte
reservation must each return true. Check shutdown again before delivery.
The host enforces access control, wire limits, deadline and withdrawal.
This module opens no port, changes no NODE role and is outside both packages.
A successful read proves data integrity only. Wallet replay of the original
native evidence remains mandatory.

Run `node test_retention.mjs /verified/Four-NODE-TEST/replica.mjs PROJECTION`
against the complete height-three historical #197 projection and an independently
verified NODE installation. It uses the fixed test pins and a disposable store.
It exercises cold reads, partial copy, wrong pins, shutdown and quota refusal.

## Interrupted commit inspection

If an application persisted one more native block than the witnessed floor,
stop the service. Keep both stores, retained seals and original checkpoints
under custody. Do not lower the floor, clear a vote lock or start a second signer.
`interrupted_commit.py` compares exactly one transition from the authenticated
parent against the cold stored state. It grants no authority and writes no
recovery record. Review the actual protected signing journal separately.
Exercise the fixed #197 fixture with the authenticated package interpreter
using `-ISB check_interrupted_commit.py candidate/service.py RECEIPT_FOLDER`.
