"""JOIN-1 laboratory only. Install a partial strict adapter inside Pyodide.
Unsupported programs cause local abstention, never a consensus verdict.
"""
from pathlib import Path
import sys
if sys.platform != 'emscripten':
    raise RuntimeError("Browser worker only")
from js import runStrict
from sovereign_compute import native, isolated_vm as isolation
from cryptogenesis.crypto import _decode_base64

# Keep the original installer, code/epoch checks, fee schedule and effect decoder.
# Adapt the in-memory worker copy only. No Wasmtime shim, no server.
path = Path(native.__file__).with_name("runtime.py")
source = path.read_text()
def edit(old, new):
    global source
    if source.count(old) != 1:
        raise RuntimeError("unexpected runtime revision")
    source = source.replace(old, new)

edit('import wasmtime\nfrom wasmtime import _ffi', 'from .isolated_vm import WorkerUnavailable')
edit('self.engine = _engine(native, isolated, fixed_memory)',
     'if not native or isolated or fixed_memory: raise WorkerUnavailable("Unsupported engine")')
edit("        try:\n            (validate or self._code)(payload['module'])\n"
     "        except wasmtime.WasmtimeError as error:\n"
     "            raise ValueError('module rejected by the pinned execution profile') from error",
     "        if validate is None: raise WorkerUnavailable('Strict validation required')\n"
     "        validate(payload['module'])")
for method in ('def _code(self, raw):', 'readonly=False, pay=None, call_allowed=None, engine_for=None):'):
    edit(method, method + '\n        raise WorkerUnavailable("Requires strict isolation")')
path.write_text(source)

# Single, import-free (i64 x 5) -> i64 function exported twice. Recognize the
# complete binary, including canonical section sizes. No memory, loops, calls,
# start, custom sections, side effects, or variable work. All other shapes stop.
HEADER = bytes.fromhex("0061736d01000000010a0160057e7e7e7e7e017e030201000713020765786563757465000005717565727900000a")
def expression(raw):
    code = _decode_base64(raw, native.MAX_CODE)
    if not code.startswith(HEADER[:8]) or code == HEADER[:8]:
        raise ledger.LedgerError("module rejected by the isolated Compute profile")
    if not code.startswith(HEADER):
        raise isolation.WorkerUnavailable("Outside straight-line strict subset")
    suffix = code[len(HEADER):]
    ops = suffix[4:-1]
    n = len(ops)
    if n > 120 or suffix != bytes((n+4,1,n+2,0)) + ops + b'\x0b':
        raise isolation.WorkerUnavailable("Unrecognized function encoding")
    index = count = depth = 0
    while index < n:
        op = ops[index]
        index += 1
        if op == 0x20 and index < n and ops[index] < 5:
            depth += 1
            index += 1
        elif op == 0x42 and index < n and ops[index] < 128:
            depth += 1
            index += 1
        elif op in (0x7c,0x7d,0x7e,0x83,0x84,0x85) and depth >= 2:
            depth -= 1
        else:
            raise isolation.WorkerUnavailable("Unqualified Wasm instruction or operand")
        count += 1
    if depth != 1:
        raise isolation.WorkerUnavailable("Unqualified stack")
    return count + 1

def strict_request(encoded, *, memory_profile=None):
    r = loads(encoded)
    if not r.get("strict") or memory_profile or r.get("wasm_memory"):
        raise isolation.WorkerUnavailable("Only strict word storage available")
    if r["kind"] == "validate":
        try:
            expression(r["module"])
        except ValueError:
            return {"status": "invalid"}
        return {"status": "accepted"}
    if r["kind"] != "execute" or r["dependencies"]:
        raise isolation.WorkerUnavailable("No linked modules")
    key = str(r["identity"])
    contract = loads(r["contracts"][key])
    cost = expression(contract["module"])
    # Wasmtime 51 checks entry fuel and saturates the debit of a straight
    # line at return. No second basic block is admitted by this decoder.
    if r["fuel"] < 2:
        return {"status":"reverted"}
    args = [r["caller"],r["operation"],*r["args"]]
    result = int(runStrict(contract["module"], r["readonly"], json.dumps(list(map(str,args)))))
    if result < -(2**63-1) or (result < 0 and not r["readonly"]):
        return {"status":"reverted"}
    return dict(status="committed", result=result, fuel=min(cost,r["fuel"]), payments=[], events=[],
                words={key:canonical(contract["words"]).decode("ascii")})

isolation._request = strict_request
