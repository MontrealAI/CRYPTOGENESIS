"""Disposable four-seat TEST fixture. The fourth seat owns its private key in a child."""

import json
import subprocess
import sys
import time
from pathlib import Path

import port as p
from qualification.distributed_peer import LEADER_WAIT


def serve_seat():
    seat = p.Seat("seat-d")
    print(json.dumps(p.policy(seat.keys)), flush=True)
    commands = {
        "bind": seat.bind,
        "start": seat.start,
        "step": seat.step,
        "finish": seat.finish,
    }
    for line in sys.stdin:
        name, value = json.loads(line)
        result = commands[name](value)
        print(json.dumps(result if name != "start" else None), flush=True)


class Fourth:
    identity = "seat-d"

    def __init__(self):
        self.process = subprocess.Popen(
            [sys.executable, "-u", str(Path(__file__).resolve()), "--private-seat-d"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )
        self.public = json.loads(self.process.stdout.readline())

    def call(self, name, value):
        self.process.stdin.write(json.dumps([name, value]) + "\n")
        self.process.stdin.flush()
        return json.loads(self.process.stdout.readline())

    def stop(self):
        if self.process.poll() is None:
            self.process.terminate()
        status = self.process.wait(timeout=10)
        self.process.stdin.close()
        self.process.stdout.close()
        return status


class Network:
    def __init__(self, fourth):
        self.fourth = fourth
        self.seats = [p.Seat(name) for name in p.SEATS[:-1]]
        members = {s.identity: p.policy(s.keys) for s in self.seats}
        members[fourth.identity] = fourth.public
        self.lab = p.LabWallet(members)
        self.doc = self.lab.profile()
        self.doc["receipts"] = []
        assert set(self.each("bind", self.doc)) == {self.doc["chain"]}

    def each(self, method, arg):
        values = [getattr(s, method)(arg) for s in self.seats]
        if self.fourth:
            values.append(self.fourth.call(method, arg))
        return values

    def retire_process(self):
        assert self.lab.current.height == 32
        status = self.fourth.stop()
        assert status < 0
        self.fourth = None
        print("seat-d child exited", status, "at", self.lab.current.tip)

    def settle(self, item):
        self.each("start", item)
        time.sleep(LEADER_WAIT + 0.005)
        frames = []
        for _ in range(20):
            rows = self.each("step", frames)
            frames = [r["frame"] for r in rows]
            seal = next((r["seal"] for r in rows if r["seal"]), None)
            if seal:
                break
        if not seal:
            raise RuntimeError("quorum unavailable")
        tips = set(self.each("finish", seal))
        cp = self.lab.advance(seal)
        block = seal["native_block"]
        state = self.lab.current
        assert tips == {state.tip}
        if not self.fourth:
            assert set(block["certificate"]) == {s.identity for s in self.seats}
        packet = p.submission.browser_settlement(
            state, cp, lambda h: block["body"], p.transaction_id(item), state.height
        )
        self.doc["seals"].append(seal)
        self.doc["checkpoints"].append(cp)
        self.doc["receipts"].append(
            [dict(packet=packet, certificate=block["certificate"])]
        )
        return state.height


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] != ["--private-seat-d"]:
        raise RuntimeError("private fixture only")
    serve_seat()
