"""Disposable fixture only. Transport real publication frames to a fresh interpreter."""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from renewal_receiver import encode, exact, require, guard, LIMIT

RECEIVER = Path(__file__).resolve().with_name("renewal_receiver.py")


def run(folder, control, mode, record=None, *, expected=0, reason=None):
    env = {key: os.environ[key] for key in ("PATH", "FIXTURE_RUNTIME", "CRYPTOGENESIS_BUNDLED_LIBCRYPTO")}
    env["TMPDIR"] = str(folder.resolve())
    request = dict(mode=mode, control=control)
    if record is not None:
        request["record"] = record
    raw = encode(request)
    require(len(raw) <= LIMIT, "oversize transport")
    result = subprocess.run([sys.executable, "-ISB", str(RECEIVER)], input=raw, env=env,
                            cwd=folder, capture_output=True, timeout=60)
    if result.returncode != expected:
        # Only the receiver's fixed refusal labels may be reported.
        label = result.stderr.strip()
        if label not in (b"STOP", b"spent predecessor", b"noncanonical", b"parent", b"object",
                         b"checkpoint", b"header", b"immutable history", b"settlement", b"refused"):
            label = b"child"
        raise ValueError(f"{mode}: {result.returncode} {label.decode()}")
    if expected:
        require(not result.stdout, "ack on failure")
    if reason:
        require(result.stderr.strip() == reason, "wrong refusal")
    return result.stdout


class Pipe:
    def __init__(self, folder, control, source, interrupt):
        self.folder, self.control = folder, control
        self.source, self.interrupt = source, interrupt
        self.frames = []

    def write(self, raw):
        require(type(raw) is bytes and len(self.frames) < 4, "frame")
        self.frames.append(raw.decode())

    def read(self, limit):
        require(limit == 64 and len(self.frames) == 4, "reply")
        self.control["ack"] = sha256(self.frames[0].encode()).hexdigest()
        self.record = dict(source=self.source, frames=self.frames)
        if self.interrupt:
            run(self.folder, self.control, "after", self.record, expected=75)
            return b""
        return run(self.folder, self.control, "commit", self.record)


def negatives(folder, pipe):
    control, record = pipe.control, pipe.record
    slot = control["parent"] + ".public"
    saved = (folder/slot).read_bytes()
    run(folder, control, "commit", record, expected=78, reason=b"spent predecessor")
    require((folder/slot).read_bytes() == saved, "changed commit")
    for field, value, reason in (("ack", "0"*64, b"header"),
                                 ("checkpoint", "0"*64, b"checkpoint"), ("stop", 0, b"STOP")):
        run(folder, dict(control, **{field:value}), "recover", expected=78, reason=reason)
    with tempfile.TemporaryDirectory() as scratch:
        copy = Path(scratch)
        run(copy, control, "before", record, expected=74)
        require(not (copy/slot).exists() and len(list(copy.glob(".prepared-*"))) == 1, "torn write")
        run(copy, control, "recover", expected=78, reason=b"refused")
        broken = dict(record, frames=[*record["frames"][:-1], record["frames"][-1]+" "])
        (copy/slot).write_bytes(encode(broken))
        (copy/slot).chmod(0o600)
        run(copy, control, "recover", expected=78, reason=b"object")
        (copy/slot).write_bytes(saved[:-1])
        run(copy, control, "recover", expected=78, reason=b"refused")
    require((folder/slot).read_bytes() == saved, "changed original")
    print("PASS no replacement, wrong acknowledgement, checkpoint, STOP, precommit exit,"
          " missing commit, damaged frame and truncation", flush=True)


def deliver(pub, directory, control, source, feed, changes, *, exercise=False):
    """Publish once, then recover with control pins only in a new process."""
    guard(control)
    folder = directory/"public-renewals"
    folder.mkdir(mode=0o700, exist_ok=True)
    require(folder.is_dir() and not folder.is_symlink(), "private directory")
    drop = control["current"]["height"] == 7
    pipe = Pipe(folder, control, source, drop)
    ack = pub.send(pipe, feed, changes)
    require(ack is (not drop), "unexpected acknowledgement")
    # A lost acknowledgement cannot authorize a second publication or signature.
    recovered = exact(run(folder, control, "recover"))
    require(recovered == pipe.frames, "recovered different frames")
    if exercise:
        negatives(folder, pipe)
    header = pub.parse(recovered[0].encode())
    restored = dict(zip(header["objects"], (s.encode() for s in recovered[1:]), strict=True))
    require(restored == changes and pub.encode(header["feed"]) == feed, "delivery changed")
    guard(control)
    return pub.encode(header["feed"]), restored, ack
