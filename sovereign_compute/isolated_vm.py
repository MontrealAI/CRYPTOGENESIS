"""Linux process boundary and local result reuse for isolated Compute."""

from collections import OrderedDict
from functools import lru_cache
from pathlib import Path
from subprocess import DEVNULL, TimeoutExpired, run
import sys
from tempfile import TemporaryFile
from threading import Lock

from cryptogenesis.codec import MAX_BYTES, MAX_INT, canonical, loads
from cryptogenesis.ledger import LedgerError, _integer, _object
from . import wasm_memory


class WorkerUnavailable(RuntimeError):
    """An operator must abstain or stop when local isolation cannot complete."""


class _EffectMemo:
    """Reuse checked immutable effects for byte-identical requests in this process."""

    def __init__(self, limit=4 * MAX_BYTES, entries=128):
        self.limit = limit
        self.entries = entries
        self.results = OrderedDict()
        self.size = 0
        self.lock = Lock()

    def get(self, request):
        with self.lock:
            result = self.results.get(request)
            if result is not None:
                self.results.move_to_end(request)
            return result

    def record(self, request, result):
        size = len(request) + len(result)
        if size > self.limit:
            return
        with self.lock:
            present = self.results.get(request)
            if present is not None:
                if present != result:
                    raise WorkerUnavailable("isolated Compute returned conflicting effects for one exact request")
                self.results.move_to_end(request)
                return
            while self.size + size > self.limit or len(self.results) >= self.entries:
                key, value = self.results.popitem(last=False)
                self.size -= len(key) + len(value)
            self.results[request] = result
            self.size += size


_EFFECTS = _EffectMemo()


def _request(encoded, *, memory_profile=None):
    if sys.platform != "linux":
        raise WorkerUnavailable("isolated Compute requires a Linux worker")
    entry = Path(__file__).with_name("vm_worker.py")
    try:
        with TemporaryFile() as output:
            command = [sys.executable, "-I", "-B", str(entry)]
            if memory_profile is not None:
                if memory_profile != wasm_memory.PROFILE:
                    raise LedgerError("unknown isolated Wasm memory policy")
                command.append("--" + memory_profile)
            completed = run(command, input=encoded, stdout=output,
                            stderr=DEVNULL, close_fds=True, env={"LANG": "C"}, timeout=12)
            output.seek(0)
            response = output.read(MAX_BYTES + 1)
    except (OSError, TimeoutExpired) as error:
        raise WorkerUnavailable("isolated Compute worker unavailable") from error
    if completed.returncode != 0:
        raise WorkerUnavailable(f"isolated Compute worker exited with status {completed.returncode}")
    if len(response) > MAX_BYTES:
        raise WorkerUnavailable("isolated Compute worker exceeded its output limit")
    try:
        result = loads(response)
        return _object(result, label="isolated Compute result")
    except ValueError as error:
        raise WorkerUnavailable("isolated Compute worker returned malformed data") from error


@lru_cache(maxsize=32)
def validate(raw, *, strict=False, memory_profile=None):
    if type(raw) is not str:
        raise LedgerError("expected encoded contract module")
    request = {"kind": "validate", "module": raw, "strict": strict}
    if memory_profile is not None:
        request["wasm_memory"] = memory_profile
    result = _request(canonical(request), memory_profile=memory_profile)
    if result == {"status": "invalid"}:
        raise LedgerError("module rejected by the isolated Compute profile")
    if result != {"status": "accepted"}:
        raise WorkerUnavailable("unexpected isolated validation result")


def probe():
    result = _request(canonical({"kind": "probe"}))
    if result != {"filesystem": "denied", "network": "denied"}:
        raise WorkerUnavailable("isolated Compute policy did not deny host resources")
    return result


def execute(contracts, identity, caller, operation, args, fuel, payable, dependencies,
            *, readonly=False, strict=False, memory_profile=None):
    from .runtime import ExecutionFailure, MAX_EVENTS, MAX_WORDS

    selected = {str(identity), *dependencies}
    inputs = {key: canonical(contracts[key]).decode("ascii") for key in sorted(selected)}
    request = canonical({"kind": "execute", "contracts": inputs, "identity": identity, "caller": caller,
                         "operation": operation, "args": list(args), "fuel": fuel, "payable": payable,
                         "dependencies": sorted(dependencies), "readonly": readonly, "strict": strict,
                         **({"wasm_memory": memory_profile} if memory_profile is not None else {})})
    cached = _EFFECTS.get(request)
    result = _request(request, memory_profile=memory_profile) if cached is None else loads(cached)
    if result == {"status": "reverted"}:
        raise ExecutionFailure("isolated Compute guest reverted")
    try:
        _object(result, {"status", "words", "payments", "events", "result", "fuel"}, "isolated invocation")
        if result["status"] != "committed":
            raise LedgerError("unexpected invocation status")
        encoded = canonical(result) if cached is None else cached
        words = _object(result["words"], selected, "isolated storage references")
        for key, raw in words.items():
            record = _object(loads(raw), label="isolated storage record")
            if len(record) > MAX_WORDS:
                raise LedgerError("isolated storage exceeds the guest limit")
            for cell, content in record.items():
                if len(cell) > 19 or not cell.isdecimal() or str(int(cell)) != cell:
                    raise LedgerError("invalid isolated storage key")
                _integer(int(cell), label="isolated word key")
                if not _integer(content, -MAX_INT, label="isolated storage word"):
                    raise LedgerError("isolated result contains a zero storage word")
            words[key] = record
        payments, events = result["payments"], result["events"]
        if type(payments) is not list or len(payments) > MAX_EVENTS or type(events) is not list or len(events) > MAX_EVENTS:
            raise LedgerError("isolated result exceeds its effects budget")
        for payment in payments:
            if type(payment) is not list or len(payment) != 3:
                raise LedgerError("malformed isolated payment")
            source, target, volume = payment
            if str(_integer(source, 1, label="contract payer")) not in selected:
                raise LedgerError("isolated payment uses an unpinned contract")
            _integer(target, 1, len(payable), "isolated payee")
            _integer(volume, 1, label="isolated payment")
        for event in events:
            _object(event, {"contract", "kind", "values"}, "isolated event")
            if str(_integer(event["contract"], 1, label="event contract")) not in selected:
                raise LedgerError("isolated event uses an unpinned contract")
            _integer(event["kind"], -MAX_INT, label="isolated event kind")
            if type(event["values"]) is not list or len(event["values"]) != 2:
                raise LedgerError("malformed isolated event values")
            for value in event["values"]:
                _integer(value, -MAX_INT, label="isolated event value")
        if readonly and (events or payments or any(words[key] != contracts[key]["words"] for key in words)):
            raise LedgerError("isolated query reported effects")
        _integer(result["result"], -MAX_INT if readonly else 0, label="isolated return value")
        _integer(result["fuel"], 0, fuel, "isolated fuel")
    except (TypeError, ValueError) as error:
        raise WorkerUnavailable("isolated Compute worker returned invalid effects") from error
    if cached is None:
        _EFFECTS.record(request, encoded)
    return result
