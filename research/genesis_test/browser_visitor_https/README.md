# Real Chromium qualification for the bilingual disposable TEST wallet

Run on Linux x86-64 with Bash, Playwright installed in the system `python`, Chrome or Chromium (`CHROMIUM_EXECUTABLE` override), and OpenSSL. The runner stages only loopback HTTPS and generates a fresh test certificate whose public-key hash is pinned for that Chromium process. No system trust, live credentials, Internet listeners or operational chain state are used. The scratch directory, including the temporary browser certificate and journals, is removed.

Resolve these absolute-path environment variables from authenticated source and release materials:

- `BASE_SOURCE_DIR`: #297 checkout at `92a843838ae37264a742b490461d5cfd46fef15e`.
- `READER_SITE_DIR`: `community/` from #292 at `c83f790f75ec4a49a873f7d05bde85db7b5fa376`.
- `STOCK`: extracted inner #295 archive (SHA-256 `a46cd79931027cbcff6e66806cf6071e1d745dd64dcdc06fb74480bd5df6ec33`), authenticated using #296.
- `GRANTS_DIR`: source directory containing `trial_grants.py` at #290 commit `9ceb8d4d4c9c8399db577b0976deeea9f5ae0bd9`.

Run `bash run.sh baseline`. It verifies that the exact closed preview renders in both languages and disables wallet actions. An isolated armed copy then loads the immutable Pyodide worker, native history, actual browser module Workers, Web Locks and localStorage. The fixture enrolls two disposable public policies out of band for #290; the original closed package cannot serve arbitrary arrivals.

Two clean Chromium profiles use EN/FR pages to create and open unique wallets, submit possession proofs and receive 100 valueless TEST each. One pays 7 TEST plus 9 TEST fee using browser-local signing without a pre-signed file. The fixture commits natively, deliberately drops the acknowledgement, then withdraws the original read path while retaining a second NODE read path. The wallet independently verifies the same receipt after reopening at the same origin and in a clean French context at a different app origin using the non-secret transaction ID. The old ID was not restored automatically; manual copied-ID recovery worked. Stock native replay verifies exact transaction ID, four heights, one submitted payment, 3-of-4 finality, 2-of-3 history witnesses, and 10,000 TEST conserved.

To also test the separate unrostered dynamic candidate, set `DYNAMIC_MODULE_DIR` to the tested visitor `entrance.mjs`, `wallet.mjs` and `journey.mjs`, and `ADAPTER_DIR` to the tested `adapter.py` directory. Run `bash run.sh dynamic`. The fixture starts from a certified disposable Block 2, keeps the native reader's Block 1 anchor, and applies the wallet's separate Block 2 floor. Three fresh wallets use the journaled disposable sponsor without being listed in a roster. The authorized disposable budget is not a proposed public policy.

Set `TEST_SEND_LANGUAGE=fr` for a separate run of French submission and English clean-origin verification. Each run starts a new disposable fixture, with one payment only.

Desktop Chromium loopback results do not establish physical iPhone Safari, live sponsor authority or external public operation. Never publish generated certificates' private keys, signed raw payment files, journals or recovery codes.

For a separate French-outbound run, set `TEST_SEND_LANGUAGE=fr` before invoking
`bash run.sh dynamic`. The two directions are separate disposable chains; each
must record exactly three grants and **one** settlement. The default uses an
English sender and a clean French receipt-recovery browser; the reverse run
uses a French sender and a clean English receipt-recovery browser.

On the updated visitor candidate a same-origin reopen can recall the last
transaction ID for local verification. A clean browser or different origin
uses the saved non-secret transaction ID; this is not a shared session or a
server-stored wallet recovery feature. An ID alone is never proof of finality.
