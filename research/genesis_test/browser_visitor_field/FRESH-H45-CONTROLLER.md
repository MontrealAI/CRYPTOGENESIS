# Fresh-wallet controller handoff

This supplements FRESH-H45-PRIVATE.md in the same PR. This is inactive software. It is not a field launch package or a live settlement receipt.

## Local reproducibility

Use the verified TEST Python 3.12 runtime, -ISB, the authenticated candidate/baseline and this field directory on the isolated import path. Do not import the generic visitor adapter first. Obtain four files from the repository's research/genesis_test/browser_visitor_service at commit 60e3660116816a9395c1cc841ce34198d94f8792. Those are adapter.py, operator_grant_courier.py, operator_sponsor_handoff.py and operator_vault_binding.py. Use adapters/trial_grants.py from the verified Community TEST distribution. Preserve exact bytes, including terminal newlines. The newer continuity adapter fails the existing owner pin.

Call prepare_fresh_h45_deps.prepare(service_path, trial_path, output_path) with pathlib Paths and a new absolute output directory beneath an owner-only parent. This compares all five sources against owner.owner_session.DEPS before creating the output. No vault is involved. In a clean isolated interpreter with the verified historical certified_funded_floor result, run the following offline checks. No new Genesis or live transaction is required.

```python
from test_fresh_h45_controller import exercise, restart
from test_fresh_h45_readback import Readback
from test_fresh_h45_journal import check
import unittest
exercise(funded)
restart()
suite = unittest.defaultTestLoader.loadTestsFromTestCase(Readback)
if not unittest.TextTestRunner().run(suite).wasSuccessful():
    raise RuntimeError("provider fixture failed")
check(funded, output_path)
```

The controller test mocks finality, owner observations, and the physical channels. The readback tests use synthetic provider replies. The journal test checks the original certified grant against the measured journal nonce guard, with a signer that fails if invoked. It does not demonstrate custody or a new valid signature.

## Field boundary

- fresh_h45_provider defines a separate fresh registration and payment decision. The previous returning-wallet controller and old owner command must never launch this operation.
- fresh_h45_readback compares the original instance and volume bindings, encrypted state, provider schedule readbacks and Free Plan state with independently supplied observations. Positive credits alone cannot establish zero incremental cost. Verify the actual plan terms, eligible use and remaining budget for the window. Arm and read back protective schedules before any activation. Retain authenticated closed-state and execution evidence separately.
- fresh_h45_controller.run_once is the protected-window coordinator. It expects the Mac adapter to supply the authenticated io methods. An outer supervisor must independently guarantee STOP and cleanup even on startup or validation failure, before entry into the coordinator. Pin the measured fresh guest bootstrap, four read-only reports, physical route, owner channel and review decision. Use fresh_h45_seat.FreshSeat and fresh_h45_round.FreshRound only with those bindings.
- fresh_h45_owner.Owner verifies phase order and native evidence. It takes an independently authenticated decision and callbacks. fresh_h45_journal.held_journal retains the sponsor envelope without submission. The Ubuntu runner still requires measured no-swap local custody, authenticated delivery and independent validation of the sponsor and both enrolled witnesses before use. The old witness-only launcher cannot sign a sponsor request or a height-five checkpoint.
- fresh_h45_claims.journal requires a persistent private directory for each control location. A new window cannot clear a claim on a previously attempted nonce. Never delete a claim to retry. Recover the exact journal and compare all four native stores first.
- Use a fresh iPhone wallet with private local backup. Do not reuse any exposed recovery material. Authenticate the browser request independently, distinguish its digest from the signed sponsor transaction ID, and verify both receipts on physical Safari. Keep the link and every private artifact outside GitHub.

The live Mac adapter, Ubuntu courier, fresh measured deployment and physical cellular interaction remain integration and field gates. The presence of these source modules alone cannot satisfy them.
