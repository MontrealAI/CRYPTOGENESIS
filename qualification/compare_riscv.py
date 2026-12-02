"""Run the public inventory variance workload on a host CPU and an emulated RISC-V CPU."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
from subprocess import check_output, run
from tempfile import TemporaryDirectory
from time import perf_counter

from sovereign_compute.wasm_tool import VERSION


SOURCE = Path(__file__).resolve().parent / "prague" / "variance.c"
# A fixed bounded workload, including zero quantities and signed discrepancies.
CASES = [(expected, observed, scale) for expected in (0, 4, 29)
         for observed in (0, 7, 29) for scale in (0, 1, 8)]
DRIVER = """#include <stdio.h>
long long query(long long, long long, long long, long long, long long);
int main(void) {
    long long expected, observed, scale;
    while (scanf("%lld %lld %lld", &expected, &observed, &scale) == 3) {
        printf("%lld\\n", query(0, 1, expected, observed, scale));
    }
    return ferror(stdin) || ferror(stdout);
}
"""


def execute(command, inputs, answers):
    start = perf_counter()
    output = check_output(command, input=inputs, timeout=20, text=True)
    elapsed = perf_counter() - start
    if [int(value) for value in output.splitlines()] != answers:
        raise ValueError("workload did not match the independent arithmetic result")
    return round(elapsed * 1000, 3)


def compare(zig, host_compiler, emulator):
    version = check_output([zig, "version"], text=True, timeout=10).strip()
    if version != VERSION:
        raise ValueError(f"expected Zig {VERSION}")
    payload = "".join(f"{a} {b} {c}\n" for a, b, c in CASES)
    expected = [(b - a) * c for a, b, c in CASES]
    with TemporaryDirectory() as folder:
        directory = Path(folder)
        driver = directory / "main.c"
        driver.write_text(DRIVER, encoding="ascii")
        common = ["-O2", SOURCE, driver]
        host = directory / "host"
        rv = directory / "riscv"
        run([host_compiler, *common, "-o", host], check=True, timeout=60)
        run([zig, "cc", "-target", "riscv64-linux-musl", "-static", "-s", *common,
             "-o", rv], check=True, timeout=300)
        binary = rv.read_bytes()
        if binary[:6] != b"\x7fELF\x02\x01" or int.from_bytes(binary[18:20], "little") != 243:
            raise ValueError("compiler did not produce a 64-bit little-endian RISC-V ELF")
        return {"scope": "off-chain comparison only", "cases": len(CASES), "zig": version,
                "source_sha256": sha256(SOURCE.read_bytes()).hexdigest(),
                "emulator": check_output([emulator, "--version"], text=True, timeout=10).splitlines()[0],
                "elf_bytes": len(binary), "elf_sha256": sha256(binary).hexdigest(),
                "host_process_ms": execute([host], payload, expected),
                "emulated_process_ms": execute([emulator, rv], payload, expected)}


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--zig", required=True)
    parser.add_argument("--cc", default="cc")
    parser.add_argument("--emulator", default="qemu-riscv64")
    args = parser.parse_args()
    print(json.dumps(compare(args.zig, args.cc, args.emulator), sort_keys=True))
