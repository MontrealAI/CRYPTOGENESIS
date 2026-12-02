"""Isolated benchmark process for fixed public Wasm controls only."""

import os
from pathlib import Path
from resource import RLIMIT_AS, RLIMIT_CORE, RLIMIT_CPU, RLIMIT_FSIZE, setrlimit
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cryptogenesis.codec import MAX_BYTES, canonical, loads
from sovereign_compute.runtime import Executor
from sovereign_compute.vm_worker import ADDRESS_SPACE, run_guest, sandbox


def main():
    setrlimit(RLIMIT_CORE, (0, 0))
    setrlimit(RLIMIT_AS, (ADDRESS_SPACE, ADDRESS_SPACE))
    setrlimit(RLIMIT_CPU, (8, 8))
    setrlimit(RLIMIT_FSIZE, (MAX_BYTES, MAX_BYTES))
    executor = Executor(native=True, isolated=True)
    sandbox()
    print("ready", flush=True)
    for line in sys.stdin.buffer:
        request = loads(line)
        results = []
        for call in request["calls"]:
            if request["cold_compile"]:
                executor._module.cache_clear()
            effect = run_guest(executor, call)
            results.append(canonical(effect).decode("ascii"))
        next_response = memoryview(canonical(results) + b"\n")
        while next_response:
            next_response = next_response[os.write(1, next_response):]


if __name__ == "__main__":
    main()
