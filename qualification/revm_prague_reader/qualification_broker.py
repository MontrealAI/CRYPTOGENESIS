"""Use a pinned REVM worker in an isolated native ledger qualification process."""

from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from subprocess import Popen, check_output
from tempfile import TemporaryDirectory, TemporaryFile
from time import perf_counter_ns
from unittest.mock import patch

from cryptogenesis.codec import canonical, loads
from cryptogenesis.research_storage import read_bounded
from sovereign_compute import evm, prague_state_execution as issued
from sovereign_compute.isolated_vm import WorkerUnavailable


MAX_BINARY_BYTES = 32 * 1024 * 1024


def _creation_commitment(result):
    if result == {"limit": True} or result["receipt"]["outcome"] != "success":
        return result
    receipt = result["receipt"]
    creation = receipt["creation"]
    code = result["records"][receipt["address"]]["code"]
    if creation != {"runtime_bytes": len(code) // 2} or receipt["output"]:
        raise ValueError("REVM creation receipt differs from its installed runtime")
    receipt["creation"] = {**creation, "code_commitment": evm.code_commitment(code)}
    return result


@contextmanager
def worker_session(binary, expected_sha256):
    """Stage the exact worker and select it only for this qualification process."""
    program = read_bounded(Path(binary), MAX_BINARY_BYTES)
    if sha256(program).hexdigest() != expected_sha256:
        raise ValueError("REVM executable differs from its independently selected SHA-256")
    normal_exchange = issued._exchange
    expected_isolation = {"filesystem": "denied", "network": "denied"}
    with TemporaryDirectory(prefix="sovereign-revm-qualification-") as root:
        staged = Path(root) / "worker"
        staged.write_bytes(program)
        staged.chmod(0o500)
        isolation = loads(check_output([str(staged), "--check-isolation"], timeout=5, env={"LANG": "C"}))
        if isolation != expected_isolation:
            raise ValueError("REVM worker does not provide the expected Linux resource isolation")
        stats = {"worker_sha256": expected_sha256, "isolation": isolation, "calls": 0, "exchange_ns": 0, "requests": {}}

        def exchange(request, account_lookup, slot_lookup):
            message = request["message"]
            if message["value"] != 0:
                raise WorkerUnavailable("REVM qualification accepts zero native value")
            start = perf_counter_ns()
            with TemporaryFile() as diagnostic:
                def launch(_command, **options):
                    options["stderr"] = diagnostic
                    return Popen([str(staged), "--qualification-signed"], **options)

                try:
                    with patch.object(issued, "Popen", launch):
                        result, accounts, slots = normal_exchange(request, account_lookup, slot_lookup)
                    if "to" not in message:
                        result = _creation_commitment(result)
                except (KeyError, TypeError, ValueError, WorkerUnavailable) as error:
                    diagnostic.seek(0)
                    detail = diagnostic.read(1024).decode("ascii", errors="replace").strip()
                    raise WorkerUnavailable(f"REVM qualification refused an execution: {detail or str(error)}") from error
            stats["calls"] += 1
            stats["exchange_ns"] += perf_counter_ns() - start
            identity = sha256(canonical(request)).hexdigest()
            observed = {"height": request["height"], "operation": "create" if "to" not in message else "call",
                        "static": request["static"], "result_sha256": sha256(canonical(result)).hexdigest()}
            before = stats["requests"].setdefault(identity, observed)
            if before != observed:
                raise WorkerUnavailable("REVM returned conflicting effects for the same authenticated request")
            return result, accounts, slots

        with patch.object(issued, "_exchange", exchange):
            yield stats
