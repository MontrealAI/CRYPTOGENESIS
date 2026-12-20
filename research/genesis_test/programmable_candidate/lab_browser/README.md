# Two-module browser experiment (not shipped)
This reproducibility probe runs local Pyodide and the browser's WebAssembly
implementation, reusing the original v3.3.3 certification and state machinery.
It is not Wasmtime, a full native-compatible browser engine, a release build,
a payment submission path, or approval to deliver this experiment to users.
No code here is copied by the publisher. Production remains on HOLD.

Only two independently hashed, exact fixture modules are accepted. The reference
asset contract uses the original state read/write, event, owner and account
callbacks. Every other module, even if valid WebAssembly, is refused before
replay. The experiment covers a subset of Wasmtime 51 execution and metering on
these two inputs and the exact supplied history. A locally observed success cannot
justify accepting arbitrary valid native modules or full behavior for the two
modules across all circumstances. No isolated v3/v4 profiles, capability
rollover, full fee/energy parity, reentrancy, or Safari are qualified here.

Inputs, supplied locally: the pinned public runtime staging directory containing
`py/`, `pq.js`, `core.zip`, `port.py` and `field.py`, plus the separate
disposable ten-block mixed history. This PR does not publish the signed fixture.
Before running, verify all staging assets against the corresponding authenticated
release inventory. Scripts additionally verify the fixture and Python source bytes.
Do not use a real wallet or signing data.

- Run the exact original Pyodide refusal control:
  `node exact-mixed-worker-replay.cjs /local/fixture.json`
  with the stage directory adjacent to the script.
- Run the experimental Node comparison:
  `SOV_BOUNDED_BROWSER_STAGE=/local/stage node bounded-browser-wasm-experiment.cjs /local/fixture.json`.
- Run the same test in actual Chromium with installed Playwright:
  `SOV_BOUNDED_BROWSER_STAGE=/local/stage node run-local-browser-probe.cjs /local/fixture.json /path/to/chrome-headless-shell`.
  The headless test serves the fixture only on an ephemeral loopback origin,
  blocks external requests, and removes the directory and server at exit.

Expected: height-zero initialization, ten verified blocks, fresh block-ten
transfer of 7 TEST with 2 TEST fee and three validator signatures, and rejection
of an unsupported module before replay. The unmodified package still lacks
Wasmtime. The experimental fee row uses the certified Genesis collector name;
this output correction does not change native state or fees.

For the four-process integration rehearsal, the sibling
`tests/test_programmable_restart.py` can emit a new eleven-block public-proof
fixture to an unused local file. Use its separately measured SHA-256 and set
`SOV_BOUNDED_FIXTURE_SHA256`, `SOV_BOUNDED_FIXTURE_HEIGHT=11` and
`SOV_BOUNDED_FIXTURE_FEE=9` on the Chromium command. The browser worker must
replay the same real native quorums, including the post-restart lifecycles, then
verify the last 7 TEST payment. Module allowlisting does not change between the
experiments. The four processes still share a host and the runner forwards their
frames; there is no independent network transport or production authority.
