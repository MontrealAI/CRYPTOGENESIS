"""Native disposable test; no network, operator services, or persisted keys."""
import os
from pathlib import Path
import sys

from cryptogenesis.codec import canonical, loads
from public_visitor_admission import digest
from public_visitor_application import raw_cid
from public_visitor_snapshot import PublicVisitorSnapshot

assert os.environ.get("DISPOSABLE_PUBLIC_SNAPSHOT") == "1"
web = Path(os.environ["STOCK"]) / "candidate" / "web"
fixture_src = Path(os.environ["BASE_SOURCE_DIR"]) / "research/genesis_test/browser_return/exercise.py"
sys.argv[:] = [sys.argv[0], str(web)]
exec(compile(fixture_src.read_text().split("with subprocess.Popen")[0], str(fixture_src), "exec"))

def captures():
    source = parts()
    return {k: v.encode() if k == "profile" else tuple(x.encode() for x in v)
            for k, v in source.items()}

def refused(action):
    try:
        action()
    except (ValueError, TypeError, KeyError):
        return
    raise AssertionError("Unexpected publication")

scope = dict(mode="disposable-public-snapshot-v1", chain=initial.chain_id,
             witness_pin=pin, genesis_sha256=digest(genesis), reader_sha256=sha256((web/"port.py").read_bytes()).hexdigest(),
             floor_height=pins["height"], floor_tip=pins["tip"], floor_head=pins["head"])
def setup(source, profile=scope, **kw):
    return PublicVisitorSnapshot(scope=profile, expected_scope_sha256=digest(profile),
                                 read_certified=source, stock_reader=web/"port.py", **kw)
refused(lambda: setup(captures))
refused(lambda: setup(captures, dict(scope, reader_sha256="f"*64), enabled=True))
refused(lambda: setup(captures, dict(scope, floor_tip="f"*64), enabled=True)())
refused(lambda: setup(captures, dict(scope, genesis_sha256="f"*64), enabled=True)())
producer = setup(captures, enabled=True)

def validate(feeds, count):
    feed, objects = feeds
    item, = loads(feed)["entries"]
    addr, reached = item["cid"], set()
    assert item["height"] == count and item["tip"] == fixture.ledger.tip
    for i in range(count, 0, -1):
        reached.add(addr)
        chunk = loads(objects[addr])
        assert set(chunk) == {"schema", "height", "profile", "previous", "seals", "receipts", "checkpoints"}
        assert chunk["height"] == i
        reached.update(chunk[k] for k in ("profile","seals","receipts","checkpoints"))
        addr = chunk["previous"]
    assert addr is None and reached == objects.keys()
    for cid, obj in objects.items():
        assert raw_cid(obj) == cid and b"PRIVATE-ONLY-SENTINEL" not in obj
    return item, objects

before = captures()
one, objects1 = validate(producer(), 1)
rows.append(include(sign("bob", "alice", 5)))
latest = captures()
two, objects2 = validate(producer(), 2)
assert two["cid"] != one["cid"] and objects1.items() <= objects2.items()
assert len(two["ids"]) == 1 and sum(a["balance"] for a in fixture.ledger.state["accounts"].values()) == 10000
refused(lambda: setup(lambda: dict(latest, operator=b"PRIVATE-ONLY-SENTINEL"), enabled=True)())
pro = loads(latest["profile"])
refused(lambda: setup(lambda: dict(latest, profile=canonical(dict(pro, journal="PRIVATE-ONLY-SENTINEL"))), enabled=True)())
refused(lambda: setup(lambda: dict(latest, receipts=before["receipts"]), enabled=True)())
refused(lambda: setup(lambda: dict(latest, seals=tuple(reversed(latest["seals"]))), enabled=True)())
for collection in ("seals", "checkpoints"):
    first, second = latest[collection]
    extra = canonical(dict(loads(second), operator="PRIVATE-ONLY-SENTINEL"), max_bytes=3145728)
    refused(lambda: setup(lambda: dict(latest, **{collection: (first, extra)}), enabled=True)())
wrong_receipts = (latest["receipts"][0], canonical([]))
refused(lambda: setup(lambda: dict(latest, receipts=wrong_receipts), enabled=True)())
def rolling():
    # One captured generation remains self-consistent if the source advances immediately after returning it.
    rolling.calls += 1
    return latest if rolling.calls == 1 else captures()
rolling.calls = 0
rows.append(include(sign("alice", "bob", 3)))
read_once = setup(rolling, enabled=True)
assert read_once()[0] == canonical(dict(schema="node-native-feed-2", entries=[two]))
assert rolling.calls == 1
validate(producer(), 3)
# Refuse an expired but otherwise authentic source as a *current* feed.
namespace = sys.modules[PublicVisitorSnapshot.__module__]
now = namespace.time
try:
    namespace.time = lambda: loads(latest["checkpoints"][-1])["statement"]["valid_until"] + 1
    refused(lambda: setup(lambda: latest, enabled=True)())
finally:
    namespace.time = now
print(f"PASS native disposable snapshot H1–H3, one read, exact CID reachability, fresh proof only; H2 objects={len(objects2)} bytes={sum(map(len,objects2.values()))}")
