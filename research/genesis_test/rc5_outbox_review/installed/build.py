"""Build a deterministic add-on from the authenticated RC5 TEST distribution.

No checkout mutation, dependency fetching, package installation or key material.
Input SHA-256 is pinned independently. ZIP_STORED avoids compression variance.
"""
from base64 import urlsafe_b64encode
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
PIN = "dc740950a2ef6c606044b13aeca1a5591d414716cc8de8f9b132ce61b30eb825"
PINS = {
    "guard.py": "d52b8b5b537ae83398997f752af5ae23b6c44cdea79efcd60573552678d67943",
    "desktop.py": "b26765ec626a2600db92df47a7d929faba2582ea8ef7baced27b775c4f7a72dc",
    "desktop.patch": "265b4a87eefb93749749f7d8fc1ca7591f3224709508e6f3dc63622ff202b3e0",
}
PACKAGE = "sovereign_rc5_recovery_test"
VERSION = "8.8.8rc5.post1"
INFO = f"{PACKAGE}-{VERSION}.dist-info"
FILENAME = f"{PACKAGE}-{VERSION}-py3-none-any.whl"


def need(check):
    if not check:
        raise ValueError("Unrecognized RC5 TEST build input")


def change(data, before, after, count=1):
    need(data.count(before) == count)
    return data.replace(before, after)


def assemble(source):
    data = source.read_bytes()
    need(sha256(data).hexdigest() == PIN)
    reviewed = {name: (HERE.parent / name).read_bytes() for name in PINS}
    need(all(sha256(reviewed[n]).hexdigest() == pin for n, pin in PINS.items()))
    portable = (HERE / "portable.patch").read_bytes()
    need(sha256(portable).hexdigest() == "f50563d5a2f0070df3781408f399685ccbc1b0461300beb32d0a26e12a756dd2")
    with ZipFile(io.BytesIO(data)) as archive, TemporaryDirectory() as folder:
        root = Path(folder)
        web = root / "cryptogenesis/wallet_web"
        web.mkdir(parents=True)
        for name in ("index.html", "wallet.js"):
            (web / name).write_bytes(archive.read("cryptogenesis/wallet_web/" + name))
        subprocess.run(["git", "apply", "--no-index", "--whitespace=error", "-"], cwd=root,
                       input=reviewed["desktop.patch"], check=True)
        subprocess.run(["git", "apply", "--no-index", "--whitespace=error", "-"], cwd=root,
                       input=portable, check=True)
        # Clearly label the dedicated loopback build in both locales.
        html = (web / "index.html").read_bytes()
        html = change(html, b"Gateway HTTPS address", b"Local TEST gateway (http://127.0.0.1:port)", 3)
        html = change(html, b"<title>SOVEREIGN", b"<title>TEST | SOVEREIGN")
        html = change(html, b'      <aside id="interrupted-outbox"',
            b'      <p class="notice" data-t="testOnly">TEST only. Use disposable local keys.</p>\n'
            b'      <aside id="interrupted-outbox"')
        js = change((web / "wallet.js").read_bytes(), b'gatewayOrigin:"Adresse HTTPS du relais"',
            b'testOnly:"TEST local. Utilisez uniquement des cl\\u00e9s jetables.",'
            b'gatewayOrigin:"Relais TEST local (http://127.0.0.1:port)"')
        runtime = {n: sha256(archive.read(n)).hexdigest() for n in archive.namelist()
                   if n.startswith(("cryptogenesis/", "sovereign_compute/", "qualification/"))}
        need(len(runtime) == 988)
        license_name, = [n for n in archive.namelist() if n.endswith("/WALLET-LICENCE.md")]
        license_data = archive.read(license_name)
    app = {
        "__init__.py": b"",
        "entry.py": (HERE / "entry.py").read_bytes(),
        "portable.py": (HERE / "portable.py").read_bytes(),
        "guard.py": reviewed["guard.py"],
        "desktop.py": change(reviewed["desktop.py"], b"from guard import ", b"from .guard import "),
        "index.html": html,
        "wallet.js": js,
        "runtime.json": (json.dumps(runtime, sort_keys=True, separators=(",", ":")) + "\n").encode(),
    }
    files = {PACKAGE + "/" + name: data for name, data in app.items()}
    files[INFO + "/METADATA"] = (
        "Metadata-Version: 2.4\nName: sovereign-rc5-recovery-test\nVersion: " + VERSION +
        "\nSummary: Linux loopback TEST wallet recovery companion\nRequires-Python: >=3.12\n"
        "Requires-Dist: cryptogenesis-omega-constitutional-test == 8.8.8rc5\n"
        "License-File: WALLET-LICENCE.md\n\n").encode()
    files[INFO + "/licenses/WALLET-LICENCE.md"] = license_data
    files[INFO + "/WHEEL"] = (b"Wheel-Version: 1.0\nGenerator: RC5-recovery-test\n"
                              b"Root-Is-Purelib: true\nTag: py3-none-any\n")
    files[INFO + "/entry_points.txt"] = (
        f"[console_scripts]\nsovereign-rc5-recovery = {PACKAGE}.entry:main\n").encode()
    record = INFO + "/RECORD"
    rows = []
    for name, payload in sorted(files.items()):
        digest = urlsafe_b64encode(sha256(payload).digest()).rstrip(b"=").decode()
        rows.append(f"{name},sha256={digest},{len(payload)}\n")
    files[record] = ("".join(rows) + record + ",,\n").encode()
    stream = io.BytesIO()
    with ZipFile(stream, "w") as archive:
        for name, payload in sorted(files.items()):
            info = ZipInfo(name, (2024, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, payload)
    return stream.getvalue()


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: build.py AUTHENTICATED_RC5_TEST_WHEEL FRESH_DIRECTORY")
    os.umask(0o077)
    content = assemble(Path(sys.argv[1]))
    out = Path(sys.argv[2])
    out.mkdir(mode=0o700)
    with (out / FILENAME).open("xb") as stream:
        stream.write(content)
    print(sha256(content).hexdigest(), " ", FILENAME, sep="")
