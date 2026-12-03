"""Write-once sparse Merkle archive for opt-in valueless commission histories."""

from hashlib import sha256
from collections import ChainMap
from contextlib import contextmanager
from copy import copy, deepcopy
from pathlib import Path
import re

from .codec import canonical
from .ledger import LedgerError, _integer, _object

PROFILE = "sov-sparse-commission-archive-v1"
FIELD = "commission_archive"
_HEX = re.compile(r"[0-9a-f]{64}\Z")
_PREFIX = b"SOV/valueless-commission-archive/v1\0"


def _hash(data):
    return sha256(_PREFIX + data).digest()


def branch(left, right):
    return _hash(b"B" + left + right)


EMPTY = [_hash(b"E")]
for _ in range(256):
    EMPTY.append(branch(EMPTY[-1], EMPTY[-1]))


def init():
    return {"root": EMPTY[256].hex(), "issued": 0, "settled": 0}


def key(kind, identity):
    return _hash(b"K" + canonical([kind, identity]))


def leaf(path_key, value):
    return _hash(b"L" + path_key + canonical(value))


def _levels(proof):
    if type(proof) is not list or len(proof) > 256:
        raise LedgerError("invalid archive inclusion path")
    previous = -1
    levels = {}
    for row in proof:
        if type(row) is not list or len(row) != 2:
            raise LedgerError("invalid archive branch")
        level = _integer(row[0], previous + 1, 255, "archive level")
        if type(row[1]) is not str or not _HEX.fullmatch(row[1]):
            raise LedgerError("invalid archive hash")
        sibling = bytes.fromhex(row[1])
        if sibling == EMPTY[level]:
            raise LedgerError("archive proofs omit default siblings")
        levels[level] = sibling
        previous = level
    return levels


def _root(path_key, node, levels):
    position = int.from_bytes(path_key, "big")
    for level in range(256):
        sibling = levels.get(level, EMPTY[level])
        node = branch(sibling, node) if (position >> level) & 1 else branch(node, sibling)
    return node.hex()


def insert(root, records, paths):
    if type(paths) is not list or len(paths) != len(records):
        raise LedgerError("supply one nonmembership path per distinct archive record")
    for (kind, identity, value), path in zip(records, paths):
        path_key = key(kind, identity)
        levels = _levels(path)
        if _root(path_key, EMPTY[0], levels) != root:
            raise LedgerError("archive value already used or proof differs from the certified archive")
        root = _root(path_key, leaf(path_key, value), levels)
    return root


def opening(payload):
    # The parent and paths authenticate inclusion in this history; the archive
    # leaf commits the economic terms shared by the prepared and signed order.
    return {k: v for k, v in payload.items() if k not in ("archive_paths", "parent")}


def opening_records(payload):
    summary = opening(payload)
    return [("job", payload["job"], summary), ("work", payload["work_id"], payload["job"])]


def closed_record(order, claim, reviewers, height):
    return {**order, "artifact": claim["artifact"], "evidence": claim["evidence"],
            "reward_height": height, "reviewers": sorted(reviewers)}


def returned_record(order, envelope, height):
    body = envelope["body"]
    fields = {"return_height": height, "resolution": body["kind"], "requested_by": body["actor"],
              "parent": body["payload"]["parent"], "return_approvals": sorted(envelope["approvals"])}
    if body["kind"] == "cancel_instrument":
        fields["reason"] = body["payload"]["reason"]
    return {**order, **fields}


def closed_records(job, closed):
    return [("receipt", job, closed), ("content", closed["artifact"], job), ("content", closed["evidence"], job)]


def verify_receipt(job, record, path, root):
    path_key = key("receipt", job)
    if _root(path_key, leaf(path_key, record), _levels(path)) != root:
        raise LedgerError("archived receipt differs from its authenticated root")
    return deepcopy(record)


class Materializer:
    """Shared native-envelope projection for memory and durable archive indexes."""

    def receipt_path(self, job):
        # A nonmembership witness depends on the receipt key, not the future record.
        return self._write([("receipt", job, None)], preview=True)[0]

    def commission_payload(self, payload):
        return {**payload, "archive_paths": self._write(opening_records(payload), preview=True)}

    def reward_proof(self, body, order, reviewers, height):
        claim = body["payload"]
        closed = closed_record(order, claim, reviewers, height)
        return self._write(closed_records(claim["job"], closed), preview=True)

    def record(self, envelope, height):
        body = envelope["body"]
        payload = body["payload"]
        if body["kind"] in ("cancel_instrument", "refund_sponsored_work") and "receipt_path" in payload:
            job = payload["job"]
            closed = returned_record(self.orders[job], envelope, height)
            self._write([("receipt", job, closed)])
            self.orders[job] = closed
        if body["kind"] == "commission_instrument":
            for step in payload["steps"]:
                self.record({"body":{"kind":"commission_contribution","payload":step}, "approvals":envelope["approvals"]}, height)
        if body["kind"] == "commission_contribution":
            self._write(opening_records(payload))
            order = opening(payload)
            job = order.pop("job")
            self.orders[job] = {**order, "commission_height": height, "commissioners": sorted(envelope["approvals"])}
        if body["kind"] == "reward_contribution":
            job = payload["job"]
            closed = closed_record(self.orders[job], payload, envelope["proof"]["reviewers"], height)
            self._write(closed_records(job, closed))
            self.orders[job] = closed


class Index(Materializer):
    """Public materializer. Validators check all paths without retaining this optional index."""

    def __init__(self):
        self.nodes = {}
        self.orders = {}

    @property
    def root(self):
        return self.nodes.get((256, 0), EMPTY[256]).hex()

    def path(self, path_key):
        position = int.from_bytes(path_key, "big")
        path = []
        for level in range(256):
            sibling = self.nodes.get((level, (position >> level) ^ 1), EMPTY[level])
            if sibling != EMPTY[level]:
                path.append([level, sibling.hex()])
        return path

    @contextmanager
    def staged(self):
        staged = copy(self)
        staged.nodes = ChainMap({}, self.nodes)
        yield staged

    def _write(self, records, preview=False):
        paths, old = [], {}
        try:
            for kind, identity, value in records:
                path_key = key(kind, identity)
                position = int.from_bytes(path_key, "big")
                if (0, position) in self.nodes:
                    raise LedgerError("archive identity has already been used")
                paths.append(self.path(path_key))
                node = leaf(path_key, value)
                for level in range(257):
                    place = (level, position)
                    if place not in old:
                        old[place] = self.nodes.get(place)
                    self.nodes[place] = node
                    if level < 256:
                        sibling = self.nodes.get((level, position ^ 1), EMPTY[level])
                        node = branch(sibling, node) if position & 1 else branch(node, sibling)
                    position >>= 1
        except Exception:
            preview = True
            raise
        finally:
            if preview:
                for place, value in old.items():
                    if value is None:
                        self.nodes.pop(place, None)
                    else:
                        self.nodes[place] = value
        return paths

    def receipt(self, job):
        record = self.orders.get(job)
        if not record or not ({"reward_height", "return_height"} & record.keys()):
            raise LedgerError("terminal commission receipt absent")
        return {"record": deepcopy(record), "path": self.path(key("receipt", job))}

    verify_receipt = staticmethod(verify_receipt)

    @classmethod
    def from_seals(cls, seals, height, expected_root):
        from qualification.native_history import seal_reader
        read = seal_reader(Path(seals))
        index = cls()
        for h in range(1, height + 1):
            for envelope in read(h)["native_block"]["body"]["transactions"]:
                index.record(envelope, h)
        if index.root != expected_root:
            raise LedgerError("locally rebuilt archive differs from the certified monetary state")
        return index


def main():
    import argparse
    import json
    from . import wallet
    from qualification.native_history import NativeHistory, seal_reader

    parser = argparse.ArgumentParser(description="Export or verify a terminal native commission receipt.")
    commands = parser.add_subparsers(dest="action", required=True)
    export = commands.add_parser("receipt")
    export.add_argument("history", type=Path)
    export.add_argument("--pins", required=True, type=Path, help="independently obtained chain_id, height, block_id, state_root")
    verify = commands.add_parser("verify")
    verify.add_argument("packet", type=Path)
    verify.add_argument("--root", required=True, help="archive root obtained from the verified monetary checkpoint")
    for command in (export, verify):
        command.add_argument("--job", required=True)
    from . import commission_index
    derive = commands.add_parser("checkpoints", help="replay finality and export bounded archive checkpoints")
    derive.add_argument("history", type=Path)
    derive.add_argument("--pins", required=True, type=Path)
    derive.add_argument("--output", required=True, type=Path)
    sync = commands.add_parser("sync", help="advance a durable index to a trusted archive checkpoint")
    sync.add_argument("history", type=Path)
    sync.add_argument("--database", type=Path, required=True)
    sync.add_argument("--checkpoint", type=Path, required=True)
    lookup = commands.add_parser("lookup", help="export authenticated inclusion or absence from the durable index")
    lookup.add_argument("--database", type=Path, required=True)
    check = commands.add_parser("verify-lookup", help="independently verify an archive lookup")
    check.add_argument("packet", type=Path)
    for command in (lookup, check):
        command.add_argument("--kind", choices=commission_index.KINDS, required=True)
        command.add_argument("--identity", required=True)
        command.add_argument("--root", required=True)
    args = parser.parse_args()
    if args.action == "checkpoints":
        commission_index.checkpoints(args.history, wallet.read_json(args.pins), args.output)
        return
    if args.action == "sync":
        target = wallet.read_json(args.checkpoint)
        read = seal_reader(args.history / "seals")
        with commission_index.open_index(args.database) as stored:
            stored.extend(target, lambda height: read(height)["native_block"])
        print(json.dumps(target, sort_keys=True))
        return
    if args.action == "lookup":
        with commission_index.open_index(args.database) as stored:
            packet = stored.prove(args.kind, args.identity, args.root)
        print(json.dumps(packet, sort_keys=True))
        return
    if args.action == "verify-lookup":
        packet = wallet.read_json(args.packet)
        commission_index.verify(packet, args.kind, args.identity, args.root)
        print(json.dumps({"verified": True, "exists": packet["exists"], "root": args.root}, sort_keys=True))
        return
    if args.action == "verify":
        packet = wallet.read_json(args.packet)
        row = verify_receipt(args.job, packet["record"], packet["path"], args.root)
        print(json.dumps({"verified": True, "job": args.job, "root": args.root, "record": row}, sort_keys=True))
        return
    pins = wallet.read_json(args.pins)
    genesis = wallet.read_json(args.history / "genesis.json")
    history = NativeHistory(genesis, pins["chain_id"], seal_reader(args.history / "seals"), retain_blocks=False)
    chain, _ = history.advance(pins["height"], pins["block_id"])
    if chain.state_commitment() != pins["state_root"] or FIELD not in genesis:
        raise LedgerError("archive receipt export requires its enrolled pinned checkpoint")
    root = chain.state["omega_reserve"]["archive"]["root"]
    index = Index.from_seals(args.history / "seals", chain.height, root)
    packet = index.receipt(args.job)
    print(json.dumps({"job": args.job, "root": root, "pins": pins, **packet}, sort_keys=True))


if __name__ == "__main__":
    main()
