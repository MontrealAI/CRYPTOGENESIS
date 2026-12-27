"""Recover multiple LIGHT proof updates and replay the exported objects natively."""
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "browser_visitor_service" / "renewal_review")]
from check_continuity import Fixture
import light_continuity as journal
from public_view import LockedProjection, cid, encode
import port


def check(condition):
    if not condition:
        raise AssertionError("offline renewal projection")


def refused(call):
    try:
        call()
    except ValueError:
        return
    raise AssertionError("unexpected snapshot")


def inspect(view, payload):
    feed, objects = view.snapshot()
    doc = json.loads(feed)
    entry, = doc["entries"]
    check(feed == encode(dict(schema="node-native-feed-2", entries=[entry])))
    check(all(cid(value) == key for key, value in objects.items()))
    ids = ["seals", "receipts", "checkpoints"]
    result = {k: [] for k in ids}
    cursor = entry["cid"]
    for height in range(entry["height"], 0, -1):
        chunk = json.loads(objects[cursor])
        check(chunk["height"] == height and chunk["schema"] == "node-native-chunk-1")
        profile = objects[chunk["profile"]].decode()
        check(profile == result.setdefault("profile", profile))
        for key in ids:
            result[key].insert(0, objects[chunk[key]].decode())
        cursor = chunk["previous"]
    check(cursor is None and result == payload)
    # The trust values come from the separately authenticated test journal.
    data = port.decode_parts(result)
    cp = port.loads(payload["checkpoints"][-1])
    native = port.Reader(data, dict(chain=data["chain"], pin=data["pin"], height=len(payload["seals"]),
                                   tip=cp["statement"]["block_id"], head=port.digest(cp)))
    check(entry == dict(chain=data["chain"], height=native.current.height, tip=native.current.tip,
                        ids=native.rows[-1]["ids"], cid=entry["cid"]))
    objects.clear()
    check(view.snapshot()[1])
    return entry


def exercise(advances):
    case = Fixture()
    for _ in range(advances):
        case.advance()
    with case.review() as args, TemporaryDirectory() as tmp:
        path = Path(tmp)
        pin = args["scope"]
        original = args["payload"]
        view = LockedProjection(path, **args, current_pin=lambda: pin)
        entry = inspect(view, original)
        saved, ledger = [pin], [view.snapshot()]
        for number in (1, 2):
            observation = case.next()
            after = journal.event_pin(args["scope"], pin, observation)
            updated, summary = journal.append_locked(path, **args, previous=pin, observation=observation,
                                                      expected=after)
            check(summary["head"] == after and summary["renewals"] == number)
            pin = after
            refused(view.snapshot)
            check(view.refresh() == pin)
            current = inspect(view, updated)
            check(current["cid"] != entry["cid"] and current == dict(entry, cid=current["cid"]))
            snapshot = view.snapshot()
            old = ledger[-1][1]
            check(len(snapshot[1]) == len(old) + 3 and old.items() <= snapshot[1].items())
            saved.append(pin)
            ledger.append(snapshot)
            entry = current
        # Reopening uses the original source and the external final journal commitment only.
        reopened = LockedProjection(path, **args, current_pin=lambda: pin)
        check(reopened.snapshot() == ledger[-1])
        pin = saved[-2]
        refused(reopened.refresh)
        refused(reopened.snapshot)
        pin = saved[-1]
        check(reopened.refresh() == pin)
        check(reopened.snapshot() == ledger[-1])
        # STOP wins even when the prior read was successful.
        stopped = False
        def guard():
            return args["stop"] if stopped else args["guard"]()
        timed = LockedProjection(path, **dict(args, guard=guard), current_pin=lambda: pin)
        stopped = True
        refused(timed.snapshot)
        refused(timed.refresh)
        stopped = False
        refused(timed.refresh)
        # A change in the independently supplied authority during a read must suppress
        # the stale result even if the first check passed.
        anchors = iter([pin, saved[0]])
        changing = False
        def current():
            return next(anchors) if changing else pin
        moving = LockedProjection(path, **args, current_pin=current)
        changing = True
        refused(moving.snapshot)
        refused(moving.snapshot)
        # The approved clock cannot move backwards within this view.
        instant = args["guard"]()
        monotone = LockedProjection(path, **dict(args, guard=lambda: instant),
                                    current_pin=lambda: pin)
        instant -= 1
        refused(monotone.snapshot)
        instant += 1
        refused(monotone.refresh)
        print("PASS disposable H%d, two renewed publications, three new objects each, native replay,"
              " cold reopen, preserved prior objects, stale pin and STOP refused" % (5 + advances))


if __name__ == "__main__":
    os.umask(0o077)
    for count in range(4):
        exercise(count)
