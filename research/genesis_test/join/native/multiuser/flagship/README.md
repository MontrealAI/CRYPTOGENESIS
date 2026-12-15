# JOIN-1 · Browser continuity laboratory

**HOLD · Private, valueless TEST.** No public enrollment, persistent chain or recovery authority. All roles in this directory are run by one controller. Keep the original hosted histories separate. Never serve the laboratory build to the public. It includes disposable test roles.

**En attente · Essai privé sans valeur.** Aucun accès public. Les portefeuilles, les soldes et les autorités de cet essai sont temporaires. Ne communiquez jamais votre code ni votre phrase secrète.

[Public read-only replay](../archive/README.md) · [Capability matrix and custody gaps](CAPABILITIES.md) · [Exact inputs](evidence/continuity.json) · [Native comparison](evidence/comparison.json)

The browser app digest is `2021240a05751c0f98cc30368e8f445676c28fe2df09d80118e6a472ed4cecab`. Historical genesis SHA-256 is `004a42552263c899f3286ae681c135431602a3cf68a64cf3d38b0f9c369b341a`. No validator journal, wallet file, passphrase or invitation belongs in the evidence directory.

### What happened

- One controller ran disposable validators and distinct English and French browser contexts. Chromium found no direct candidates, so wallet submissions used the relay. The system launcher lacked its binary. The successful run used Chromium 158.0.8127.0.
- Two grants of 100. The second remained pending through the payment of 7 at height 3. After a payment of 5 at height 5, a fresh context opened an encrypted backup, matched the address, balance 70 and nonce 2, and verified the second receipt. A payment of 1 at height 6 left 60 and nonce 3. The first participant page was closed. The original validator host stayed up.
- Compute activated at 7. The restored wallet funded a 40 TEST Job at 8. The worker submitted an account reconciliation. Validator replacement, Commerce activation with journal reopen, review and sponsor acceptance followed. Two seats alone produced no seal in the sampled pause. Settlement at 14 credited 37 net. A further replacement at 15 and a payment at 16 preceded the second Job.
- The second visitor reused the verifier on 16 blocks. Both reports were computed before funding. This exercised submission and settlement, without measuring benefits or testing incentives. The reviewer checked the commitments, the restored sponsor accepted, and the second worker settled at 21. Net credit 2. The two reports cover 64 and 88 TEST in fees respectively. These are historical totals, not prices.
- Deployment, invocation and payment at 22–24. The native reference reconciled 10,000 including escrow at every height and 178 fees overall. Guest balances ended at 3 and 104. Both fresh repeat settlement attempts failed. A new browser replay matched 19 additional comparisons against Wasmtime 51.0.0. An additional native-valid i64.clz program still halted the browser. Job controls accept structured native terms with preview and separate confirmation. No public admission.
- After shutdown a separate local Helia store reread 14,555,440 bytes. Three fresh contexts recovered the payment at block 5 and both Job receipts by CID without a live wallet or relay. No off-host IPFS, signer recovery or independent operator evidence. Preserve the [earlier failures](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7752507211).

### Recheck the archived history

Use the environment below. Start with the existing certified history, never a fresh scenario. From this directory run

```sh
export PYTHONPATH="$PWD/../../run-ref:$PWD/../../web:$PWD/.."
export CHROMIUM=/absolute/path/to/chromium
python -B evidence.py restore evidence /tmp/join-auditor
python -B audit.py /tmp/join-auditor
python - <<'PY'
import json
a=json.load(open('evidence/comparison.json'))
b=json.load(open('/tmp/join-auditor/comparison.json'))
for key in ('chain','genesis','head','pin','tip','state','height','steps','escrowHeights',
            'settled','payments','fees','votes','queries','results','gap','refusedLocally',
            'replayDigest','originalBuild','replayBuild'):
    if a[key]!=b[key]: raise ValueError(key)
print("Replay matched")
PY
```

The restored JSON has different field ordering and a different outer hash. Parsed equality and the full comparison matched, except for historySHA256. The exact raw pack SHA-256 is `0d103f691c0b0b4a3c133f61b4a1fd0548438ee11040dff97f711f78d271a7c0`. It includes all 24 roots and 97 unique raw blocks. Authenticate the source commit separately.

### Cold readback

Use Node 24 and a separate tools folder containing the supplied retain.mjs with Helia 7.2.1, blockstore-fs 4.0.1, datastore-fs 12.0.1 and multiformats available. The bare checkout lacks these packages. Set RETAIN to the absolute path of that copy. The last step runs from a second terminal with PORT set to the printed loopback port. Stop the reader when done.

```sh
python -m zipfile -e evidence/blocks.zip /tmp/join-raw
roots=$(python -c 'import json; print(*json.load(open("evidence/continuity.json"))["roots"])')
node "$RETAIN" pin /tmp/join-store /tmp/join-raw $roots
node "$RETAIN" check /tmp/join-store $roots
node "$RETAIN" serve /tmp/join-store
# Second terminal
python -B cold.py evidence "$PORT"
```

### Separate disposable run

Start from the [pinned native build](../../README.md). Reproduce web/core.zip, web/py and web/pq.js as instructed there. The build verifies the exact phone2 base before making an independent copy. Use Python 3.12.16, OpenSSL 3.5, Linux x86-64 with libseccomp, Wasmtime 51.0.0 installed in the virtual environment (also importable under Python -I), aiohttp 3.14.5, Playwright 1.62 and a local Chromium binary. Select an empty destination outside the checkout. No keys or backups belong in the output directory.

```sh
# From this directory with the virtual environment active
export PYTHONPATH="$PWD/../../run-ref:$PWD/../../web:$PWD/.."
export CHROMIUM=/absolute/path/to/chromium
python scenario.py /tmp/join-full
python audit.py /tmp/join-full
```

The shorter trial.py runs a separate eleven-block control. Use the existing ../candidate/offline.py verify on its trial.json. The legacy verifier labels its output native_only because it is a native reader. The generating process here is Chromium.

## Runtime boundary

strict.py is an experimental browser port applied to the digest-checked, unpacked worker copy. It changes engine construction and replaces the strict Linux process request with a local, import-free WebAssembly instance. It retains native proposal, fee, authorization, installation, execution effect checks, accounting, certification and replay. The source archive itself is unchanged. This is a different implementation and a **partial** one. It does not provide a general Wasmtime engine or Linux isolation inside a browser.

Only a single exact binary layout with five i64 parameters, two aliases for the same function, no imports and a bounded expression is admitted locally. The decoder restricts loads to local parameters and single-byte signed constants. It allows add, subtract, multiply and three bitwise operations. The entry fuel and return debit are experimental for this straight-line case. Only the tested vectors have evidence. Programs outside the decoder stop execution with WorkerUnavailable, including otherwise valid contracts. Unavailable workers must abstain. Never convert this into a charge, invalid block vote, successful no-op or contract revert. This gap alone precludes community admission.

The read-only developer call is preview(action, terms) on an initialized wallet worker. For example, pass job_commission and complete native terms. The return value contains the exact intent and simulated receipt for the verified head. Use a separate disposable reader for negative cases. The laboratory sponsor signs its own contract calls. Validator, governor and witness credentials are never needed to verify historical data.

## Direct and fallback transport

Using the authenticated pack, extract raw blocks into a fresh directory under a subfolder called blocks. Copy only the anchor from evidence/continuity.json into anchor.json beside that subfolder. The test uses two WebKit contexts, loopback signaling and loopback STUN.

```sh
mkdir /tmp/join-path
python -m zipfile -e evidence/blocks.zip /tmp/join-path/blocks
python -c 'import json; print(json.dumps(json.load(open("evidence/continuity.json"))["anchor"]))' > /tmp/join-path/anchor.json
WEBKIT=1 python -B direct.py /tmp/join-path
```

Observed WebKit direct bootstrap traffic was 604,080 bytes with raw HTTP disabled. After closing the peer the fallback fetched 604,080 bytes over HTTP. Both verified the same first tip. Only the bootstrap proof used this path. The full Chromium campaign used relayed submissions. Neither test qualifies an independent Internet link.

The [separate registry laboratory](../inherit/README.md) demonstrates an additional storage change using different genesis options. The history here never exercised that change. Keep both archives distinct.
