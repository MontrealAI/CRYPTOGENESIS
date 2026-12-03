"""Test the installed Activity on a disposable Android SDK emulator. Requires a fresh named AVD."""

import argparse
import base64
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

HERE = Path(__file__).resolve().parent
ANDROID = HERE.parent / "android"
sys.path.insert(0, str(ANDROID))
from build import build


def run(*args, **kwargs):
    return subprocess.run([str(a) for a in args], check=True, **kwargs)


def output(*args):
    return subprocess.check_output([str(a) for a in args], text=True).strip()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def running_emulator_version(boot_log):
    for line in boot_log.read_text().splitlines():
        banner = re.search(
            r"Android emulator version ([0-9.]+) \(build_id (\d+)\)", line
        )
        if banner:
            return {"version": banner[1], "build_id": banner[2]}
    raise ValueError("running emulator did not record its version and build ID")


def probe(sdk, tools, scratch, unsigned):
    api = sdk / "platforms/android-35/android.jar"
    src = ANDROID / "emulator-test"
    classes = scratch / "classes"
    dex = scratch / "dex"
    classes.mkdir()
    dex.mkdir()
    run(
        "java",
        "-m",
        "jdk.compiler/com.sun.tools.javac.Main",
        "-source",
        "8",
        "-target",
        "8",
        "-encoding",
        "UTF-8",
        "-cp",
        api,
        "-d",
        classes,
        src / "WatchExercise.java",
    )
    run(
        tools / "d8",
        "--min-api",
        "26",
        "--lib",
        api,
        "--output",
        dex,
        *sorted(classes.rglob("*.class")),
    )
    run(
        tools / "aapt2",
        "link",
        "-I",
        api,
        "--manifest",
        src / "AndroidManifest.xml",
        "-o",
        unsigned,
    )
    with ZipFile(unsigned, "a") as apk:
        apk.write(dex / "classes.dex", "classes.dex", compress_type=ZIP_DEFLATED)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--serial", required=True)
    p.add_argument("--boot-log", type=Path, required=True)
    p.add_argument(
        "--sdk",
        type=Path,
        default=os.environ.get("ANDROID_SDK_ROOT") or os.environ.get("ANDROID_HOME"),
    )
    a = p.parse_args()
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    sdk = a.sdk.resolve()
    adb = [sdk / "platform-tools/adb", "-s", a.serial]
    tools = sdk / "build-tools/35.0.0"
    if (
        not re.fullmatch(r"emulator-\d+", a.serial)
        or output(*adb, "shell", "getprop", "ro.kernel.qemu") != "1"
    ):
        raise ValueError("a disposable Android Emulator serial is required")
    fixture_path = HERE / "public-watch.json"
    f = json.loads(fixture_path.read_bytes())
    started = time.monotonic()
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        test = d / "probe-unsigned.apk"
        target = d / "watch-unsigned.apk"
        build(a.cache.resolve(), target)
        probe(sdk, tools, d, test)
        key = d / "exercise.p12"
        secret = secrets.token_urlsafe(32)
        env = dict(os.environ, MOBILE_PACKAGE_TEST_PASSWORD=secret)
        run(
            "keytool",
            "-genkeypair",
            "-storetype",
            "PKCS12",
            "-keystore",
            key,
            "-alias",
            "exercise",
            "-storepass:env",
            "MOBILE_PACKAGE_TEST_PASSWORD",
            "-keyalg",
            "RSA",
            "-keysize",
            "3072",
            "-dname",
            "CN=Disposable Android Emulator exercise",
            "-validity",
            "7",
            "-noprompt",
            env=env,
        )
        installed = {}
        for unsigned in (target, test):
            aligned = d / (unsigned.stem + "-aligned.apk")
            signed = d / (unsigned.stem + "-installed.apk")
            run(tools / "zipalign", "-f", "4", unsigned, aligned)
            run(
                tools / "apksigner",
                "sign",
                "--ks",
                key,
                "--ks-key-alias",
                "exercise",
                "--ks-pass",
                "env:MOBILE_PACKAGE_TEST_PASSWORD",
                "--out",
                signed,
                aligned,
                env=env,
            )
            run(tools / "apksigner", "verify", signed)
            run(*adb, "install", "--no-streaming", signed)
            installed[unsigned.name] = {
                "unsigned_sha256": digest(unsigned),
                "installed_test_apk_sha256": digest(signed),
            }
        run(*adb, "shell", "svc", "power", "stayon", "true")
        run(*adb, "shell", "input", "keyevent", "KEYCODE_WAKEUP")
        run(*adb, "shell", "wm", "dismiss-keyguard")
        instrumentation = "ai.montreal.sovereign.watch.probe/.WatchExercise"
        result = output(
            *adb,
            "shell",
            "am",
            "instrument",
            "-w",
            "-r",
            "-e",
            "fixture",
            base64.b64encode(fixture_path.read_bytes()).decode(),
            instrumentation,
        )
        (out / "instrumentation.txt").write_text(result + "\n")
        match = re.search(
            r"^INSTRUMENTATION_RESULT: watch_result=([A-Za-z0-9+/=]+)$",
            result,
            re.MULTILINE,
        )
        if not match or "INSTRUMENTATION_CODE: -1" not in result:
            for service in ("window", "power"):
                diagnostics = subprocess.run(
                    [str(s) for s in (*adb, "shell", "dumpsys", service)],
                    capture_output=True,
                    check=False,
                )
                (out / f"failure-{service}.txt").write_bytes(diagnostics.stdout)
            screen = subprocess.run(
                [str(s) for s in (*adb, "exec-out", "screencap", "-p")],
                capture_output=True,
                check=False,
            )
            if screen.returncode == 0:
                (out / "failure-screen.png").write_bytes(screen.stdout)
            raise RuntimeError(result[-3000:])
        observed = json.loads(base64.b64decode(match[1], validate=True))
        if observed != {
            "unsigned_proposal": f["proposal"],
            "receiving_clipboard": f["receive_address"],
            "reopened_persisted_snapshot": True,
            "altered_snapshot_refused": True,
        }:
            raise RuntimeError(
                "actual installed Activity outputs differ from desktop reference"
            )
    record = {
        "schema": "sovereign.native-android-watch-emulator.v1",
        "source": output("git", "rev-parse", "HEAD"),
        "runner_image": os.environ.get("ImageVersion"),
        "platform_sdk": output(*adb, "shell", "getprop", "ro.build.version.sdk"),
        "android_fingerprint": output(*adb, "shell", "getprop", "ro.build.fingerprint"),
        "emulator": running_emulator_version(a.boot_log),
        "build_tools": "35.0.0",
        "fixture_sha256": digest(fixture_path),
        "watch_file_sha384": f["fingerprint"],
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "packages": installed,
        "observed": observed,
        "physical_device": False,
        "wallet_key_custody": False,
        "financial_authority": False,
        "store_distribution": False,
    }
    (out / "qualification.json").write_text(
        json.dumps(record, indent=2, sort_keys=True) + "\n"
    )


if __name__ == "__main__":
    main()
