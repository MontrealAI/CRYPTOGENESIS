"""Exercise the pinned inactive publisher and application with a disposable journal."""
from hashlib import sha256
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "browser_visitor_service" / "renewal_review")]
from check_continuity import Fixture, append
from check_renewed_cold import saved_reader
from feed_lab import Channel, Frames
from public_view import encode
from delivery import install_locked, recover_delivery, original_receipt, Reader, commitment, publish, change, LockedProjection


def check(value):
    if not value:
        raise AssertionError("disposable renewal delivery")


def refused(call):
    try:
        call()
    except (OSError, ValueError):
        return
    raise AssertionError("renewal should have been held")


def trial(root, f, pub):
    case = Fixture()
    lab = case.lab
    pipe = Channel(pub, lab, lab.payload(), root)
    lab.renew()
    pipe.publish()
    original = lab.floor.copy()
    retained = lab.payload()
    visitor = f.fresh()
    previous = None
    count = 0
    for height in (5, 6, 7):
        if height == 6:
            body = lab._registration(f.port.policy(visitor), 25)
            proof = f.wallet.sign_message(f.c, visitor, f.ledger.proof_message(body))
            grant = pipe.post("grant", f.wire(dict(body=body, proof=proof)))
        elif height == 7:
            tx = lab.head.transaction("transfer", lab.visitor, dict(to=lab.recipient, fee=9, amount=7))
            payment = pipe.post("pay", f.wire(f.signed(visitor, tx)))
        check(lab.head.height == height)
        prior = saved_reader(f, pipe, lab, "start" if height == 5 else "advance", previous)
        previous = pipe.publisher.entry["cid"]
        store = root / str(height)
        store.mkdir(mode=0o700)
        case.now = int(time.time())
        with case.review() as args:
            pin = args["scope"]
            def reopen():
                return LockedProjection(store, **args, current_pin=lambda: pin)
            source = reopen()
            def approval():
                # Independent native replay in this fixture, never from the incoming bytes.
                return commitment(approved.snapshot()[0])
            approved = reopen()
            reader = Reader(pipe.view.snapshot(), approval)
            for turn in (1, 2):
                old = reader.snapshot()
                check(old == pipe.view.snapshot())
                old_id = pipe.publisher.entry["ids"]
                state = lab.head.state_commitment()
                issued = lab._checkpoints[-1]["statement"]["issued_at"]
                while int(time.time()) <= max(issued, case.now):
                    time.sleep(0.03)
                case.now = int(time.time()) - 1
                event = case.next()
                payload, summary = append(store, args, pin, event)
                pin = summary["head"]
                refused(reader.snapshot)
                source.refresh()
                approved = reopen()
                expected = source.snapshot()
                check(expected == approved.snapshot())
                delta = change(old, (expected[0], {**old[1], **expected[1]}))

                def transport(feed, updates):
                    check(feed == expected[0] and updates == delta)
                    frames = Frames(reader)
                    ok = pub.send(frames, feed, updates)
                    check(not frames.queue)
                    return ok

                # The old append-only receiver must still reject a second publication.
                refused(lambda: pipe.deliver(expected[0], delta))
                check(pipe.view.snapshot() == old)
                if turn == 1:
                    # Corrupt one of three frames. No partial view may be visible.
                    staged = [commitment(old[0])]
                    bad = Reader(old, lambda: staged[0])
                    staged[0] = approval()
                    frames = Frames(bad)
                    frames.write(pub.encode(dict(feed=pub.parse(expected[0]), objects=sorted(delta))))
                    for k in sorted(delta):
                        frames.write(delta[k] + b" ")
                    refused(lambda: bad.receive(frames))
                    refused(bad.snapshot)
                    # Lose the acknowledgement after the public objects reached the peer.
                    def lost(feed, updates):
                        check(transport(feed, updates))
                        return False
                    refused(lambda: publish(pipe.publisher, source, lost))
                    check(pipe.publisher.entry["cid"] == previous)
                    # Under the test lock reconstruct both sides using only current commitments.
                    source = reopen()
                    check(source.snapshot() == expected and reader.snapshot()[0] == expected[0])
                    refused(lambda: recover_delivery(pipe.publisher, source, lambda: old))
                    check(recover_delivery(pipe.publisher, source, reader.snapshot) == approval())
                else:
                    check(publish(pipe.publisher, source, transport) == approval())
                check(old[1].items() <= reader.snapshot()[1].items())
                # The ordinary H+1 channel resumes only after exact agreement.
                install_locked(pipe.publisher, reader, pipe.view)
                check(pipe.publisher.objects == pipe.view.snapshot()[1])
                lab._checkpoints[-1] = event["checkpoint"]
                lab._receipts[-1] = [event["receipt"]]
                check(pipe.fetch() == lab.payload() == payload and lab.floor == original)
                replay = f.port.Reader(f.port.decode_parts(pipe.fetch()), lab.reader_pins())
                check(replay.current.state_commitment() == state and replay.rows[-1]["ids"] == old_id)
                check(sum(x[0] for x in replay.rows[-1]["accounts"].values()) == 10000)
                current = saved_reader(f, pipe, lab, "renew", previous)
                previous = pipe.publisher.entry["cid"]
                saved_reader(f, pipe, lab, "reload", previous, rollback=prior)
                prior = current
                count += 1
            print("PASS H%d two successive renewals, three new objects each, lost ACK readback, "
                  "bad frame refused, cold reader and rollback check" % height)
    check(len(pipe.exchanges) == 2 and count == 6 and len(pipe.budget) == 2)
    check(replay.rows[-2]["ids"] == [grant] and replay.rows[-1]["ids"] == [payment])
    check(replay.rows[-1]["accounts"][lab.visitor] == [9, 1])
    refused(lambda: lab.payment(payment))
    actual = pipe.fetch()
    paid = original_receipt(f.port, actual, retained, original, payment)
    check(paid["settlement"] == summary["digest"] and paid["amount"] == 7 and paid["fee"] == 9)
    refused(lambda: original_receipt(f.port, actual, retained, dict(original, head="0"*64), payment))
    check(actual == pipe.fetch() and lab.floor == original)
    print("PASS H5 trust point retained, renewed history and original-anchor H7 receipts agree")
    print("PASS disposable H7, one grant, one payment, 9 TEST remaining, 10000 conserved, 12 approvals")
    print("Disposable final history SHA-256", sha256(encode(pipe.fetch())).hexdigest())
    case.now = case.stop
    refused(reader.snapshot)
    pipe.close()
    check(pipe.api.handle("GET", "/feed/"+pipe.api.room, host=pipe.api.host)[0] == 503)
    print("PASS STOP. No live data, deployment or retry.")


if __name__ == "__main__":
    os.umask(0o077)
    import lab_ledger as f
    sys.path[:0] = [str(HERE.parent / name) for name in ("rc5_simultaneous_visitors", "light_replay_display")]
    from receipt_recovery import build
    baseline = Path(sys.argv[1]).resolve(strict=True)
    with TemporaryDirectory() as temp:
        before = Path.cwd()
        try:
            os.chdir(temp)
            home = Path(temp)
            bundle = home / "build"
            bundle.mkdir(mode=0o700)
            check(build(baseline, bundle) == "577594b871e18d67d7ac1231576a5564079c04d255d1afe93a118d4a1ba0164e")
            sys.path.insert(0, str(bundle / "overlay"))
            import community_publication as pub
            check(Path(pub.__file__) == bundle / "overlay" / "community_publication.py")
            trial(home, f, pub)
        finally:
            os.chdir(before)
