# R01 customer and economic accounting

[Lire en français](LIRE.md)

One disconnected recovery team represents one potential order. The buyer has 20,000 valueless TEST and commits a maximum of 15,000 to this incident. Its staff can spend 150 minutes on the problem at 100 internal credits per minute. The new supplier and incumbent alternatives each promise reconstruction of the same authenticated objects, nonexclusive operating rights for the same period, service continuity, a refund obligation and a signed delivery record.

| Predeclared tender | Managed service | Additions | All-in TEST |
| --- | ---: | ---: | ---: |
| Registered native supplier | 12,000 | 1,203 for purchase and 1,203 for use | 14,406 |
| New ordinary supplier | 12,000 | 3 for payment and 3,000 internal onboarding | 15,003 |
| Existing ordinary supplier | 12,000 | 3 for payment | 12,003 |
| Self-service with equivalent obligations | 0 | Buyer absorbs delivery and support | 0 as a bid when accepted |

The new-supplier scenario saves 597 TEST relative to that bid and leaves the buyer 594 below its ceiling. An incumbent ordinary supplier wins by 2,403. Both suppliers need 120 staffed minutes for the core quotation. Three ten-minute handoffs account for the scenario difference. At 24.03 additional ordinary minutes the offers tie, and the ordinary route wins. Any eligible lower total bid also wins. A free DIY archive or standard compression competes directly when a team can undertake the same service and rights obligations. Repeated file retrievals and additional test runs count as zero new orders.

The technical evaluator qualifies one previously unopened delivery. The separately enrolled customer binds the population, funding, source, delivered bytes and a freshly exercised ordinary signed checkout before issuing its own authorization or refusal. A separate native transaction transfers the price. The ordinary run uses five temporary role keys, transactional SQLite in full-sync WAL mode and a portable, dual-signed hash-chain checkpoint. Tests cover normal settlement, missing delivery, competing writers, replay, interrupted posting, wrong role, a changed export and a changed detached checkpoint. The ordinary role keys and the automated customer share project administration.

## Reproduce

Use Python 3.12+ and OpenSSL 3.5 for the standalone economic tools. The native reader also requires the repository's pinned dependencies, including Wasmtime. Run from the root of the source checkout. Obtain `PINS.json`, the tender, the customer enrollment, the platform checkpoint, all source receipt files and the external fingerprints from their original custodians. The machine results use the original artifact bytes, including their terminating newline.

```sh
python -m unittest discover -s tests -p test_civilization_economy.py -v
python -m qualification.civilization_economy.ordinary run --technical FC-C.json --technical-sha256 "$FC_C_SHA" --out conventional.json
python -m qualification.civilization_economy.ordinary verify --record conventional.json --technical-sha256 "$FC_C_SHA" --checkpoint-sha256 "$ORDINARY_CHECKPOINT_SHA"
python -m qualification.civilization_economy.customer verify --authorization customer-authorization.json --enrollment customer-enrollment.json --public-key-sha256 "$BUYER_SPKI" --terms-sha256 "$TERMS_SHA"
python -m qualification.civilization_economy.native --folder native-run --head terminal-head.json --head-sha256 "$HEAD_SHA" --customer-authorization customer-authorization.json --customer-enrollment customer-enrollment.json --customer-key-sha256 "$BUYER_SPKI" > native-economic-replay.json
python -m qualification.civilization_economy.accounting report --evidence sources --manifest cost-inputs.json --native native-economic-replay.json --ordinary conventional.json --buyer customer-authorization.json --enrollment customer-enrollment.json --buyer-key-sha256 "$BUYER_SPKI" > economic-account.json
python -m qualification.civilization_economy.accounting verify --report economic-account.json --signature economic-signature.json --key-sha256 "$ECONOMIC_SPKI"
```

The source verification path is read-only. `customer enroll` and `authorize` create private exercise credentials and new signed interventions for a new local campaign. Standalone `ordinary run` also creates fresh ephemeral benchmark keys and time measurements. An already issued buyer statement binds the original ordinary record and checkpoint. Use `ordinary verify` on the supplied originals when receiving an existing exercise.

## Interpret the accounts

| Account | Recognition |
| --- | --- |
| Research principal and awards | Initial commissions, accepted amounts, actual payments, rejected claims, refunded principal and separate reviewer stipends come from certified native transitions. |
| Customer order | Authenticated completed FC-C, a separately signed favorable decision, a certified cash sale and a later native customer operation produce one simulated served order. |
| Successor capital | The seller traces amounts to the original settlement transaction, pays the public-source supplier, separately retains a refund and maintenance reserve, and funds the next research job from the residual. The income statement lists actual fees and unpaid liabilities separately. |
| Program economics | The USD tab uses replaceable resource and labor scenarios. It contains zero external customers, invoices, cash revenue or currency conversion. |
| Economic necessity | The SQLite system supplies ACID procurement and externally retained signed receipts. Multiple native validators supply governed common settlement. Actual external market demand, cross-organization resilience and a comparative decentralization premium require independent evidence. |

The base replacement-cost scenario allocates $95/h engineering, $75/h review and $65/h administration to 360/120/60 minutes of development, assurance and administration. Sixty of the engineering minutes cover unsuccessful or abandoned paths inside that allocation. Each paid order consumes another 20/20/10 minutes across those roles and ten engineering minutes of maintenance. Field and laboratory observations charge machine resources; role windows already covered by those floors are counted once. Inference uses a disclosed range of assumed tokens because actual usage and a provider invoice are unavailable. Geographic tariffs, employer overhead, support workload and order frequency can all change the result. Each scenario exposes its unit contribution, break-even count, and zero through twenty distinct orders. These figures describe a resource-replacement scenario under common administration.

The complete dated pricing references and the frozen numerical assumptions are in [terms.json](terms.json). Inspection functions are `customer.tender`, `customer.prepare`, `customer.verify`, `ordinary.readback`, `native.balance_sheet`, `accounting.resource_rows`, `accounting.price` and `accounting.check_attestation`.
