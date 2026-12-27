"""Kill the disposable supervisor and all three voters. Start new processes from storage.

The outer test retains four synthetic unlock inputs in memory. It passes one to
each role. It never supplies a head, claim, worker name or checkpoint to a restart.
"""
from contextlib import ExitStack
import os
from pathlib import Path
import secrets
import signal
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check as lab

c, q, s, ctx = lab.c, lab.q, lab.s, lab.CTX
PAIRS = ((0, 1), (1, 2), (2, 0))


def slot(number):
    return dict(domain="rc7-disposable-cold-test-v1", slot=number)


def provision(root, keys):
    """One-shot enrollment exits before the first supervisor is created."""
    work = root / "initial"
    work.mkdir(mode=0o700)
    c.provision(work, keys[3])
    c.reserve_once(work, keys[3], "source")
    image, roster = q.packet(work), q.enrolled()
    for number in range(3):
        seat = q.provision(root / str(number), number, image, roster)
        record = dict(scope=seat.scope, key=seat.key.hex(), roster=list(seat.roster),
                      identity=c.wallet.wallet_document(seat.signing))
        c.wallet.write_json(seat.directory / "fixture.json", c.seal(record, keys[number], slot(number)))


def voter(root, number, unlock, requests, replies, startup):
    directory = root / str(number)
    record = c.unpack(c.read(directory / "fixture.json"), unlock, slot(number))
    identity = c.wallet.validate_wallet(record["identity"], c.crypto.OpenSSLCrypto())
    seat = q.Seat(number, directory, bytes.fromhex(record["key"]), record["scope"],
                  identity, tuple(record["roster"]))
    q.need(seat.roster[number] == {a: k.public_key for a, k in identity.items()})

    class Ready:
        def set(self):
            retained = q.load(directory, seat)
            stopped = (directory / "STOP").exists()
            if stopped:
                q.need(c.read(directory / "STOP") == dict(scope=seat.scope))
            startup.send((seat.scope, stopped, retained["claim"] is not None))

    q.serve(seat, [(requests, replies)], Ready())


def held(operation, *args):
    try:
        operation(*args)
    except q.Hold:
        return
    raise AssertionError("a held operation unexpectedly succeeded")


def supervise(root, unlock, links, stage, result):
    all_seats = q.Quorum(links)
    ab, bc, ca = [q.Quorum([links[i] for i in pair]) for pair in PAIRS]
    if stage == "initial":
        source = root / "initial"
        image = all_seats.call("read")
        tip = s.renew(ab.seats, source, unlock, q.head(image), "source")
        assert q.head(ab.call("read")) == tip
        view = c.observe(source, unlock, "source")
        assert view["journal"] == {"2": c.REQUEST}
        report = (tip, view["chain"], view["checkpoint"]["statement"]["issued_at"])
    elif stage == "reconstruct":
        # The worker directory has disappeared. Only the three voter stores
        # and fixture unlock inputs survive. Rediscover AB and repair C.
        assert not (root / "initial").exists()
        discovered = all_seats.rejoin()
        image = all_seats.call("read")
        assert discovered == q.head(image)
        active = image["pointer"]["anchor"]["active"]
        name = "replacement-" + str(c.replacement_number(active) + 1)
        target = root / "fresh"
        new = s.replace(bc.seats, target, unlock, discovered, name)
        assert new == all_seats.rejoin()
        with patch.object(c.history, "_sign", wraps=c.history._sign) as signed:
            held(s.renew, links, root / "retired", unlock, discovered, active)
            held(s.renew, links, root / "retired", unlock, new, active)
            assert signed.call_count == 0
            renewed = s.automatic(ca.seats, target, unlock, new, name, 1)
            assert signed.call_count == 2
        assert all_seats.rejoin() == renewed
        for pair in (ab, bc, ca):
            assert q.head(pair.call("read")) == renewed
        view = c.observe(target, unlock, name)
        assert view["journal"] == {"2": c.REQUEST}
        assert len(view["checkpoint"]["approvals"]) == 2
        report = (discovered, view["chain"], view["checkpoint"]["statement"]["issued_at"], renewed)
    elif stage == "stop":
        # The second worker is absent too. Locate its committed result only
        # through the voters. Acknowledge STOP on two stores, then lose power.
        recovered = all_seats.rejoin()
        assert bc.call("stop") is True
        report = (recovered,)
    elif stage == "interrupt":
        image = all_seats.call("read")
        # Kill this supervisor immediately after exactly one TEST approval.
        lab.interrupt(ab.seats, root / "initial", unlock, q.head(image), "crash")
        raise AssertionError("fault injection did not interrupt the supervisor")
    elif stage in ("check-stop", "check-claim"):
        with patch.object(c.history, "_sign", side_effect=AssertionError("unexpected signing")):
            for pair in (ab, bc, ca, all_seats):
                held(pair.call, "read")
                held(pair.rejoin)
            held(s.replace, links, root / "never", unlock, "unavailable", "replacement-3")
            assert not (root / "never").exists()
            if stage == "check-claim":
                assert c.read(root / "initial/guard/anchor.json")["anchor"]["phase"] == "claimed"
                assert all_seats.call("stop") is True
        report = (stage,)
    else:
        raise AssertionError("unknown test stage")
    result.send(report)
    # No orderly exit and no in-process cleanup on the recovery path.
    signal.pause()


def spawn(stack, operation, *args):
    process = ctx.Process(target=operation, args=args)
    process.start()
    stack.callback(lab.Fixture.reap, process)
    return process


def receive(channel, timeout):
    if not channel.poll(timeout):
        raise TimeoutError("cold TEST boot did not report")
    return channel.recv()


def boot(root, keys, stage, stopped=(), claimed=()):
    with ExitStack() as stack:
        def pipe():
            ends = ctx.Pipe(duplex=False)
            for end in ends:
                stack.callback(end.close)
            return ends

        workers = []
        for i in range(3):
            read, send = pipe()
            receive_end, write = pipe()
            startup, notify = pipe()
            proc = spawn(stack, voter, root, i, keys[i], read, write, notify)
            read.close()
            write.close()
            notify.close()
            workers.append((proc, send, receive_end, startup))
        links = []
        for i, (_, send, reader, startup) in enumerate(workers):
            scope, stop, claim = receive(startup, 35)
            assert stop == (i in stopped) and claim == (i in claimed)
            links.append(q.Link(i, scope, send, reader))
        response, output = pipe()
        control = spawn(stack, supervise, root, keys[3], links, stage, output)
        output.close()
        if stage == "interrupt":
            control.join(45)
            assert control.exitcode == -signal.SIGKILL
            answer = None
        else:
            answer = receive(response, 80)
            control.kill()
        for proc, *_ in workers:
            proc.kill()
        for proc in [control] + [row[0] for row in workers]:
            proc.join(10)
            assert proc.exitcode == -signal.SIGKILL
        return answer


def trial(interrupt):
    with TemporaryDirectory(dir="/tmp") as scratch, ExitStack() as stack:
        root = Path(scratch)
        keys = tuple(secrets.token_bytes(32) for _ in range(4))
        start = spawn(stack, provision, root, keys)
        start.join(40)
        assert start.exitcode == 0
        if interrupt:
            boot(root, keys, "interrupt")
            boot(root, keys, "check-claim", claimed=(0, 1))
            boot(root, keys, "check-stop", claimed=(0, 1), stopped=(0, 1, 2))
            print("PASS lost first approval, two durable claims, no retry and STOP after another cold start")
        else:
            tip, chain, issued = boot(root, keys, "initial")
            (root / "initial").rename(root / "retired")
            old, recovered, renewed, new = boot(root, keys, "reconstruct")
            assert tip == old and chain == recovered and issued < renewed
            (root / "fresh").rename(root / "second-offline")
            assert boot(root, keys, "stop") == (new,)
            boot(root, keys, "check-stop", stopped=(1, 2))
            print("PASS three rotating pairs, original journal, two retired denials, timed renewal and durable STOP")


if __name__ == "__main__":
    if len(sys.argv) != 1 or not __debug__:
        raise SystemExit("This fixed disposable test takes no input")
    os.umask(0o077)
    trial(False)
    trial(True)
    print("PASS 7 supervisor boots and 21 voter boots, two separate disposable histories, one physical host")
