"""Entrypoint. Load trusted dependencies before locking down system calls."""

from ctypes import CDLL, POINTER, Structure, c_char_p, c_int, c_uint, c_uint32, c_uint64, c_ulong, c_void_p
import os
from pathlib import Path
from resource import RLIMIT_AS, RLIMIT_CORE, RLIMIT_CPU, RLIMIT_FSIZE, setrlimit
import socket
import sys

if __package__ is None or __package__ == "":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cryptogenesis.codec import MAX_BYTES, canonical, loads
from cryptogenesis.crypto import _decode_base64
from cryptogenesis.ledger import LedgerError, _integer
from sovereign_compute import wasm_memory
from sovereign_compute.runtime import ExecutionFailure, Executor, MAX_CODE, MAX_EVENTS, wasmtime


# Allow the already initialized interpreter and pinned JIT to operate on inherited
# pipes and memory. File openings, filesystem traversal, spawning and networking
# are outside this list. No descriptors other than standard streams enter.
SYSCALLS = (
    "read", "write", "close", "exit", "exit_group", "brk", "mmap", "mprotect", "munmap",
    "madvise", "mremap", "rt_sigaction", "rt_sigprocmask", "rt_sigreturn", "sigaltstack", "futex",
    "clock_gettime", "sched_yield", "getpid", "gettid", "getrandom",
)
ADDRESS_SPACE = 512 * 1024 * 1024
FILTER_ATTRIBUTE_THREAD_SYNC = 4
COMPARE_EQUAL = 4
PRIVATE_SYNC_CORE_COMMANDS = (32, 64)


class SyscallArgument(Structure):
    _fields_ = (("index", c_uint), ("operator", c_uint), ("value", c_uint64), ("mask_value", c_uint64))


def sandbox():
    libc = CDLL(None)
    libc.prctl.argtypes = [c_int, c_ulong, c_ulong, c_ulong, c_ulong]
    if libc.prctl(38, 1, 0, 0, 0) != 0:
        raise RuntimeError("kernel refused no-new-privileges")
    sec = CDLL("libseccomp.so.2")
    sec.seccomp_init.argtypes = [c_uint32]
    sec.seccomp_init.restype = c_void_p
    sec.seccomp_syscall_resolve_name.argtypes = [c_char_p]
    sec.seccomp_rule_add.argtypes = [c_void_p, c_uint32, c_int, c_uint32]
    sec.seccomp_rule_add_array.argtypes = [c_void_p, c_uint32, c_int, c_uint32, POINTER(SyscallArgument)]
    sec.seccomp_attr_set.argtypes = [c_void_p, c_int, c_uint32]
    sec.seccomp_load.argtypes = [c_void_p]
    sec.seccomp_release.argtypes = [c_void_p]
    allow = 0x7FFF0000
    denied = 0x00050001
    ctx = sec.seccomp_init(denied)
    if not ctx:
        raise RuntimeError("could not initialize the syscall filter")
    try:
        if sec.seccomp_attr_set(ctx, FILTER_ATTRIBUTE_THREAD_SYNC, 1) != 0:
            raise RuntimeError("could not synchronize the worker syscall policy")
        for name in SYSCALLS:
            ident = sec.seccomp_syscall_resolve_name(name.encode("ascii"))
            if ident < 0 or sec.seccomp_rule_add(ctx, allow, ident, 0) != 0:
                raise RuntimeError("kernel syscall policy differs from the worker profile")
        if os.uname().machine == "aarch64":
            # Wasmtime's Arm64 JIT synchronizes instruction caches when publishing code.
            # Only the two process-local sync-core operations may run, with zero flags.
            ident = sec.seccomp_syscall_resolve_name(b"membarrier")
            for command in PRIVATE_SYNC_CORE_COMMANDS:
                args = (SyscallArgument * 2)(SyscallArgument(0, COMPARE_EQUAL, command, 0),
                                             SyscallArgument(1, COMPARE_EQUAL, 0, 0))
                if ident < 0 or sec.seccomp_rule_add_array(ctx, allow, ident, len(args), args) != 0:
                    raise RuntimeError("kernel cannot restrict Arm64 instruction synchronization")
        if sec.seccomp_load(ctx) != 0:
            raise RuntimeError("kernel refused the worker syscall filter")
    finally:
        sec.seccomp_release(ctx)


def require_word_storage(module):
    """The strict guest has neither linear memory nor dynamic tables."""
    if not module.startswith(b"\x00asm\x01\x00\x00\x00"):
        raise ValueError("expected a core Wasm module")
    offset = 8
    while offset < len(module):
        section = module[offset]
        offset += 1
        if section in (4, 5):
            raise ValueError("strict Compute uses bounded host words and direct calls")
        size = 0
        for shift in range(0, 35, 7):
            if offset >= len(module):
                raise ValueError("truncated Wasm section size")
            byte = module[offset]
            offset += 1
            size |= (byte & 127) << shift
            if byte < 128:
                break
        if byte >= 128 or size > len(module) - offset:
            raise ValueError("invalid Wasm section size")
        offset += size


def check_storage(executor, module, strict):
    if executor.fixed_memory:
        if not strict:
            raise ValueError("fixed memory requires strict isolated execution")
        wasm_memory.check_declarations(module)
    elif strict:
        require_word_storage(module)


def compile_module(executor, raw, strict):
    try:
        module = _decode_base64(raw, MAX_CODE)
        check_storage(executor, module, strict)
        wasmtime.Module.validate(executor.engine, module)
    except (wasmtime.WasmtimeError, ValueError):
        return {"status": "invalid"}
    try:
        executor._code(raw)
    except ValueError:
        return {"status": "invalid"}
    return {"status": "accepted"}


def _denial(operation):
    try:
        operation()
    except PermissionError:
        return "denied"
    return "allowed"


def run_guest(executor, request, *, baseline=None):
    if request["kind"] == "probe":
        return {"filesystem": _denial(lambda: os.open("/dev/null", os.O_RDONLY)),
                "network": _denial(socket.socket)}
    if request["kind"] == "validate":
        return compile_module(executor, request["module"], request["strict"])
    if request["kind"] != "execute":
        raise ValueError("unknown sandbox request")
    contracts = {key: loads(raw) for key, raw in request["contracts"].items()}

    def engine_for(identity):
        contract = contracts[str(identity)]
        if "runtime" not in contract:
            return baseline or executor
        if contract["runtime"] != wasm_memory.COMPONENT or not executor.fixed_memory:
            raise ValueError("contract runtime differs from the isolated worker")
        return executor

    for key, contract in contracts.items():
        selected = engine_for(key)
        check_storage(selected, _decode_base64(contract["module"], MAX_CODE), request["strict"])
        selected._code(contract["module"])
    payable = request["payable"]
    state = {"contracts": contracts, "account_count": len(payable)}
    deps = set(request["dependencies"])
    payments, events = [], []

    def pay(source, target, amount):
        vault = contracts[str(source)]
        _integer(amount, 1, vault["balance"], "isolated transfer")
        if (not 1 <= target <= len(payable) or payable[target - 1] != "1" or len(payments) == MAX_EVENTS):
            raise LedgerError("isolated transfer declined")
        vault["balance"] -= amount
        payments.append([source, target, amount])

    def allow(other):
        if str(other) not in deps:
            raise LedgerError("nested call requires a signed dependency pin")

    try:
        engine = engine_for(request["identity"])
        value, spent = engine._execute(
            state, request["identity"], request["caller"], request["operation"], tuple(request["args"]),
            request["fuel"], events, readonly=request["readonly"], pay=pay, call_allowed=allow, engine_for=engine_for)
    except ExecutionFailure:
        return {"status": "reverted"}
    if value < 0 and not request["readonly"]:
        return {"status": "reverted"}
    words = {key: canonical(contract["words"]).decode("ascii") for key, contract in contracts.items()}
    return {"status": "committed", "words": words, "payments": payments, "events": events, "result": value, "fuel": spent}


def main():
    setrlimit(RLIMIT_CORE, (0, 0))
    setrlimit(RLIMIT_AS, (ADDRESS_SPACE, ADDRESS_SPACE))
    setrlimit(RLIMIT_CPU, (8, 8))
    setrlimit(RLIMIT_FSIZE, (MAX_BYTES, MAX_BYTES))
    fixed = sys.argv[1:] == ["--" + wasm_memory.PROFILE]
    executor = Executor(native=True, isolated=True, fixed_memory=fixed)
    baseline = Executor(native=True, isolated=True) if fixed else None
    sandbox()
    chunks, remaining = [], MAX_BYTES + 1
    while remaining > 0:
        chunk = os.read(0, min(65536, remaining))
        if not chunk:
            break
        chunks.append(chunk)
        remaining -= len(chunk)
    request = loads(b"".join(chunks))
    if (request.get("wasm_memory") == wasm_memory.PROFILE) != fixed:
        raise ValueError("worker profile differs from the requested execution mode")
    value = run_guest(executor, request, baseline=baseline)
    content = memoryview(canonical(value))
    while content:
        content = content[os.write(1, content):]


if __name__ == "__main__":
    main()
