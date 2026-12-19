# Original-core TEST browser recovery rehearsal
For the retained run use the private archive listed in [#188](https://github.com/MontrealAI/CRYPTOGENESIS/issues/188#issuecomment-7855596142). Verify its SHA-256 before extracting. Copy only candidate/ and proof/ to a temporary copy of this directory outside the repository. Never commit generated output or operator material. Compare the verifier scripts against this source.

Private experimental evidence only. No production authority. This is one Linux host and one disposable network. Two independent Chromium processes use different intercepted origins, not two devices. No request leaves the harness. The caller retains a temporary 32-byte TEST secret in memory across browser closure. No recovery secret, signing keys or service state are required to check the certified public history.

Review the scripts first. Compare the ZIP and proof/pins.json hashes to #188 independently. Use Linux x86-64 with CPython 3.12 and OpenSSL, in the extracted directory. Historical checkpoint verification uses the issuance time.

    PIN=35a3c2040ded167fe053451d116e73ed55be8ac49a4e31cf8a92d82b05491d5b
    python3 -ISB verify.py "$PIN"
    python3 -ISB negatives.py "$PIN"

The separate verifier checks pinned native source and libraries, witness authentication, seals, exact transaction inclusion, receipts and state. It cannot attest the browser or host. The observed browser invocation used the exact #269 service and original Python core, with two changed browser files delivered by the test controller. The staged 29-file #273 inventory does not authorize those changes. No UI, live relay or independent custody claim.

Browser changes: worker.js adds multiuser/src/derive.js to unlock a wallet. field.py adds restore_owner. The reader replays from an independently supplied checkpoint, recreates both keys, requires an exact policy match and checks freshness before assignment. An external operator must authenticate pins. In this trial the controller provides them. The authority handoff is synthetic and does not test backup protection or device transport.

To repeat on a fresh offline Linux TEST workstation use CPython 3.12.16 matching candidate/runtime.json, Playwright 1.62.0, and Chromium 158.0.8127.0 SHA-256 78af8b346e62fd075f14f898754c867a217302095cac0efb5560f9307aff3121. Use encrypted or memory-backed scratch space and disposable identities only. Do not supply any real wallet or Genesis material.

    sha256sum -c inputs.sha256
    python3 -ISB make.py candidate
    sha256sum -c generated.sha256
    python3 -IB trial.py new-evidence 121099f04533e9a85d94d53e8c6f2c4257cddfd2765969e76263be48f21f3b45 /absolute/path/to/chromium candidate

Fresh runs produce different chain and transaction identifiers. Earlier attempts failed on a non-typed WebCrypto input, then no seal in 60 polls with A/B/C at height four. The retained run uses Uint8Array, up to 500 polls and B/C/D at height four. It does not isolate the effect of either timing or voter rotation. No native rules changed.
