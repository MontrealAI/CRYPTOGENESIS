"""Run the bounded, offline-only #184 matrix on a local Linux installation."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pool_bench as b
import pool_report as report


def launch(wheel, directory, core, case):
    cells = directory / report.folder(case)
    n, members, seed = case
    cmd = ["taskset", "-c", str(core), sys.executable, "-I", str(HERE/"pool_bench.py"),
           str(wheel), str(cells), str(n), str(members), "--seed", seed]
    with (directory / (cells.name + ".log")).open("xb") as log:
        subprocess.run(cmd, check=True, stdout=log, stderr=subprocess.STDOUT)
    inputs = [report.read((cells/p).read_bytes()) for p in ("plan.json", "receipt.json")]
    report.audit(*inputs, case)
    print("offline complete", cells.name, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--jobs", type=int, default=1, choices=range(1,8))
    options = parser.parse_args()
    cpus = sorted(os.sched_getaffinity(0))
    b.require(options.jobs <= len(cpus), "insufficient CPU affinity")
    b.verify_install(options.wheel, Path(os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"]))
    root = options.out
    root.mkdir(mode=0o700, parents=True)
    (root/"matrix.json").write_bytes(b.encode(dict(inputs=report.CASES, cpus=cpus[:options.jobs],
                controller=b.digest(__file__), runner=b.digest(HERE/"pool_bench.py"),
                screen=b.digest(HERE/"pool_screen.py"), report=b.digest(HERE/"pool_report.py"),
                wheel=b.WHEEL, libcrypto=b.PROVIDER, live_credit=0, rankable=False)))
    subprocess.run([sys.executable, "-I", str(HERE/"pool_screen.py"),
                    str(options.wheel), str(root/"schedule.jsonl")], check=True)

    def queue(i):
        for case in report.CASES[i::options.jobs]:
            try:
                launch(options.wheel, root, cpus[i], case)
            except (OSError, ValueError, subprocess.CalledProcessError) as exc:
                print("offline case failed", case, str(exc), file=sys.stderr, flush=True)
                yield case

    with ThreadPoolExecutor(max_workers=options.jobs) as workers:
        failures = [f for batch in workers.map(lambda i: list(queue(i)), range(options.jobs)) for f in batch]
    b.require(not failures, "incomplete matrix, retain all run directories and logs")
    output = root / "joint-screen.zip"
    with output.open("xb") as destination:
        destination.write(report.archive(report.build(lambda name: (root/name).read_bytes())))
    print("offline archive", b.digest(output), "zero live credit")


if __name__ == "__main__":
    main()
