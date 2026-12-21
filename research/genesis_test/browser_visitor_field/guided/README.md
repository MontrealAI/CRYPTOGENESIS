# Guided wallet for an explicitly private one-route TEST trial

Source only. This overlay is not a public release, activation, cloud change, or authority to resume a witness window. It does not change native consensus, stock #295 payload/runtime bytes, gateway server behavior, authorizations, the closed #297 preview, or public pages.

Start with the exact reviewed hardened-edge gateway rendering helper (`164cded503a54b4e99c0d0f3a7cc7ff35174d7d863ebc5365c4a1df41ffaa9d8`) and original #299 c9c3f58c frontend modules. Render the standard closed preview from authenticated #295 as documented by #299/#296. Feed the same already reviewed private single-origin profile to the overlay renderer:

```sh
python -B guided_render.py --gateway-source PINNED_GATEWAY_PY --closed CLOSED_OUTPUT \
  --old-modules EXACT_C9_MODULE_DIRECTORY --guided-source ./entrance.mjs \
  --profile EXACT_PRIVATE_PROFILE_JSON --ends-at APPROVED_EXPIRY_EPOCH --out NEW_PRIVATE_BUILD
```

The overlay checks both source file pins, calls the unchanged base renderer, then opts into `guidedWallet:true` in both private profile and local binding. It removes contradictory public-preview copy from only the private output, hides the legacy reader/participation sections while leaving their stock DOM available, recalculates both EN/FR SHA-384 script tags and updates every changed manifest entry. Pin the new printed `buildSha256` with the existing gateway. Use the same authorized expiry epoch as the gateway runtime `expires`; the client timer gives clear feedback without replacing independent network shutdown. An already-loaded guided page explicitly says when the link expired and asks for a fresh link, and proof failures say no grant/payment was requested by Create/Recover. A fully stopped gateway cannot serve an explanatory page to a brand-new browser. Do not replace an old already served output; retain prior evidence and use the authorized private controller's exact file handoff. No runtime file is changed by this command other than the new build output files.

From first entry, **Create wallet** checks the current witnessed native chain and fresh head before generating secret material locally, then directly opens it. The optional recovery backup is concealed until opened and is never submitted. No copy-reentry is required for the current tab. **Recover a wallet** opens a separate full-width local password field and checks current proofs before opening. The current tab retains only a typed-array copy; on navigation away, wallet state and visible backup are cleared and that buffer is zeroed. No automatic grant/payment, no key writes to localStorage, indexedDB, cookies, or local files. Existing public payment IDs/nonce reservations are still stored as in the reviewed build. If the user closes or reloads and did not keep a recovery backup, that new wallet cannot be restored. The UI refuses a stale/unavailable proof rather than making an unverified wallet.

Disposable native regression only, using local Linux Chromium mobile viewport and pinned loopback TLS:

```sh
BASE_SOURCE_DIR=... READER_SITE_DIR=... STOCK=... GRANTS_DIR=... \
  DYNAMIC_MODULE_DIR=... ADAPTER_DIR=... EXACT_FIXTURE=... EDGE_SOURCE_DIR=... \
  bash run_guided_smoke.sh
```

`BASE_SOURCE_DIR` is pinned #297; `READER_SITE_DIR` pinned #292 Community pages; `STOCK` authenticated #295 extracted archive; `GRANTS_DIR` pinned #290; `DYNAMIC_MODULE_DIR` exact original #299 c9c3f58c browser_return; `ADAPTER_DIR` exact #299 browser_visitor_service; `EXACT_FIXTURE` exact #299 browser_visitor_https/fixture.py; `EDGE_SOURCE_DIR` reviewed base gateway. Also requires the same installed Python Playwright/Chromium/OpenSSL as the earlier private edge fixture. Driver checks initially enabled EN/FR Create, unavailability fail-closed, no automatic grant/payment, optional hidden backup, real H3/H4 one-grant/one-payment path, fresh-profile standard manual recovery, a full-width labeled local input, and independent native H4 receipt verification. This is not a replacement for actual physical iPhone Safari/time-window readiness.

## Current clean-checkout regression

Follow the [main runbook](../../../../docs/COMMUNITY-TEST-00001-REPRODUCTION.md). Its single command now stages all inputs above from the authenticated release, pinned #297 fixture and reviewed checkout. The base gateway, browser modules and guided entrance must pass the renderer’s exact digest checks. Do not repin them just to make a test pass.

The guided form shows the approved 7 TEST amount as read-only. Before any signature the test checks that a different amount cannot enter a signing reservation. The disposable driver accepts the locked Chromium binary through `CHROMIUM_EXECUTABLE`. With `GUIDED_LOST_ACK=1`, only the loopback test handler truncates the accepted payment response. The test checks the browser’s request failure and counts the actual POSTs at the server. Each `GUIDED_SEND_LANGUAGE=en` or `fr` run must see one grant and one payment, verify the H4 receipt, close the page and recover the same ID in a fresh profile using the other language. A simulated clock crossing the configured end must disable the controls. No secret, browser profile, raw request, receipt file or private route goes into the report.
