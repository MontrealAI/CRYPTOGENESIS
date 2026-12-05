# Governed AGIJobManager storage pilot

The motion ran on native RC.9 `055de3aea48d240a2f9cda152abfc3b7a31acbed`. The final qualification patch `39e1d7ccc96afe4df954bd6d25744018c6815ae8` has parent `d4607e6c51e2c74d92577aa2175f50a5a402b033`. The application is AGIJobManager v1.20.2 `5d5670df9dbbc79da115e0a44b71989f34df58c1`. Its normalized runtime, compiler settings and unchanged mock token are checked before the small run. The constructor binds the authorized isolated chain, token deployment, governor, retained workload and fresh local test role. All assets are valueless.

Apply the published patch to the [retained research source](https://github.com/MontrealAI/CRYPTOGENESIS/tree/d06f4da7b86c3d790c4906722da629f8c73a7cd5). The original fixture blob is `a0b2d27e266512f7863e384d8934656c4e2c105a`. Keep the installed replay and the fresh RC.9 runtime separate. [Patch](storage-option-final.patch)

## Run the fresh option

Use exact RC.9 in `RUNTIME`, the patched qualification checkout in `RESEARCH`, the released source in `APP`, and the previous frozen compiler inputs and dependencies in `REF`. Use Python 3.12+, OpenSSL 3.5+ with both native PQ providers, the exact RC.9 Prague dependencies and `eth-abi` 5.2.0. `EVIDENCE` must designate a new directory.

```sh
cd "$RUNTIME"
python -B - "$RESEARCH" "$EVIDENCE" "$APP" "$REF" <<'PY'
from pathlib import Path
import runpy
import sys
import qualification
research, out, app, ref = map(Path, sys.argv[1:])
qualification.__path__.append(str(research / 'qualification'))
module = 'qualification.agijobmanager_head_to_head.acceleration.storage_option'
sys.argv = [module, str(out), '--runtime', str(Path.cwd()), '--application', str(app),
            '--compiler', str(ref / 'bin/solc'), '--modules', str(ref / 'deps/node_modules'),
            '--build', str(ref / 'build')]
runpy.run_module(module, run_name='__main__')
PY
```

## Cold verification

Install the authenticated RC.9 wheel in a clean Linux Python environment with the same requirements. Retain the `terminal-pin.json` independently from the evidence directory. Invoke the qualification driver through the installed package, with the research path extending only the qualification modules.

```sh
python -I -B - "$RESEARCH" "$EVIDENCE" "$TERMINAL_PIN" <<'PY'
from pathlib import Path
import runpy
import sys
import qualification
research, evidence, pin = map(Path, sys.argv[1:])
qualification.__path__.append(str(research / 'qualification'))
module = 'qualification.agijobmanager_head_to_head.acceleration.storage_option'
sys.argv = [module, str(evidence), '--verify', str(pin)]
runpy.run_module(module, run_name='__main__')
PY
```

The retained first producer stopped after the signed h40 acceptance because the verifier expected the raw `urn:` string as the NFT URI. The released URI utility recognizes `://` as its scheme marker and prefixes the requested `urn:` string with `ipfs://`. The observed readback uses that exact prefix after a cold recovery of the existing h40 certificates. `native.log` preserves the first failure. `recover_installed.py` performs the corrected recovery without a signer or a second application submission.

## Scope

This is a two-Job local campaign enrolled at fresh genesis. The motion preserves the existing bounds and raises the signed reservation through the existing qualified profile. The application storage role and predecessor checkpoint are requirements for the transition. The result covers the funded transition, one cancellation and one paid acceptance. It does not qualify 1,000 terminal Jobs, independent production operators or the original settlement campaign.
