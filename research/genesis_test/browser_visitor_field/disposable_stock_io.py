"""Scratch-only I/O for generated test seats. No field configuration or transport."""
import os
import select
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from pinned_stock_bootstrap import attach_stock_baseline, STOCK_RUNTIME as RUNTIME

RESPONSE_LIMIT = 8 * 1024 * 1024


def load_stock(kit):
    root, _ = attach_stock_baseline(kit)
    candidate = root / "candidate"
    os.environ["CRYPTOGENESIS_BUNDLED_LIBCRYPTO"] = str(candidate / "lib/libcrypto.so.3")
    os.environ["CRYPTOGENESIS_LIBSODIUM"] = str(candidate / "lib/libsodium.so.23")
    ns = {"__name__": "disposable_stock"}
    for name in ("port.py", "field.py"):
        src = candidate / "web" / name
        exec(compile(src.read_bytes(), str(src), "exec"), ns)
    return ns


def owned(path, kind):
    s = path.lstat()
    if not kind(s.st_mode) or s.st_uid != os.geteuid() or s.st_mode & 0o077:
        raise ValueError("expected private fixture")
    return s


def snap(path):
    import stat
    # Only used on stopped disposable processes. Rebuild SHM in scratch.
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "copy.db"
        for suffix in ("", "-wal"):
            source = Path(str(path) + suffix)
            if suffix and not os.path.lexists(source):
                continue
            owned(source, stat.S_ISREG)
            shutil.copyfile(source, str(target) + suffix)
        result = sqlite3.connect(":memory:")
        db = sqlite3.connect(target)
        try:
            db.backup(result)
        finally:
            db.close()
        result.execute("PRAGMA query_only=ON")
        return result


class Pipe:
    def __init__(self, args, cwd):
        assert args[:4] == [sys.executable, "-ISB", str(Path(sys.executable).parents[2] / "candidate/service.py"), RUNTIME]
        self.p = subprocess.Popen(args, cwd=cwd, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, bufsize=0)
        for stream in (self.p.stdin, self.p.stdout):
            os.set_blocking(stream.fileno(), False)

    def write(self, data, end):
        view = memoryview(data)
        while view:
            if not select.select([], [self.p.stdin], [], max(0, end-time.monotonic()))[1]:
                raise TimeoutError("stock input")
            view = view[os.write(self.p.stdin.fileno(), view):]

    def response(self, end, limit):
        row = bytearray()
        while len(row) < limit:
            if not select.select([self.p.stdout], [], [], max(0, end-time.monotonic()))[0]:
                raise TimeoutError("stock reply")
            chunk = os.read(self.p.stdout.fileno(), min(65536, limit-len(row)))
            if not chunk:
                raise EOFError("stock reply")
            row.extend(chunk)
            if b"\n" in chunk:
                assert row.count(b"\n") == 1 and row.endswith(b"\n")
                return bytes(row)
        raise ValueError("oversized stock reply")

    def close(self):
        self.p.stdin.close()
        try:
            self.p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.p.kill()
            self.p.wait()
            raise
        finally:
            self.p.stdout.close()
