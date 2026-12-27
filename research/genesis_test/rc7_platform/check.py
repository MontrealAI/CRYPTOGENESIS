"""Offline RC7 install and cold outbox check. Invoke the fresh venv's Python -IB outside Git."""
import csv
from hashlib import sha256
from importlib.metadata import distribution
from io import BytesIO, StringIO
import json
from pathlib import Path
import platform
import subprocess
import sys
import sysconfig
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from zipfile import ZipFile

NAME = "cryptogenesis-omega-constitutional-test"
VERSION = "8.8.8rc7"
PIN = "cb63469915b3038662802011dc0c5d37512eef1c912ae20e9f3079875c508482"
BASE = NAME.replace("-", "_") + "-" + VERSION
RECORD = BASE + ".dist-info/RECORD"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def installed(wheel):
    check(sys.flags.isolated and sys.dont_write_bytecode and sys.prefix != sys.base_prefix, "use venv Python -IB")
    check(not any((d / "cryptogenesis/wallet_app.py").is_file()
                  for d in (Path.cwd(), *Path.cwd().parents)), "run outside checkout")
    raw = wheel.read_bytes()
    check(wheel.name == BASE + "-py3-none-any.whl" and sha256(raw).hexdigest() == PIN, "RC7 wheel")
    dist = distribution(NAME)
    site = Path(sysconfig.get_path("purelib")).resolve()
    check(site.is_relative_to(Path(sys.prefix).resolve()) and dist.locate_file("").resolve() == site, "venv path")
    check(dist.version == VERSION and dist.metadata["Name"] == NAME, "installed distribution")
    with ZipFile(BytesIO(raw)) as archive:
        names = archive.namelist()
        check(len(names) == len(set(names)) == 996 and RECORD in names, "wheel inventory")
        for name in names:
            path = site / name
            check(path.resolve() == path and path.is_file(), "installed path " + name)
            if name != RECORD:
                check(path.read_bytes() == archive.read(name), "installed bytes " + name)
        # pip regenerates RECORD with extra rows for console scripts and installation metadata.
        expected = list(csv.reader(StringIO(archive.read(RECORD).decode("utf8"))))
        actual = list(csv.reader(StringIO((site / RECORD).read_text(encoding="utf8"))))
        check({r[0] for r in expected} == set(names) and len(expected) == len(names), "wheel RECORD")
        check(len({r[0] for r in actual}) == len(actual) and all(r in actual for r in expected), "installed RECORD")
    from cryptogenesis import wallet_app, wallet_outbox
    for module in (wallet_app, wallet_outbox):
        check(Path(module.__file__).resolve() == site / (module.__name__.replace(".", "/") + ".py"), "module path")
    entry, = (e for e in dist.entry_points if e.name == "sovereign-wallet" and e.group == "console_scripts")
    check(entry.load() is wallet_app.main, "installed wallet entry point")
    return len(names) - 1


def exercise(root, first):
    from cryptogenesis.codec import canonical
    from cryptogenesis.submission import transaction_id
    from cryptogenesis.wallet_app import WalletApplication, desktop_instance
    from cryptogenesis.wallet_outbox import HOLD
    from cryptogenesis.wallet_storage import private_directory

    # Structural disposable envelope only. Ledger validation and the gateway are stand-ins.
    chain = "rc7-local-test"
    body = dict(chain_id=chain, actor="payer", nonce=2, kind="transfer",
                payload=dict(to="recipient", amount=7, fee_sponsor=dict(account="sponsor", nonce=3)))
    item = dict(body=body, signatures={}, approvals={}, proof={})
    identity = transaction_id(item)
    log = root / "sink.txt"

    def lost_reply(envelope):
        with log.open("ab") as stream:
            stream.write(transaction_id(envelope).encode("ascii"))
        raise OSError("disposable lost response")

    def request(b):
        return {"envelope": canonical(dict(item, body=b)).decode("ascii")}

    view = SimpleNamespace(chain_id=chain, genesis={}, requires_certified_time=False, prepare_block=lambda rows: None)
    history = SimpleNamespace(ledger=lambda: view, receipt=lambda txid: None)
    if first:
        root.mkdir(mode=0o700, exist_ok=False)
    private_directory(root, "private TEST root", create=False)
    with desktop_instance(root):
        app = WalletApplication(history, SimpleNamespace(root=root), SimpleNamespace(submit=lost_reply))
        if first:
            check(app.routes["submit"](request(body)) == {"id": identity, "delivery": "unknown"}, "lost reply")
        else:
            import os
            from cryptogenesis.wallet_storage import regular_fd
            pending = app.local._network(chain) / "pending"
            def describe(s):
                return {k: getattr(s, "st_" + k) for k in ("dev","ino","mode","uid","nlink","size","ctime_ns","mtime_ns","birthtime_ns","file_attributes")}
            for p in pending.iterdir():
                with os.fdopen(regular_fd(p, private=True), "rb") as f:
                    print("lstat", describe(p.lstat()), flush=True)
                    print("fstat", describe(os.fstat(f.fileno())), flush=True)
                    print("repeat lstat", describe(p.lstat()), flush=True)
                    print("repeat fstat", describe(os.fstat(f.fileno())), flush=True)
                print("closed",describe(p.lstat()),flush=True)
            check(app.inspect_original(identity).location == "pending", "cold recovery")
            rival = dict(body, payload=dict(to="recipient", amount=8))
            sponsor = dict(rival, actor="sponsor", nonce=3)
            for route, data in (("submit", request(body)), ("submit", request(rival)), ("submit", request(sponsor)),
                                ("retry", {"id": identity}), ("forget", {"id": identity})):
                try:
                    app.routes[route](data)
                except ValueError as error:
                    check(str(error) == HOLD, "unexpected refusal")
                else:
                    raise ValueError("guard failed on " + route)
        check(log.read_bytes() == identity.encode("ascii"), "local sink")
        check(app.local.pending(chain) == [identity] and app.local.pending(chain, identity) == item, "retained item")
        retained = app.local._network(chain) / "pending" / (identity + ".json")
        check(retained.read_bytes() == canonical(item) + b"\n", "retained bytes")


def main():
    check(len(sys.argv) == 2 or sys.argv[2:] == ["--first"], "expected path to RC7 wheel")
    wheel = Path(sys.argv[1]).resolve()
    count = installed(wheel)
    if len(sys.argv) == 3:
        exercise(Path.cwd() / "trial", True)
        return
    with TemporaryDirectory() as work:
        subprocess.run([sys.executable, "-IB", str(Path(__file__).resolve()), str(wheel), "--first"],
                       cwd=work, check=True, timeout=90)
        exercise(Path(work).resolve() / "trial", False)
    print(json.dumps(dict(platform=sys.platform, machine=platform.machine(), python=platform.python_version(),
                          version=VERSION, wheel_sha256=PIN, verified_members=count, record_rows=count + 1,
                          cold_restart=True, local_submissions=1, held=5, finality=False,
                          live=False, authority="NONE"), sort_keys=True))


if __name__ == "__main__":
    main()
