"""Fresh local TEST only. No credentials, operator data or supplied endpoints accepted."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
from hashlib import sha256
import multiprocessing
import os
from pathlib import Path
import sys
import shutil
from tempfile import TemporaryDirectory
import time

from cryptogenesis import crypto, history, wallet
import native_fixture as fixture
import seat
from seat import require
import transport

CTX = multiprocessing.get_context("spawn")
NAMES = fixture.WITNESSES


def _entry(target, args, pipe):
    try:
        os.umask(0o077)
        target(*args, pipe)
    except seat.Stopped:
        raise SystemExit(79) from None
    except Exception:
        raise SystemExit(78) from None
    finally:
        pipe.close()


def _end(proc):
    if proc.is_alive():
        proc.terminate()
        proc.join(3)
    if proc.is_alive():
        proc.kill()
        proc.join()


def spawn(target, *args, persistent=False):
    rx, tx = CTX.Pipe(duplex=False)
    child = CTX.Process(target=_entry, args=(target, args, tx))
    child.start()
    tx.close()
    try:
        require(rx.poll(45))
        value = rx.recv()
        if persistent:
            require(child.is_alive())
            return child, value
        child.join(10)
        require(child.exitcode == 0)
        return value
    except EOFError:
        child.join(3)
        if child.exitcode == 79:
            raise seat.Stopped("STOP") from None
        _end(child)
        raise
    except BaseException:
        _end(child)
        raise
    finally:
        rx.close()


def _call(identity, endpoints, command, pipe):
    # Clock the shared intent inside the ready requester. Interpreter startup
    # must not consume the ten-second submission allowance.
    if command == {"op": "renew"}:
        command = dict(command, issued=int(time.time()))

    def one(item):
        name, (pin, port) = item
        return name, transport.request(identity, pin, port, command)
    with ThreadPoolExecutor(max_workers=3) as workers:
        pipe.send((command, dict(workers.map(one, endpoints.items()))))


def _verify(path, policy, anchor, checkpoints, pipe):
    backend = crypto.OpenSSLCrypto()
    fixture.verify(path, policy, anchor)
    previous = None
    times = []
    expiry = None
    for cp in checkpoints:
        st = cp["statement"]
        issued = st["issued_at"]
        require(not times or times[-1] < issued < expiry)
        require(all(st[k] == v for k, v in anchor.items()))
        # This is an independent live-clock readback of the short local exercise.
        ledger, previous = history.verify_history(path, policy, history.policy_digest(policy), cp,
            at_unix=int(time.time()), minimum_height=1, previous=previous, backend=backend)
        require(ledger.tip == anchor["block_id"])
        times.append(issued)
        expiry = st["valid_until"]
    pipe.send(dict(height=ledger.height, chain_id=ledger.chain_id, block=ledger.tip,
                   issuance=times, approvals=[sorted(cp["approvals"]) for cp in checkpoints]))


class Deployment:
    def __init__(self, root):
        self.root = root
        self.archive = root/"native.jsonl"
        self.processes = {}
        self.ports = {}
        self.pins = transport.issue(root/"tls", list(NAMES), list(seat.CLIENTS))
        rows = {n: spawn(seat.provision, root/n, n) for n in NAMES}
        self.policy, self.anchor = fixture.create(self.archive, rows)
        self.deadline = int(time.time()) + 300
        for n in NAMES:
            shutil.copyfile(self.archive, root/n/"public.jsonl")

    def scope(self, name):
        return dict(name=name, domain=seat.DOMAIN, anchor=self.anchor, policy=self.policy,
                    stop=self.deadline, clients={k:self.pins[k] for k in seat.CLIENTS})

    def start(self, name, enroll=False):
        require(name not in self.processes)
        proc, port = spawn(seat.run, self.root/name, self.root/"tls"/name,
                           self.scope(name), enroll, persistent=True)
        self.processes[name] = proc
        self.ports[name] = port

    def interrupt(self, name):
        proc = self.processes.pop(name)
        self.ports.pop(name)
        proc.kill()
        proc.join(10)
        require(not proc.is_alive())

    def exchange(self, role, cmd, names=NAMES):
        endpoints = {n:(self.pins[n], self.ports[n]) for n in names}
        command, rows = spawn(_call, self.root/"tls"/role, endpoints, cmd)
        require(set(rows) == set(names))
        if cmd != {"op":"renew"}:
            require(command == cmd)
        for n, row in rows.items():
            if row == {"error": "HOLD"}:
                raise ValueError("unconfirmed " + cmd["op"] + " at " + n)
        return command, rows

    def ask(self, role, cmd, names=NAMES):
        return self.exchange(role, cmd, names)[1]

    def stop(self):
        try:
            replies = self.ask("control", {"op":"stop"}, list(self.ports))
            require(all(v == {"stopped":True} for v in replies.values()))
        finally:
            for proc in self.processes.values():
                _end(proc)
            self.processes.clear()
            self.ports.clear()


@contextmanager
def deployment():
    with TemporaryDirectory(prefix="v888-witness-") as temp:
        d = Deployment(Path(temp).resolve())
        try:
            for n in NAMES:
                d.start(n, enroll=True)
            yield d
        finally:
            if d.processes:
                d.stop()


def renew(d, role, names, after=0):
    # No retry of a request that may have reached a witness.
    limit = time.monotonic() + 10
    while int(time.time()) < after+2:
        require(time.monotonic() < limit)
        time.sleep(.05)
    command, rows = d.exchange(role, {"op":"renew"}, names)
    t = command["issued"]
    require(t >= after + 2)
    require(all(r.get("witness") == n for n, r in rows.items()))
    cp = history.assemble(list(rows.values()))
    require(cp["statement"] == fixture.statement(d.policy, d.anchor, t, min(t+fixture.AGE, d.deadline)))
    history.authenticate(d.policy, history.policy_digest(d.policy), cp, at_unix=int(time.time()))
    return cp


def refused(rows):
    # Unknown outcomes and transport errors cannot count as verified denials.
    require(rows and all(v == seat.REFUSED for v in rows.values()))


def drill(output=None):
    with deployment() as d:
        # Each requester exits before the next one is created.
        first = renew(d,"primary", ("w1","w2"))
        t1 = first["statement"]["issued_at"]
        refused(d.ask("primary", {"op":"renew","issued":t1}, ("w1","w2")))
        refused(d.ask("standby", {"op":"renew"}))
        refused(d.ask("primary", {"op":"promote"}))
        d.interrupt("w1")
        active = ("w2","w3")
        moved = d.ask("control", {"op":"promote"}, active)
        require(all(v.get("controller") == "standby" for v in moved.values()))
        d.interrupt("w2")
        d.start("w2")
        second = renew(d, "standby", active, t1)
        t2 = second["statement"]["issued_at"]
        d.start("w1")
        # Even though the old controller can still reach its one lagging peer,
        # the two promoted peers cannot supply it with a fresh quorum.
        limit = time.monotonic()+10
        while int(time.time()) < t2+2:
            require(time.monotonic() < limit)
            time.sleep(.1)
        stale = d.ask("primary", {"op":"renew"})
        refused({n:stale[n] for n in active})
        require(stale["w1"].get("witness") == "w1")
        fragment = history.assemble([stale["w1"]])
        try:
            history.authenticate(d.policy, history.policy_digest(d.policy), fragment,
                                 at_unix=int(time.time()))
        except history.HistoryError:
            pass
        else:
            raise ValueError("single approval was accepted")
        moved = d.ask("control", {"op":"promote"})
        require(all(v.get("controller") == "standby" for v in moved.values()))
        final = renew(d,"standby",("w1","w3"),max(v["last"] for v in moved.values()))
        refused(d.ask("primary", {"op":"renew"}))
        results = spawn(_verify,d.archive,d.policy,d.anchor,[first,second,final])
        stopped = d.ask("control", {"op":"stop"})
        require(all(v == {"stopped": True} for v in stopped.values()))
        refused(d.ask("standby", {"op":"renew"}))
        d.interrupt("w2")
        try:
            d.start("w2")
        except seat.Stopped:
            require((d.root/"w2"/"STOP").is_file())
        else:
            raise ValueError("STOP not preserved")
        d.stop()
        summary = dict(results, scope=seat.DOMAIN, live=False, authorization="NONE",
                    policy=history.policy_digest(d.policy), checkpoint_digests=[
                        seat.fingerprint(cp) for cp in (first, second, final)],
                    transfer=7, supply=10000, controller_quorum_revoked=True,
                    stop_restart_refused=True, verified_field_hours=0)

        if output is not None:
            output.mkdir(mode=0o700)
            with (output/"history.jsonl").open("xb") as stream:
                stream.write(d.archive.read_bytes())
            wallet.write_json(output/"proof.json", dict(scope=seat.DOMAIN, anchor=d.anchor,
                              policy=d.policy, checkpoints=[first, second, final]))
            summary["proof_sha256"] = sha256((output/"proof.json").read_bytes()).hexdigest()
            summary["history_sha256"] = sha256((output/"history.jsonl").read_bytes()).hexdigest()
        return summary


if __name__ == "__main__":
    if len(sys.argv) != 1 and not (len(sys.argv) == 3 and sys.argv[1] == "--proof"):
        sys.exit("usage: exercise.py [--proof NEW_DIRECTORY]")
    print(json.dumps(drill(None if len(sys.argv) == 1 else Path(sys.argv[2])), sort_keys=True))
