"""Disposable test transport for #304. Only eight internally built argv vectors."""
import os
from pathlib import Path
from select import select
from subprocess import Popen, PIPE, TimeoutExpired
from time import monotonic

ALLOWED = set()
RESPONSE_LIMIT = 0


def argv_shape(argv):
    if type(argv) is not list or tuple(argv) not in ALLOWED:
        raise ValueError("expected fixture command")
    return tuple(argv)


class Pipe:
    def __init__(self, argv, cwd):
        if Path(cwd) != Path.cwd():
            raise ValueError("wrong fixture directory")
        self.p = Popen(argv_shape(argv), cwd=cwd, stdin=PIPE, stdout=PIPE, bufsize=0)
        os.set_blocking(self.p.stdin.fileno(), False)

    def write(self, data, end):
        rest = memoryview(data)
        while rest:
            if not select([], [self.p.stdin], [], max(0, end-monotonic()))[1]:
                raise TimeoutError("fixture write")
            count = os.write(self.p.stdin.fileno(), rest)
            if not count:
                raise EOFError("fixture write")
            rest = rest[count:]

    def response(self, end, limit=None):
        cap = RESPONSE_LIMIT if limit is None else limit
        data = bytearray()
        while len(data) < cap:
            if not select([self.p.stdout], [], [], max(0, end-monotonic()))[0]:
                raise TimeoutError("fixture read")
            part = os.read(self.p.stdout.fileno(), min(65536, cap-len(data)))
            if not part:
                raise EOFError("incomplete fixture record")
            data.extend(part)
            if b"\n" in part:
                if not data.endswith(b"\n") or data.count(b"\n") != 1:
                    raise ValueError("multiple fixture records")
                return bytes(data)
        raise ValueError("fixture record exceeds transport budget")

    def close(self):
        self.p.stdin.close()
        try:
            self.p.wait(timeout=5)
        except TimeoutExpired:
            self.p.kill()
            self.p.wait()
        finally:
            self.p.stdout.close()
        if self.p.returncode:
            raise RuntimeError("fixture service did not exit cleanly")
