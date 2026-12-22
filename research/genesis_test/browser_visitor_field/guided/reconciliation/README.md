## Reproduce the double response loss

From a clean checkout run `bash research/genesis_test/community_reproduction/reproduce.sh`
with the [pinned prerequisites](../../../../../docs/COMMUNITY-TEST-00001-REPRODUCTION.md).
The automated test combines #300 and this wallet with the [#304 stock harness](https://github.com/MontrealAI/CRYPTOGENESIS/commit/3ff26c2a1242f39b647ed22eb8302201b22d2c0f).
It uses a local-only pipe implementation and synthetic preflight. The original
private controller is unnecessary. Four isolated stock #295 processes restore
disposable H2. After each settlement the fixture checks four SQLite tips,
native block bytes, empty queues and persisted witness digests. The launcher
uses no operational inputs. The standalone browser smoke command below
uses the in-process fixture and does not establish this four-process result.

The last HTTPS case drops both replies after gateway acceptance. It closes
the browser tab after each loss, restores the same French wallet locally and
verifies the payment again in a clean English profile using the saved ID.
The gateway counts every grant and payment POST, including rejected duplicates.

The saved registration request digest covers the body and possession proof.
The browser recomputes it from the certified H3 transaction before clearing
the confirmation message. The sponsor-signed native transaction has a
separate ID. A forged status or a different saved request cannot authorize
a payment. The harness checks the native ID against the H3 seal, then verifies
the H4 payment, amount, fee, certificate and supply. These are disposable
results only. The earlier private claim remains subject to read-only reconciliation.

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

## Correctness follow-up for the field admission-without-finality case

The latest field observation is recorded in [#188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7925008841).
A request accepted by the gateway, a sponsor signature, or an admission claim
does not establish settlement. This derivative leaves the earlier field source
and its manifest immutable.

This variant journals the canonical grant request ID locally before sending a
single POST. A gateway acknowledgment means “received,” not “funded.” A
read-only recheck of the exact ID does not repeat the POST. A displayed native
balance is independently replayed by the existing reader against the same
pinned chain and current witness proof. An already-open expired page disables
the controls; reopening through a valid link on the same origin restores the
hold via wallet recovery. The origin-local record contains an ID, not a
recovery code; clearing storage or changing origins loses this reference, so
neither operation is a safe way to retry an uncertain request. A valid follow-up
cannot make an already closed gateway reachable. The browser code never stores
the recovery code remotely; keep it in your own password manager or offline.

The disposable Chromium regression drops the real grant HTTP acknowledgment,
reports an artificial operator “Finalized” before native settlement, verifies the
client remains unconfirmed, exercises closed-page UI and then recovers on the
same origin without a second POST. Next it permits the fixture to certify the
one grant, drops the payment acknowledgment, and independently verifies the
single payment by exact ID at disposable Block 4. No field authority, production
state change, ledger key, or AWS access is used by this fixture.
