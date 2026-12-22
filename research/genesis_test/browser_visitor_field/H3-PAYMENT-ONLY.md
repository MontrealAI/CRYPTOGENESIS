# TEST only: returning Safari wallet, Block 3 to Block 4

[Original Block 3 receipt](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7931126160) · [Verified shutdown and private backup](https://github.com/MontrealAI/CRYPTOGENESIS/issues/184#issuecomment-7931156566) · [Keyless Block 3 replay and proof export](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7931256288).

The original grant already finalized. Do not enter the H2 `field_h24.py` path, use a second sponsor request, pre-sign a transaction file, or reset Genesis. The H3 readback is historical when validated at issuance. Renew it before any later stock restore.

1. Independently bind the original H3 proof and grant ID, original four seat identities and their exact consumed state, fixed recipient Alice, 7 TEST and 9 TEST fee. Confirm the iPhone can recover this same funded wallet locally if the previous origin is gone; never ask for or export a recovery code. Serve only a private trusted HTTPS origin; await exact start/cleanup approval.
2. Use `h3_payment_readback.certified_funded_floor` to reconstruct the head, grant account and retained two-witness checkpoint. Bind new witness-only approval, renew that same floor, and verify the original four read-only stores with no unexplained pending intent, future votes/journals or active marker. Keep the approved outer guest expiry identical to the external authority. Independently arm STOP for the four validators and gateway before starting any.
3. Bind authenticated H3 seat channels and the private returning-wallet ingress to `field_h34_payment_only.finish_current_payment`. The coordinator has no grant path and no keys. Enable the payment control only once the wallet has independently verified the funded H3. Confirm one local Safari signature; if the response is lost, query and reconcile the exact ID without sending again.
4. Before a witness signs, the local owner helper calls `verified_h4_for_witness` using the independently pinned run, exact received payment ID and H3 floor. Publish the request after the native seal is durable. The witness channel must not have sponsor or payment signing capability. Require three native votes and two history witnesses, four durable receipts, one independently verified iPhone receipt, confirmed shutdown and cleanup.
5. Expected certified balances: returning wallet 84, Alice 96, fee collector 41, sponsor 9,685; 10,000 total TEST. If anything differs, stop and preserve evidence. The currently tested callbacks are disposable; **do not start the old live driver or claim actual Safari settlement** from this runbook.

### Reproduce the read-only seat qualification

From this branch, use the authenticated v3.3.3 kit, reviewed stock-controller module directory, original review ZIP, and the exact previously qualified WAL adapter (see `WAL_SOURCE` in `seat_preflight_h3.py`). Assemble a **key-free** proof directory with `public-profile.json`, `witnessed-3.json` and `seal-1.json` through `seal-3.json`; use the historical backup and replay evidence linked above. Do not pass a live store or vault.

```sh
LD_LIBRARY_PATH="$KIT/candidate/lib" "$KIT/python/bin/python3.12" -ISB \
  research/genesis_test/browser_visitor_field/test_seat_preflight_h3.py \
  "$KIT" "$REVIEWED_STOCK_MODULES" "$REVIEW_ZIP" "$PINNED_WAL_ADAPTER" "$KEY_FREE_PROOFS"
```

[Offline evidence](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7931553288): real H3 proof and scratch SQLite WAL; the positive kernel mount check was simulated. The production outer wrapper must still prove read-only mount, exclusive fence, host/volume identity, and matching four-seat observations before any mutation. The check itself is unsigned and does not grant authority.

### Allow time without weakening witness freshness

The approved Community Genesis profile limits a witness checkpoint to **3,600 seconds**. Do not promise a two-hour signing window on one checkpoint, change Genesis to extend it, or start the checkpoint clock while the Founder is waiting for setup. Keep wallet recovery and inspection separate from signing readiness. If a longer Founder availability window is needed, finish preflight before unlocking and verify current witness coverage for the actual live restore/payment window. An expired proof is historical evidence only; first reconcile by the same transaction ID if submission is uncertain. Do not automatically re-sign or resend.

The public opening is a different decision. Until field qualification, keep the four AWS validators and gateway stopped. In #188 preserve signed proof commitments and redacted facts, not private operational bundles, credentials or wallet recovery material.

### Rebuild the archived inactive source inventory

The historical 26-file manifest is a **staging** manifest, not a hash list of
this Git directory. Twelve exact files from `b424228` receive one additional
trailing LF; six are copied byte-for-byte from the pinned commits named in
`stage_h4_inactive_sources.py`. The eight remaining inputs must come from the
existing authorized, hash-pinned **source-only** companion directory. Do not
substitute a similarly named file. No private companion contents, proofs,
provider controls, wallet or operational files are published by this recipe.

From a checkout containing the two Git objects (fetch the exact commit IDs
from the repository if necessary), use the existing reviewed companion data
and a fresh, non-existent scratch destination:

```sh
python3 -ISB research/genesis_test/browser_visitor_field/stage_h4_inactive_sources.py \
  "$CHECKOUT" "$AUTHORIZED_SOURCE_ONLY_COMPANION" --output "$NEW_STAGE"
"$KIT/python/bin/python3.12" -ISB "$REVIEWED_PAYMENT_GUEST_BOOTSTRAP" \
  --verify-source "$NEW_STAGE" a84960f60de7f2156c7837c1129e3b17ef35ce7df6dd81031a6cec0b182c021a
```

The recipe validates all 26 files before writing and refuses a changed,
missing or non-regular companion; it never overwrites a stage. Use
`--check-only` instead of `--output` for a check without writes. The unchanged
inactive verifier must pass as a separate step. The source result does not
bind the provider installer or STOP controls, qualify a physical iPhone
payment, or authorize startup. Do not use a historical manifest for a
different build.
