"""Run an isolated four-process conformance test locally, including one interrupted seat."""
import multiprocessing as mp
import socket
import sys
import time
from contextlib import ExitStack
from pathlib import Path

from . import node
from .profile import NODES
from .custody import require, LocalSeat


def addresses():
    with ExitStack() as sockets:
        result = {}
        for seat in NODES:
            sock = sockets.enter_context(socket.socket())
            sock.bind(("127.0.0.1", 0))
            result[seat] = sock.getsockname()
        return result


def exercise(root):
    root.mkdir(mode=0o700)
    hosts = addresses()
    workers = {}
    ctx = mp.get_context("spawn")

    def spawn(seat):
        proc = ctx.Process(target=node.run, args=(seat, root / seat, root / ("key-" + seat),
                                                root / ("public-" + seat), hosts))
        proc.start()
        workers[seat] = proc

    def healthy():
        for seat, proc in workers.items():
            require(proc.exitcode in (None, 0), f"{seat} stopped unexpectedly")

    def until(path):
        while not path.is_file():
            healthy()
            time.sleep(.08)

    try:
        for seat in NODES:
            for prefix in ("", "key-", "public-"):
                (root / (prefix + seat)).mkdir(mode=0o700)
            spawn(seat)
        until(root / "node3/witness-2")
        try:
            duplicate = LocalSeat("node3", root / "node3", root / "key-node3")
        except ValueError as e:
            require("already running" in str(e), "unexpected signer rejection")
        else:
            duplicate.close()
            raise AssertionError("second local signer started")
        stopped = workers.pop("node3")
        stopped.terminate()
        stopped.join()
        require(stopped.exitcode < 0, "interruption failed")
        print("single-store exclusion passed, node3 interrupted after H2", flush=True)
        until(root / "node1/witness-6")
        for height in (4, 5, 6):
            block = node.read(root / f"node1/block-{height}")
            renew = node.read(root / f"node1/witness-{height}")
            require(set(block["certificate"]) == {"node1", "node2", "node4"} and
                    set(renew["proof"]) == {"watch1", "watch2"}, "unexpected live subset")
        print("3/4 validators and 2/3 witnesses continued through H6", flush=True)
        spawn("node3")
        while any(proc.is_alive() for proc in workers.values()):
            healthy()
            time.sleep(.1)
        healthy()
        heads = [node.read(root / name / "completed.json") for name in NODES]
        require(all(x == heads[0] for x in heads) and heads[0]["height"] == node.END,
                "restart failed to reconcile")
        print("four independent stores agree after restart", flush=True)
    finally:
        for proc in workers.values():
            if proc.is_alive():
                proc.terminate()
            proc.join()


if __name__ == "__main__":
    exercise(Path(sys.argv[1]).resolve())
