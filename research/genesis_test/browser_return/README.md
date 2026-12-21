# Returning browser wallet · disposable TEST only

This is an inactive integration candidate for the public-readiness track. It has no submit endpoint, live profile, invitation URL, operator credentials or production keys. The private pre-signed Safari trial is complete. Never replay it. Never load the existing chain or a real recovery code into this exercise.

## HTTPS regression on the checked-out candidate

Use the [clean-checkout runbook](../../../docs/COMMUNITY-TEST-00001-REPRODUCTION.md) and run `bash research/genesis_test/community_reproduction/reproduce.sh` from its checkout root. Include OpenSSL CLI, NSS certutil (Ubuntu package libnss3-tools), Chromium system libraries, Node 24.24.0, npm registry access and a temporary filesystem that allows executables. Run only on a disposable worker. No real recovery code, sponsor authority, profile, network endpoint or payment file is accepted as input.

The script first verifies #295 and runs the pinned historical simulation. It then stages this checkout separately and installs Chromium and Playwright from the integrity-locked [npm inputs](https/package-lock.json), with install scripts disabled. [run.sh](https/run.sh) generates a short-lived loopback certificate and puts its CA only in temporary NSS databases. [visit.mjs](https/visit.mjs) binds the disposable fixture in memory and updates page integrity. The default output of stage_ui.py stays closed. The test uses one headless desktop Chromium profile and separate tabs on the same HTTPS origin. It exercises real Web Locks, storage, module workers and the stock Pyodide reader. The private fixture publishes raw content-addressed history in memory. There is no independently operated gateway in this test.

Two newly created public policies enter the [native fixture](native_browser.py) through the test driver before either grant. This is the two-slot #290 model. The [separate roster-free work](https://github.com/MontrealAI/CRYPTOGENESIS/pull/299) has its own evidence. Both languages must create and restore a wallet, obtain 100 TEST, review the recipient, amount and fee, then sign in a browser worker. English pays French 7 and French pays English 5. Each pays 9 in fees. Each POST must be included once before the server drops its reply. Close the tab without checking the receipt. Twice reopen and enter the same recovery code. Recall the original ID from the journal even when the nonce advanced. A valid receipt for the wrong sender must not release a payment hold. Require refusal of damaged history, then native verification of that exact ID before the next payment. Expect EN PASS, FR PASS, two payment POSTs, height 5, 89 and 93 in the new wallets and 10,000 TEST conserved.

The first local harness timed out waiting for a browser failure event after the English send. A diagnostic run saw two requests after one browser action and immediate socket destruction. The second failed native admission. The regression now refuses duplicate IDs before native admission, counts every POST and truncates an in-progress response before a complete acknowledgment can arrive. A second POST fails the run. This bounds the tested fault. A total disconnect before headers may trigger transport replay and needs independent deduplication by any future gateway. Never use a timeout to infer the result of a payment. Logs exclude wallet data and raw browser exceptions. Inspect only sanitized stage and count markers. No live signer, storage volume, physical iPhone or public service is exercised.

## What the original simulation does

1. A disposable four-seat native fixture starts at a locally certified first transfer. It uses the original v3.3.3 rules, 3-of-4 finality and 2-of-3 history witnesses. Every role runs under one local test harness.
2. JavaScript generates two independent in-memory recovery codes. The stock PQ provider derives public policies with the [#276 recovery scheme](https://github.com/MontrealAI/CRYPTOGENESIS/blob/b1fe8530f7eef851bd5a357429ed060aa12da6da/research/genesis_test/browser_restore/derive.js). The account name uses the first 40 hex characters of the SHA-256 of its canonical policy. That naming convention is new to this candidate.
3. Each wallet authorizes its own 100 TEST registration. The exact [#290 grant helper](https://github.com/MontrealAI/CRYPTOGENESIS/blob/9ceb8d4d4c9c8399db577b0976deeea9f5ae0bd9/research/genesis_test/trial_grants/trial_grants.py) checks both possession signatures before the disposable sponsor signs. Only the two roster slots are supported. These grants are separate from the private trial.
4. Wallet one sends 7 TEST. The harness re-derives its policy from its recovery code, checks the original receipt, signs a fresh 5 TEST payment with the next nonce, verifies both receipts and replays the five blocks. Expected final amounts are 70 and 112 TEST with 10,000 TEST conserved. Both transfers pay a fee of 9 TEST.
5. The read-only fallback tries a withdrawn or stale first route and accepts both receipts from the second only with matching history, floor and settlement commitments. It rejects a changed floor and incorrect settlement. Other checks cover a wrong recovery code, wrong grant slot, expired checkpoint, wrong chain, changed fee, stale nonce, unaffordable amount, repeated signing and unavailable journal storage.

## Historical simulation only

Use the original [#295 TEST distribution](https://github.com/MontrealAI/CRYPTOGENESIS/releases/tag/community-00001-test-b1fe8530f7ee) on Linux x86-64 with Node.js 24. Use a clean temporary directory outside the repository. Set HERE to this source directory and GRANTS to a separate checkout of the grant helper's directory at commit `9ceb8d4d4c9c8399db577b0976deeea9f5ae0bd9`. Check the distribution provenance before running any code.

```bash
set -euo pipefail
umask 077
repo=MontrealAI/CRYPTOGENESIS
archive=sovereign-validator-TEST.tar.gz
outer=community-00001-TEST.tar
gh release download community-00001-test-b1fe8530f7ee --repo "$repo" --pattern "$archive" --pattern "$outer"
for file in "$archive" "$outer"; do
gh attestation verify "$file" --repo "$repo" \
  --signer-workflow "$repo/.github/workflows/v333-public-input-qualification.yml" \
  --source-digest b1fe8530f7eef851bd5a357429ed060aa12da6da \
  --source-ref refs/heads/test/v333-operational-publisher --deny-self-hosted-runners
done
printf '%s  %s\n' 69f116de1b1074b375feb47b5bb2b069e3a868fdca39e30756b659be6fcaf2ef "$outer" | sha256sum -c -
tar -xOf "$outer" "$archive" | cmp - "$archive"
printf '%s  %s\n' a46cd79931027cbcff6e66806cf6071e1d745dd64dcdc06fb74480bd5df6ec33 "$archive" | sha256sum -c -
printf '%s  %s\n' e5013e7beeaa49094a445b4578f1c47943656e110fdf7f138709978b7719796b "$GRANTS/trial_grants.py" | sha256sum -c -
tar -xzf "$archive" --no-same-owner
STOCK="$PWD/SOVEREIGN-Validator-TEST"
(cd "$STOCK" && env -i PATH=/usr/bin:/bin ./python/bin/python3.12 -ISB verify.py 37f2353edfda06836a31ecbe85010a95e59892dd131a18ef1edb5b5642a15626)
CRYPTOGENESIS_BUNDLED_LIBCRYPTO="$STOCK/candidate/lib/libcrypto.so.3" \
  CRYPTOGENESIS_LIBSODIUM="$STOCK/candidate/lib/libsodium.so.23" \
  LD_LIBRARY_PATH="$STOCK/candidate/lib" PYTHONDONTWRITEBYTECODE=1 \
  PYTHONPATH="$STOCK/candidate/baseline:$GRANTS" \
  "$STOCK/python/bin/python3.12" "$HERE/exercise.py" "$STOCK/candidate/web"
```

## Stage the closed English and French pages

Set SITE to the community directory in checkout `c83f790f75ec4a49a873f7d05bde85db7b5fa376` (#292). Keep the protected published release intact. Use an unused, private output path for this separately measured candidate.

```bash
python3 -ISB "$HERE/stage_ui.py" "$SITE" "$STOCK" "$PWD/closed-preview"
node --check "$PWD/closed-preview/verify.js"
```

The builder checks the original two pages, verifier and 15 browser runtime files against the release pins. It inserts a local module bridge into a separate copy of the reader and recalculates both page integrity attributes. Its only output profile is null. Neither a URL nor a setting can enable transactions. It provides no public opening path. The invitation step remains closed.

The controller exposes wallet code generation, local recovery, grant proof, amount and fee review, nonce reservation, a single submission and read-only receipt verification. The test takes actual grant proofs and signed payments from these UI handlers into the disposable native ledger. In the test a submission callback loses its response after receiving the bytes. The UI keeps the transaction ID, refuses another send and requires a local proof. It never treats a gateway answer as finality. Real operator callbacks, a reviewed build profile and browser isolation must be qualified separately before opening. The transfer hook accepts only the signed wire. The grant hook accepts only a possession proof and its exact body. The two callbacks are absent from staged pages.

## Browser boundary and remaining work

The [#295 assembly](https://github.com/MontrealAI/CRYPTOGENESIS/blob/b1fe8530f7eef851bd5a357429ed060aa12da6da/research/genesis_test/community_software/assemble_community.py) pins the same browser assets used here. The exercise checks the three pins below. It runs the provider in Node and the reader in CPython. The test uses the exact #295 validator archive. A small in-process DOM and worker harness drives the EN/FR controls. The exercise does not run Pyodide, physical Safari, a live gateway or a real browser storage subsystem.

| Asset | SHA-256 |
|---|---|
| pq.js | `be434653832542e15b488c373112c2d26d7c4820a474124ef771e9e8792e738f` |
| port.py | `d74455537cf926dfe975f53113b992e99c90f44ee765529fdc9428d352b21658` |
| worker.js | `279f547a798cff51b9d24e4f8e7c1553e648f82e759ab80f5c1d8631e7721b01` |

The controller uses the [#292 reader](https://github.com/MontrealAI/CRYPTOGENESIS/blob/c83f790f75ec4a49a873f7d05bde85db7b5fa376/community/verify.js) locally for each history and proof. Pass only successful recover results and an independently retained floor to certifiedState. Supply recover and payment to verifyReturn. Never take state, floor, verdicts, runtime paths or trust anchors from a gateway. Recheck the current history and user-reviewed intent before signing. Use inWorker for identification and possession, and signOnce for reviewed payments. Never import the low-level operate function into the UI. The one-operation worker expects runtime/pq.js next to local.mjs and requests the pinned bytes with integrity checking. Keep that worker separate from the immutable read-only verification worker.

The nonce journal stores a hold and then the ID before releasing signed bytes. A blocked or ambiguous write requires operator review. Local Web Locks and storage only cover the same origin and browser profile. Eviction, cross-device coordination and reconciliation after changing the app origin remain unqualified. Test the worker CSP, storage, encrypted backup, restart, sponsor integration, real replacement gateways, both languages and physical Safari separately. The EN/FR interface covers six steps. No public deployment, live registration, automatic submission or invitation is enabled.

**FR** — Essai local avec des comptes jetables et des TEST sans valeur monétaire. Les deux reçus sont vérifiés sur le même historique. Le remplacement de passerelle est simulé. L’ouverture publique et l’essai privé sur iPhone restent distincts. Ne saisissez aucun code de récupération réel.
