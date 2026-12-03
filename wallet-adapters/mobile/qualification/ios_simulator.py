"""Build and exercise the shipping SwiftUI target on a disposable local iPhone simulator."""

import argparse
import hashlib
import json
import os
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent / "ios/SovereignWatch.xcodeproj"
FIXTURE = HERE / "public-watch.json"


def output(*args):
    return subprocess.check_output([str(a) for a in args], text=True).strip()


def version(value):
    return tuple(int(i) for i in value.split("."))


def choose(devices, sdk):
    candidates = []
    for runtime, rows in devices["devices"].items():
        if ".iOS-" not in runtime:
            continue
        runtime_version = version(runtime.split(".iOS-")[-1].replace("-", "."))
        if runtime_version > sdk or runtime_version < (16,):
            continue
        for d in rows:
            if (
                d.get("isAvailable")
                and d.get("deviceTypeIdentifier")
                and d["name"].startswith("iPhone")
            ):
                candidates.append(
                    (
                        runtime_version,
                        d["name"] == "iPhone 16",
                        d["name"],
                        runtime,
                        d["deviceTypeIdentifier"],
                    )
                )
    if not candidates:
        raise RuntimeError(
            "No available compatible iPhone Simulator runtime with an installed iPhone device type"
        )
    return max(candidates)[-3:]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", required=True, type=Path)
    a = p.parse_args()
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    sdk = output("xcrun", "--sdk", "iphonesimulator", "--show-sdk-version")
    devices = json.loads(
        output("xcrun", "simctl", "list", "devices", "available", "--json")
    )
    (out / "installed-simulators.json").write_text(
        json.dumps(devices, indent=2, sort_keys=True) + "\n"
    )
    typ, runtime, device = choose(devices, version(sdk))
    simulator = output(
        "xcrun",
        "simctl",
        "create",
        "SOVEREIGN-watch-" + uuid.uuid4().hex[:8],
        device,
        runtime,
    )
    started = time.monotonic()
    try:
        output("xcrun", "simctl", "boot", simulator)
        output("xcrun", "simctl", "bootstatus", simulator, "-b")
        with (
            tempfile.TemporaryDirectory() as temp,
            (out / "xcodebuild.log").open("w") as log,
        ):
            run = subprocess.run(
                [
                    "xcodebuild",
                    "test",
                    "-project",
                    str(PROJECT),
                    "-scheme",
                    "SovereignWatch",
                    "-configuration",
                    "Debug",
                    "-destination",
                    "platform=iOS Simulator,id=" + simulator,
                    "-parallel-testing-enabled",
                    "NO",
                    "-maximum-concurrent-test-simulator-destinations",
                    "1",
                    "-derivedDataPath",
                    temp,
                    "-resultBundlePath",
                    str(out / "Watch.xcresult"),
                    "-only-testing:WatchUITests/WatchHandoff/testWatchAndUnsignedHandoff",
                ],
                stdout=log,
                stderr=subprocess.STDOUT,
                check=False,
            )
        if run.returncode:
            print((out / "xcodebuild.log").read_text()[-9000:])
            raise RuntimeError("iOS UI test failed")
        summary = json.loads(
            output(
                "xcrun",
                "xcresulttool",
                "get",
                "test-results",
                "summary",
                "--path",
                out / "Watch.xcresult",
                "--compact",
            )
        )
        if (
            summary.get("result") != "Passed"
            or summary.get("passedTests") != 1
            or summary.get("failedTests", 0)
            or summary.get("skippedTests", 0)
        ):
            raise RuntimeError(
                "the required native XCUITest did not pass exactly once: "
                + str(summary)
            )
        (out / "xcresult-summary.json").write_text(
            json.dumps(summary, indent=2, sort_keys=True) + "\n"
        )
        raw = subprocess.check_output(["xcrun", "simctl", "pbpaste", simulator])
        actual = json.loads(raw)
        fixture = json.loads(FIXTURE.read_bytes())
        if actual != fixture["proposal"]:
            raise ValueError("signed or different simulator pasteboard proposal")
        (out / "observed-unsigned-proposal.json").write_bytes(raw)
        receipt = {
            "schema": "sovereign.native-ios-watch-simulator.v1",
            "source": output("git", "rev-parse", "HEAD"),
            "runner_image": os.environ.get("ImageVersion"),
            "xcode": output("xcodebuild", "-version"),
            "sdk": sdk,
            "runtime": runtime,
            "hardware_model_simulated": typ,
            "device_type": device,
            "public_fixture_sha256": hashlib.sha256(FIXTURE.read_bytes()).hexdigest(),
            "watch_file_sha384": fixture["fingerprint"],
            "elapsed_seconds": round(time.monotonic() - started, 3),
            "xcuitest": "WatchHandoff/testWatchAndUnsignedHandoff",
            "passed_ui_tests": 1,
            "actual_unsigned_handoff": actual,
            "receiving_address_checked_in_native_ui": fixture["receive_address"],
            "scope": "native iOS Simulator only",
            "physical_device": False,
            "key_custody": False,
            "financial_authority": False,
            "store_distribution": False,
        }
        (out / "qualification.json").write_text(
            json.dumps(receipt, indent=2, sort_keys=True) + "\n"
        )
    finally:
        subprocess.run(["xcrun", "simctl", "shutdown", simulator], check=False)
        subprocess.run(["xcrun", "simctl", "delete", simulator], check=False)


if __name__ == "__main__":
    main()
