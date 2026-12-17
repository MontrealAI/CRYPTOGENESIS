# Shared TEST preview · reader and wallet

Source candidate only. The existing operator controls the deployed room. Keep the room binding, proof routes, service limits, wallet storage and historical snapshots. The temporary preview still has a 40-block service limit. Longer stream tests do not raise that limit.

## Participant checks

* Wait for the network check. An empty session directory and a failed connection have different messages. “Connected” requires a recent heartbeat, a usable lease, a report of at least three of four seats, and a feed index consistent with local certificate replay. The heartbeat cannot certify a payment. Blocks advance when validators certify requests.
* On the same browser, the reader saves only the standing room identifier and the last verified height and tip. It rejects a different standing room, a shorter prefix or a conflicting tip. A fresh device still needs a trusted origin and bootstrap. Clearing storage removes this local rollback protection. Receipt links intentionally replay an older prefix without consulting the current lease.
* Select a payment for the full sender, recipient, fee, total debit, transaction ID and proof references. A public receipt does not sign in, open a wallet or submit requests.
* Once a verified account and the native capability are available, choose **Fund a Job** or **Financer un mandat**. Enter the parties, escrow, expiry height and agreed public specification digest. Subsequent actions have their own fields. Review the native terms under details. Changing a field or verified tip invalidates the quote. A negative review requires an explicit choice. Never place secret material in a public term.

## Evidence and repeatability

Run `node --test relay.test.mjs` and `python -m unittest test_room`. With the [journey prerequisites](../inherit/journey/README.md), run `python watch_check.py "$journey_output"` against a fresh private lab output with the first eight certified actions and a still-valid witness checkpoint. This test creates a disposable local wallet. An expired archive still supports receipt replay but cannot supply the fresh wallet step. Never renew old proof times to make the test pass.

[Recorded checks](evidence/watch.json) used the public prefix of the retained 18-block lab before expiry. The loopback test delays discovery, reads three actual certified blocks, injects two-seat status, recovers availability, clears a finalized pending ID, conflicts the index, reloads against a shorter prefix and verifies the payment in a separate French context. It also refuses a missing heartbeat at wallet entry. On this history the root, profile and nine child objects require eleven reads per cold view. No human, physical device, multi-host or sustained hosting result is implied.

The Job form test uses the recorded block-eight payload to check field conversion, debit display, localization and invalidation only. It makes no funded transaction with the new form. Test this exact build with a funded participant before deployment. The separate journey driver uses its own participant bundle.
