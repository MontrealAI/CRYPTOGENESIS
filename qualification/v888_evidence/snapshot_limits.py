"""Framing regression only. Run from an authenticated repository root."""
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import subprocess
import sys

from pinned_replay import build


def exercise():
    with TemporaryDirectory() as work:
        base = Path(work)
        path = base / "data"
        height = 10001
        with path.open("xb") as out:
            out.write(b'{"format":"cryptogenesis.archive.v1","genesis":{}}\n')
            for _ in range(height):
                out.write(b'{}'.ljust(14000) + b'\n')
            out.write(b'{"format":"cryptogenesis.archive.end.v1","height":10001,"chain_id":"test","tip":"fixture"}\n')
        size = path.stat().st_size
        if size <= 128 * 1024**2:
            raise AssertionError("insufficient fixture")
        with path.open("rb") as stream:
            pin = hashlib.file_digest(stream, "sha256").hexdigest()
        build(Path.cwd(), base/"offline", pin, size, height)
        env = dict(os.environ, PYTHONPATH=os.pathsep.join((str(base/"offline"), str(Path(__file__).resolve().parent))))
        subprocess.run([sys.executable, "-PB", str(Path(__file__).resolve()), "--child"],
                       cwd=base, env=env, check=True)


def child():
    from cryptogenesis import archive
    from cryptogenesis.node import NodeError
    from archive_limits import Counter
    path = Path("data")
    if archive.verify_archive(path, ledger_type=Counter).height != 10001:
        raise AssertionError("missing heights")

    def reject(reason):
        try:
            archive.verify_archive(path, ledger_type=Counter)
        except NodeError as exc:
            if reason in str(exc):
                return
            raise
        raise AssertionError("accepted altered snapshot")

    with path.open("r+b") as f:
        f.seek(100)
        f.write(b"\t")  # Legal whitespace, different exact bytes.
    reject("differs from approved snapshot")
    with path.open("ab") as f:
        f.write(b" ")
    reject("length differs")
    with path.open("r+b") as f:
        f.truncate(100)
    reject("length differs")
    print("Synthetic framing | 10001 records | digest, extension and truncation checks passed")


if __name__ == "__main__":
    if sys.argv[1:] == ["--child"]:
        child()
    else:
        exercise()
