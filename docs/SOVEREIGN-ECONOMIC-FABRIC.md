# SOVEREIGN Ω · Economic fabric

The opt-in `sovereign-economic-fabric.uint256.v1` policy runs in native Compute. Genesis enrolls the issuers, up to sixteen named settlement domains with distinct native reviewer accounts, and an economic record reservation within the existing application page and byte limits. The financial commerce profile requires its existing separate Compute and commerce admissions. The wide profile adds measurements and reconciliation to the destination-bound commerce evidence.

## Quantities and rights

The wire object `sovereign.economic-amount.uint256.v1` commits to an asset ID, a decimal precision from 0 to 18, and canonical decimal atomic units as a JSON string. An asset ID binds the chain, enrolled issuing account, asset name, denomination and terms. Issuance creates the asset once and credits its fixed supply to the issuer. A signed transaction can transfer an application asset in its own denomination. Compute fees retain the native fee schedule.

A funded instrument escrows a positive amount and binds its payer, recipient, reviewing domain, delivery terms and deadline. The payer can allocate a prefunded portion to a child with an earlier deadline. The beneficiary signs the evidence commitment and the domain's enrolled reviewer signs settlement of the exact available amount. After expiration, the original payer can refund the residual. A child refund restores its parent balance. A parent closes after its children close. The depth is bounded at eight. Domains share native finality and the same authenticated state.

A sealed Ω Asset licence can use the same escrow. The purchaser signs the exact price and rights when funding. The current asset owner authorizes those terms separately. Settlement executes the existing sealed licence logic and pays the seller in one state transition. Failed execution leaves rights and escrow as they stood at the previous certified head. Licence instruments close as a whole.

## Certified accounting and recovery

Liquid balances plus open liabilities equal the asset's fixed issuance. The per-asset event commitment advances under native finality. Each asset records gross transfers and settled payouts as a bounded segment count and uint256 remainder. Prefix commitments and the underlying signed archive support exact cumulative verification across receipt rotation. The last 32 Compute receipts remain in the certified wallet working set.

Use a standard unsigned Compute proposal with action `wide_economy` and an exact operation payload. The wallet reviews the native fee, typed quantity and certified instrument before signature. The authenticated record explorer accepts `asset/<id>`, `balance/<id>/<account>` and `instrument/<id>`. The Compute SDK can export these records and verify their inclusion against a separately authenticated root. A witness-backed restore validates the record inventory, the hierarchy and the asset liabilities before applying subsequent certified blocks.

The signed qualification exercises hierarchical payments and refunds, the 257-bit turnover carry, and atomic sealed-licence payment. Run `python -m unittest tests.test_wide_economy -v` on the supported Linux Compute runtime. The hosted Ω Assets workflow retains the signed TEST histories and runs the keyless readers on x86-64 and Arm64. Separately administered domain operation, external economic backing and financial activation require their own evidence.
