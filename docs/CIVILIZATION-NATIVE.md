# Certified productive contributions and sale-funded research

`qualification.civilization_native` drives the native wallet, consensus, Job, Frontier Capture, Ω Asset and commercial capital implementations. The exercise uses freshly generated TEST credentials under a common administrator. Each economic signer receives its own Linux namespace, pinned role scope and read-only approval. A receiver can verify the native seals with public material on another machine. The signed contracts, separate buyer and evaluation reports accompany the campaign distribution.

## Verify an existing campaign

Use the distribution's Python environment with its pinned OpenSSL ML-DSA and SLH-DSA support and Wasmtime. `PUBLIC` is the received public history directory. Obtain the `FUNDING`, `SUCCESSOR`, `TERMINAL` and `CUSTOMER_KEY` values through your separately retained commissioning channel. `CUSTOMER_KEY` is the buyer's DER SubjectPublicKeyInfo SHA-256. The first real demonstration funded the original at height 4 and the successor at height 29. Use a terminal checkpoint from the same final distribution as the seals.

```bash
python -m qualification.civilization_native_verify \
  --campaign "$PUBLIC" --funding "$FUNDING" --successor-funding "$SUCCESSOR" \
  --terminal "$TERMINAL" --customer-key "$CUSTOMER_KEY" --output public-verdict.json
```

Before a sale-funded Job exists, omit `--successor-funding`. `--max-blocks 256` is the default runtime budget. Increase this value for longer histories. Each receipt is checked against a contiguous committee-certified history that ends at the held tip. Extra or missing seals, a changed trust root, a substituted buyer and an incompatible scientific decision fail verification. The public verifier runs without participant private keys. The operator creating a new campaign uses a different, mode-0700 `CUSTODY` directory outside the public history. A new genesis changes every entitlement, quote and sale. A funded confirmation must reference that new certified head.

## Run the phases

The following shell helper forwards commands to the live campaign. `MISSION` supplies the preregistered document. `PINS` is a receiver-controlled directory. Export the original externally held head before opening protected inputs. A common-admin rehearsal can facilitate copying but cannot establish independent organizations.

```bash
cg() { python -m qualification.civilization_native "$1" --campaign "$PUBLIC" --custody "$CUSTODY" "${@:2}"; }
cg prepare
cg fund --contract "$MISSION" --anchor "$PINS/funded.json"
```

The first demonstration funded FC-D 300 TEST, FC-I 4,500 TEST, FC-C 500 TEST and an impossible-delivery FC-X 200 TEST. FC-S held no claim on an investment until the seller received a real native sale. Each call preserves the signed transaction, consensus certificate, public opening, exact fee and balance deltas. Failed scientific evidence remains available. Stipends compensate an actual review independently of its verdict.

```bash
cg submit --stage "$STAGE" --evaluation "$RATING" --anchor "$PINS/funded.json"
python -m qualification.civilization_assurance_admission \
  --campaign "$PUBLIC" --custody "$CUSTODY" --anchors "$PINS" \
  --receipt-path "$RATING" --report-path "$TECHNICAL_REPORT" \
  --expected-stage "$STAGE" --expected-receipt "$RATING_SHA" \
  --expected-funding "$FUNDING_SHA" --output "$REVIEWER_INTAKE"
cg resolve --stage "$STAGE" --evaluation "$RATING" --anchor "$PINS/funded.json"
cg stipend --stage "$STAGE"
```

Resolve FC-C only after its independently signed buyer decision passes `cg order`. The native referee verifies the accepted order. `cg refund --stage FC-X` returns the refused principal after the original expiry height. An enrolled worker can use `cg cancel --stage STAGE` while its untouched initial Job is still open. The independent cancellation control at the end of this guide exercises that path on its own fresh genesis.

Every consequential asset action supports `--prepare-only`. Its public intent is then under `asset-intents/`. After checking the actual original document, the respective asset owner or customer uses `qualification.civilization_assurance.approve_asset_intent(CUSTODY, actor, payload)` to enroll that exact payload from its own account. Call the phase again to sign and commit. On the recorded run, the owner registered and quoted before FC-C's fresh trial. A valid FC-C award and a separately signed buyer BUY were necessary for the paid license.

```bash
cg register --prepare-only
# The registered owner's signer receives and approves the qualified descriptor.
cg register
cg quote --prepare-only
# The owner enrolls the exact price, customer and rights.
cg quote
cg order --authorization "$BUY" --enrollment "$BUYER" --customer-key "$CUSTOMER_KEY"
# Complete the already submitted FC-C review and settlement here.
cg purchase --authorization "$BUY" --enrollment "$BUYER" --customer-key "$CUSTOMER_KEY" --prepare-only
# The customer authorizes its own spending intent.
cg purchase --authorization "$BUY" --enrollment "$BUYER" --customer-key "$CUSTOMER_KEY"
cg operate --prepare-only
# The licensed customer enrolls the exact use action.
cg operate
cg supplier --technical-report "$ORIGINAL_FC_C_REPORT" --service-receipt "$PUBLIC/commerce/supplier-invoice.json"
```

The real capital proposal's initial reviewer held a reserved constitutional role. The original h28 rejection and the subsequently enrolled correction remain public. The scientific reviewer continues to control its technical decision. A separate eligible native reviewer must inspect and sign that precise verdict. The owner commits both the original operating-rights grant and all costs before investing from its specific purchase receipt. The asset owner's research delegation lets the appointed worker use the original implementation under supervision. The buyer retains its separate operating license.

```bash
research=(--anchor "$PINS/successor-funded.json" --retained-source "$ORIGIN_CODE" \
  --flywheel "$RETAINED_RECORD" --retention-receipt "$OWNER_RECEIVER" \
  --amendment "$PUBLIC/successor/prospective-dual-review-amendment.json" \
  --additional-cost "$PUBLIC/successor/prospective-review-expense.json")
cg fund-successor "${research[@]}" --prepare-only
# The seller separately approves its receipt-derived investment and expense provision.
cg fund-successor "${research[@]}"
```

At the occupied h29 checkpoint, a separate receiver must retain the raw head and the complete `successor/funding-receipt.json` assignment before the successor evaluation population opens. Use both original digests in the assurance admission step. A successor assessment binds its newly committed program, separately retained original source, funded head, physical output and full report. Supply the same prospective expense and role amendment to replay this recorded candidate. `--amendment` is optional for other valid original appointments.

```bash
cg submit --stage FC-S --evaluation "$SUCCESSOR_RATING" --anchor "$PINS/successor-funded.json"
# The scientific reviewer's admission uses --route scientific and --scientific-output.
# The separately enrolled native reviewer's admission uses --route native,
# the received --scientific-envelope and independently held --scientific-sha.
# Both use --successor-funding, --successor-assignment, --expected-assignment,
# --amendment-sha and the newly held --expected-funding. Their disclosures are public.
cg resolve --stage FC-S --evaluation "$SUCCESSOR_RATING" --anchor "$PINS/successor-funded.json"
cg stipend --stage FC-S
```

The `GO` path settles the exact successor principal. A declined verdict retains the escrow until its permitted disposition. `cg refund --stage FC-S` applies the native deadline. Preserve the terminal pin and export the public scope and role journal with `qualification.civilization_assurance.export_public(CUSTODY, output)`. Private custody stays with the respective simulated operators.

## Reproduce a cancellation and three refusals

This control has an independent new chain and disposable credentials. It funds one fresh 200-unit cancellation test and lets its named worker withdraw while open. Its report includes repeat settlement, repeat refund and repeated cancellation attempts, the native refusal on each, a public cold replay and exact fee treatment.

```bash
python -m qualification.civilization_native_cancellation \
  --contract "$MISSION" --campaign "$CONTROL_PUBLIC" \
  --custody "$CONTROL_CUSTODY" --anchors "$CONTROL_PINS"
```
