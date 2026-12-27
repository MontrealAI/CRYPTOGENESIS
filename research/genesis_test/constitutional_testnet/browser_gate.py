"""Check Chromium teardown independently of Python success, then run the unchanged TEST journey."""
from argparse import ArgumentParser
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from time import monotonic


HERE = Path(__file__).resolve().parent
TRACE = re.compile(r"^(?:\d{4}-\d\d-\d\dT[\d:.]+Z )?pw:browser (.*)$")
EXIT = re.compile(r"\[pid=(\d+)\] <process did exit: exitCode=(-?\d+|null), signal=(SIG[A-Z0-9]+|null)>")
FAULTS = ("Target crashed", "Page crashed", "GPU process exited unexpectedly",
          "FATAL:", "renderer process crashed", "Target page, context or browser has been closed")


def assess(returncode, stderr):
    """Accept exactly one observed Playwright browser lifetime, in order, with no signal."""
    events = []
    for line in stderr.splitlines():
        trace = TRACE.fullmatch(line)
        if not trace:
            continue
        item = trace.group(1)
        launch = re.fullmatch(r"<launched> pid=(\d+)", item)
        close = re.fullmatch(r"\[pid=(\d+)\] <gracefully close (start|end)>", item)
        exit_status = EXIT.fullmatch(item)
        if launch:
            events.append(["launch", launch[1]])
        elif close:
            events.append([close[2], close[1]])
        elif exit_status:
            events.append(["exit", *exit_status.groups()])
        elif "<process did exit:" in item or "<launched>" in item or "<gracefully close" in item:
            events.append(["unrecognized lifecycle event"])
    pid = events[0][1] if events and events[0][0] == "launch" else None
    expected = [["launch", pid], ["start", pid], ["exit", pid, "0", "null"], ["end", pid]]
    faults = [marker for marker in FAULTS if marker in stderr]
    return {"passed": returncode == 0 and events == expected and not faults,
            "returncode": returncode, "browser_events": events, "failure_markers": faults}


def write(directory, name, record):
    with (directory / name).open("x", encoding="utf-8") as output:
        print(json.dumps(record, indent=2, sort_keys=True), file=output)


def run(directory, label, command):
    # Playwright sends these lifecycle records to stderr. Browser.close() on
    # its own can resolve even when the underlying process exits by signal.
    env = dict(os.environ, DEBUG="pw:browser", DEBUG_COLORS="0", DEBUG_HIDE_DATE="0")
    env.pop("PYTHONOPTIMIZE", None)
    start = monotonic()
    child = subprocess.run([sys.executable, "-B", *command], env=env, capture_output=True)
    stderr = child.stderr.decode("utf-8", errors="replace")
    result = assess(child.returncode, stderr)
    result.update(label=label, elapsed_seconds=round(monotonic()-start, 3),
                  playwright=version("playwright"), stderr_sha256=sha256(child.stderr).hexdigest())
    if label == "preflight":
        # Only this synthetic child emits public tab observations. Never publish
        # the wallet driver's raw stdout/stderr, which may echo form data.
        rows = []
        for line in child.stdout.splitlines():
            if line.startswith(b'{"event":'):
                rows.append(json.loads(line))
        result["synthetic"] = rows
        if not rows or rows[-1] != {"event": "completed", "contexts": 4}:
            result["passed"] = False
    else:
        result["journey_lines"] = [int(number) for number in
                                   re.findall(r'browser_wallet_journey\.py", line (\d+)', stderr)]
    write(directory, label + ".json", result)
    print(json.dumps(result, sort_keys=True), flush=True)
    if not result["passed"]:
        raise SystemExit(f"FAIL {label} requires a successful driver and a clean Chromium exit")


def main(argv):
    split = argv.index("--") if "--" in argv else len(argv)
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path, help="a fresh gate report directory")
    parser.add_argument("--chromium", type=Path, help="optional local Chromium executable")
    args = parser.parse_args(argv[:split])
    journey = None
    if split < len(argv):
        driver = ArgumentParser(description="Arguments for the original four-peer TLS driver", allow_abbrev=False)
        driver.add_argument("--wallet", required=True, type=Path)
        driver.add_argument("--relay", required=True, type=Path)
        driver.add_argument("--source", required=True)
        driver.add_argument("--output", required=True, type=Path)
        driver.add_argument("--public-evidence", required=True, type=Path)
        mode = driver.add_mutually_exclusive_group(required=True)
        mode.add_argument("--bind-profile", action="store_true")
        mode.add_argument("--interruption", action="store_true")
        journey = driver.parse_args(argv[split+1:])
        if (journey.output.exists() or journey.public_evidence.exists()
                or journey.output.is_symlink() or journey.public_evidence.is_symlink()):
            driver.error("use fresh receipt and public evidence paths")
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        if journey.source != head:
            driver.error("source must match the exact checkout")
    browser = ["--chromium", str(args.chromium.resolve(strict=True))] if args.chromium else []
    args.output.mkdir(mode=0o700)
    run(args.output, "preflight", [str(HERE / "browser_preflight.py"), *browser])
    if journey:
        run(args.output, "journey", ["-m", "qualification.browser_wallet_journey", *argv[split+1:], *browser])
        receipt = json.loads(journey.output.read_bytes())
        if (receipt["source"] != journey.source or receipt["certificate_fixture"] is not False
                or receipt["engine"] != "chromium" or receipt["height"] != 15
                or receipt["interrupted_payment"] is not journey.interruption
                or receipt["bundled_network_profile"] is not journey.bind_profile
                or receipt["submitted_ids"] != [receipt["certified_payment"]["id"]]):
            raise SystemExit("FAIL unexpected browser receipt")
        print("Browser lifecycle passed. Run qualification.check_browser_recovery on the public proofs.")


if __name__ == "__main__":
    main(sys.argv[1:])
