# Programmable Community TEST candidate (review only)

This draft adds explicit opt-in and shared Genesis validation on open/restore, an
offline pinned Wasmtime companion, and native contract/asset qualification.
It does not authorize initialization or provide an authenticated operational release.
The original v3.3.3 checkout and existing published TEST archive stay unchanged.

- Begin from original `f1451c5747db481977bc0b1bf2aac89130108ad7` and the original TEST
  archive (publisher commit `f7cd5edd2b927041df41a9d539f809f12424e3ea`,
  attestation 83987794). Verify the downloaded bytes and its manifest first.
- Use the [official versioned wheel](https://pypi.org/project/wasmtime/51.0.0/#files)
  named `wasmtime-51.0.0-py3-none-manylinux1_x86_64.whl`, SHA-256
  `cb4a48bae3de3c0ca99a67e05debbe4bfe48bea7f25ac71ee42fb3fd681ef93c`.
  A public hash pin identifies the selected input; do not present it as publisher
  attestation of the combined candidate. The installer refuses a bad digest and
  does not need network access, pip, or package installation on the host.
- Work in a fresh, private local copy of the exact original archive. Stage the
  approved wheel in the derived Python's `lib/python3.12/site-packages`; the native
  isolated worker starts a new `-I` interpreter and will not inherit an in-process
  import path. Never write into the verified original extraction. The included
  qualification launcher uses `-ISB` and explicitly adds the same fresh,
  validated dependency location for the parent.
- On the copied build, invoke `wasmtime_companion.py` with the pinned wheel
  path and fresh site directory. Optional original source and test module names
  run offline qualification under the same pinned interpreter with separately
  verified native helper libraries. Reuse the two additional TEST files
  explicitly; they do not replace any of the original 770 modules. The certified
  native path still needs an original Compute profile before it can admit intents.

Local evidence: the exact isolated interpreter loaded pinned Wasmtime 51.0.0.
Twenty original plus adapter test cases passed with the derived package and the
original isolated-worker policy intact. The native fixture signed and certified
a deploy/call and fungible/unique asset creation and transfer and independently
replayed the result. This is not a commissioned four-host network or a Safari test.

Still required: verify assembled validator+transport and custody controls,
qualify full persisted restart and same-chain settlement, qualify the exact
browser verifier across mixed Compute history, rebuild reproducibly with new exact
pins and trusted attestation, and obtain private activation/Genesis approval.
The existing publisher archive/recipe hash checks intentionally do not authorize
these changed bytes. Never run the full field exercise from this draft.

The local candidate transform regenerated the outer/inner manifests and passed
the installed `-ISB` verifier on 1,491 inventoried files, with 770 original modules
unchanged and authority/activation false. The disposable pending fixture admits
a native Compute intent, refuses a conflicting retry and reopens the exact
pending bytes; it does not certify a block or establish a peer connection.
The build-stage opt-in uses `SOVEREIGN_TEST_WASMTIME_WHEEL` pointing to the pinned
offline input. Do not opt in until a new candidate-specific qualification and
publisher track is authorized and passes. Old publisher pins must stay unchanged.

The untouched published browser bundle returned Unverified for both replay and
receipt on a public-only fixture with nine certified Compute/asset blocks and a
subsequent certified 7 TEST payment. It reported the missing Wasmtime
dependency under its embedded Pyodide engine on Node, **not a Safari result**.
The Linux wheel is not a browser engine. A prior stock-worker refusal is expected
when running the retained regression against this exact fixture and original
unmodified verifier:

```sh
node research/genesis_test/programmable_candidate/tests/mixed-browser-hold.cjs \
  /path/to/verified/browser-mixed-test.json /path/to/verified/original/candidate/web
```

Do not substitute witness-only inclusion or a gateway response for the
promised native verifier. A subsequent browser integration must qualify a fresh
payment whose verified history includes Compute/asset blocks.
