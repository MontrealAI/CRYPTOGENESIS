"""Three same-height H5 witness renewals. Offline TEST only, no operating inputs."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace


HERE = Path(__file__).resolve().parent
PUBLIC = Path("test-public-parts.json")


def need(ok, reason):
    if not ok:
        raise AssertionError(reason)


def load(build):
    sys.path.insert(0, str(HERE))
    import lab_ledger as f
    from build_candidate import names, read
    from check_build import EXPECTED

    overlay = build / "overlay"
    manifest = json.loads(read(build / "candidate.json", EXPECTED))
    need(manifest["live"] is False and manifest["signing"] is False and
         names(overlay) == set(manifest["files"]), "inactive build required")
    for name, digest in manifest["files"].items():
        read(overlay / name, digest)
    sys.path.insert(0, str(overlay))
    import community_publication as pub
    need(Path(pub.__file__) == overlay / "community_publication.py", "unverified publication")
    return f, pub


def produce(f, pub):
    from feed_lab import Channel, Frames
    from check_renewed_cold import saved_reader
    from check_tip_renewal import refused

    lab = f.Lab()
    original = lab.payload()
    channel = Channel(pub, lab, original, Path.cwd())
    first = f.port.Reader(f.port.decode_parts(original), lab.reader_pins())
    txid, = first.rows[-1]["ids"]
    versions, pins = [original], [lab.reader_pins()]
    for turn in range(3):
        before = versions[-1]
        old = f.port.loads(before["checkpoints"][-1])
        previous = old["statement"]
        latest = lab.renew()
        current = lab.payload()
        cp = f.port.loads(current["checkpoints"][-1])
        statement = cp["statement"]
        now = channel.window.guard()
        need(previous["issued_at"] < statement["issued_at"] <= now < previous["valid_until"]
             and statement["valid_until"] > max(previous["valid_until"], channel.window.stop),
             "interrupted or short witness interval")
        block = f.port.decode_parts(before)["seals"][-1]["native_block"]
        fresh = pub.renewed_receipts(lab.head, old, cp, block, [txid],
                                     before["receipts"][-1].encode(), now, profile=lab._profile)
        need(current == dict(before, checkpoints=[*before["checkpoints"][:-1], f.wire(cp)],
                             receipts=[*before["receipts"][:-1], f.wire(fresh)]),
             "only the checkpoint and its embedded settlement may change")
        if not turn:
            channel.publish()
            old_view = channel.view.snapshot()
            feed, objects = old_view
            entry = channel.publisher.entry
            chunk = pub.parse(objects[entry["cid"]])
            view = saved_reader(f, channel, lab, "start")
        else:
            # Review the candidate in memory without mutating either live-facing class.
            # Both ordinary APIs must still refuse a second same-height delivery.
            refused("public scope refused", lambda: channel.publish())
            delta = {}
            for key in ("receipts", "checkpoints"):
                raw = current[key][-1].encode()
                chunk[key] = pub.raw_cid(raw)
                delta[chunk[key]] = raw
            raw = pub.encode(chunk)
            link = pub.raw_cid(raw)
            delta[link] = raw
            candidate = dict(entry, cid=link)
            packet = pub.encode(dict(schema="node-native-feed-2", entries=[candidate]))
            refused("public scope refused", lambda: pub.send(Frames(channel.view), packet, delta))
            need(channel.view.snapshot() is old_view and channel.publisher.entry == entry
                 and channel.fetch() == versions[1], "append-only view changed")
            preview = SimpleNamespace(pub=pub, fetch=lambda: current,
                                      publisher=SimpleNamespace(entry=candidate,
                                                                objects={**objects, **delta}))
            prior = view
            view = saved_reader(f, preview, lab, "renew", prior["chunks"][-1]["link"])
            saved_reader(f, preview, lab, "reload", link, prior)
        versions.append(current)
        pins.append(latest)
    need(not channel.exchanges and not channel.budget
         and channel.original == sha256(channel.path.read_bytes()).hexdigest(), "unexpected dispatch")
    with PUBLIC.open("x", encoding="ascii") as stream:
        json.dump(versions, stream)
        stream.flush()
        os.fsync(stream.fileno())
    return dict(pins=pins, txid=txid, state=lab.head.state_commitment(),
                public=sha256(PUBLIC.read_bytes()).hexdigest())


def replay(f, commitments):
    from check_tip_renewal import refused

    raw = PUBLIC.read_bytes()
    need(sha256(raw).hexdigest() == commitments["public"], "changed history")
    versions = json.loads(raw)
    pins, txid = commitments["pins"], commitments["txid"]
    need(len(versions) == len(pins) == 4, "missing renewal")
    previous, digests = None, set()
    for i, (parts, pin) in enumerate(zip(versions, pins, strict=True)):
        data = f.port.decode_parts(parts)
        reader = f.port.Reader(data, pin)
        row = reader.rows[-1]
        anchor, _ = f.history.authenticate(data["policy"], data["pin"], reader.last, backend=f.c,
                                           at_unix=int(time.time()), minimum_height=5,
                                           previous=previous)
        need(previous is None or (anchor["issued_at"] > previous["issued_at"] and
             anchor == dict(previous, issued_at=anchor["issued_at"])), "not a strict extension")
        previous = anchor
        payment = f.port.payment_receipt(parts, pin, txid)
        need(payment["amount"] == 7 and payment["fee"] == 9 and payment["height"] == 5
             and payment["signed"] >= 3 and row["ids"] == [txid]
             and row["settlements"] == [payment["settlement"]]
             and reader.current.state_commitment() == commitments["state"]
             and all(sum(a[0] for a in r["accounts"].values()) == 10000 for r in reader.rows),
             "payment or certified state changed")
        digests.add(payment["settlement"])
        if not i:
            first_payment, first_rows = payment, reader.rows
            continue
        need(parts["seals"] == versions[0]["seals"] and first_rows[:-1] == reader.rows[:-1]
             and row == dict(first_rows[-1], settlements=row["settlements"])
             and payment == dict(first_payment, settlement=payment["settlement"]),
             "changed certified transaction or ancestors")
        stale = dict(data, receipts=f.port.decode_parts(versions[i-1])["receipts"])
        refused("Receipt differs", lambda: f.port.Reader(stale, pin))
        refused("Wrong checkpoint", lambda: f.port.Reader(data, pins[i-1]))
        refused("Wrong checkpoint", lambda: f.port.payment_receipt(parts, pins[i-1], txid))
    need(len(digests) == 4, "missing updated receipt")
    print("PASS H5 native cold replay, three signed renewals, four settlement digests,"
          " one unchanged 7 TEST payment, 9 fee, 10000 TEST, stale pins and receipts refused")
    print("PASS H5 append-only publisher and receiver refused repeat delivery,"
          " five JS saved-floor reads on isolated views, two rollbacks refused, no relay calls")


def main(build, site):
    env = {"PATH": os.environ["PATH"], "FIXTURE_RUNTIME": str(site / "runtime")}
    for provider in ("CRYPTOGENESIS_BUNDLED_LIBCRYPTO", "CRYPTOGENESIS_LIBSODIUM"):
        if provider in os.environ:
            env[provider] = os.environ[provider]
    with tempfile.TemporaryDirectory() as work:
        cmd = [sys.executable, "-ISB", str(Path(__file__).resolve())]
        supplied = subprocess.run([*cmd, "--produce", str(build)], cwd=work, env=env,
                                  stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                  timeout=240, check=True).stdout
        subprocess.run([*cmd, "--replay", str(build)], cwd=work, env=env, input=supplied,
                       timeout=240, check=True)


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 3:
        raise SystemExit("usage: check_h5_extensions.py BUILD SITE")
    if sys.argv[1] in {"--produce", "--replay"}:
        fixture, publisher = load(Path(sys.argv[2]).resolve(strict=True))
        if sys.argv[1] == "--produce":
            print(json.dumps(produce(fixture, publisher)))
        else:
            replay(fixture, json.load(sys.stdin))
    else:
        main(*(Path(arg).resolve(strict=True) for arg in sys.argv[1:]))
