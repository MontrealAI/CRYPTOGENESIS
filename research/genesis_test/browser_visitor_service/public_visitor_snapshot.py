"""Source-only disposable TEST public proof projection; no operator or network I/O."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from re import fullmatch
from time import time

from cryptogenesis import history
from cryptogenesis.codec import canonical, loads
from public_visitor_admission import digest, require
from public_visitor_application import H, raw_cid


class PublicVisitorSnapshot:
    """Accept one atomic read of certified parts; return only a feed and its CID closure."""
    def __init__(self, *, scope, expected_scope_sha256, stock_reader, read_certified,
                 enabled=False):
        require(enabled is True and type(scope) is dict and set(scope) == {
            "mode", "chain", "witness_pin", "genesis_sha256", "reader_sha256",
            "floor_height", "floor_tip", "floor_head"})
        require(scope["mode"] == "disposable-public-snapshot-v1"
                and digest(scope) == expected_scope_sha256
                and type(scope["chain"]) is str and scope["chain"]
                and type(scope["floor_height"]) is int and scope["floor_height"] > 0
                and all(type(scope[k]) is str and H.fullmatch(scope[k]) for k in (
                    "genesis_sha256", "reader_sha256", "floor_head"))
                and all(type(scope[k]) is str and fullmatch(r"[a-f0-9]{96}:[a-f0-9]{96}", scope[k])
                        for k in ("witness_pin", "floor_tip")))
        path = Path(stock_reader)
        source = path.read_bytes()
        require(sha256(source).hexdigest() == scope["reader_sha256"])
        spec = spec_from_file_location("pinned_public_snapshot_reader", path)
        reader = module_from_spec(spec)
        # Execute the exact verified bytes, not a re-read of a mutable pathname.
        exec(compile(source, str(path), "exec"), reader.__dict__)
        self.scope = dict(scope)
        self.reader = reader
        self.read_certified = read_certified

    def __call__(self):
        feed, objects, _ = self._verify_capture(self.read_certified(), fresh=True)
        return feed, objects

    def _verify_capture(self, raw, *, fresh):
        fields = ("seals", "receipts", "checkpoints")
        require(type(raw) is dict and set(raw) == {"profile", *fields}
                and type(raw["profile"]) is bytes
                and all(type(raw[k]) is tuple and all(type(x) is bytes for x in raw[k])
                        for k in fields))
        s = self.scope
        n = len(raw["seals"])
        require(n >= s["floor_height"] and all(len(raw[k]) == n for k in fields))
        profile = loads(raw["profile"])
        require(type(profile) is dict and set(profile) == {"genesis", "chain", "policy", "pin"})
        data = self.reader.decode_parts(raw)
        require(set(data) == {"genesis", "chain", "policy", "pin", *fields}
                and data["chain"] == s["chain"] and data["pin"] == s["witness_pin"]
                and digest(data["genesis"]) == s["genesis_sha256"])
        def pack(value, allowed):
            return canonical(value, max_bytes=allowed)
        receipt = self.reader.Reader(data, dict(chain=s["chain"], pin=s["witness_pin"], height=n,
                           head=digest(data["checkpoints"][-1]),
                           tip=data["checkpoints"][-1]["statement"]["block_id"]))
        at = s["floor_height"] - 1
        require(digest(data["checkpoints"][at]) == s["floor_head"]
                and receipt.rows[at]["receipt"]["block_hash"] == s["floor_tip"])
        statement = data["checkpoints"][-1]["statement"]
        if fresh:
            history.authenticate(data["policy"], s["witness_pin"], data["checkpoints"][-1],
                                 at_unix=int(time()), minimum_height=n, backend=self.reader.c)

        objects = {}

        def put(payload):
            cid = raw_cid(payload)
            objects[cid] = payload
            return cid

        # Project from decoded fields; never forward the source mapping, its metadata,
        # its formatting, paths, or a caller-supplied content directory.
        p = put(canonical({k: data[k] for k in ("genesis", "chain", "policy", "pin")}))
        previous = None
        for i in range(n):
            d = {k: put(pack(data[k][i], receipt.current.round_envelope_budget))
                 for k in fields}
            previous = put(canonical(dict(d, schema="node-native-chunk-1", height=i + 1,
                                          profile=p, previous=previous)))
        return canonical(dict(schema="node-native-feed-2", entries=[
            dict(chain=s["chain"], height=n, cid=previous, tip=receipt.current.tip,
                 ids=receipt.rows[-1]["ids"])])), objects, (
                     tuple(row["receipt"]["block_hash"] for row in receipt.rows),
                     statement["issued_at"], statement["valid_until"])
