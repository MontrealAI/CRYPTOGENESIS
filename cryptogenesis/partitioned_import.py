"""Resume an account/application projection from independently pinned native pages."""

from argparse import ArgumentParser
from copy import deepcopy
from pathlib import Path
import json

from . import history, native_accounts, state_pages, wallet
from .codec import digest
from .ledger import _integer, _object
from .partitioned_state import EMPTY, MAX_ROWS, OPEN_SHARDS, PartitionedState, verify
from qualification.checkpoint_sync import HEAD_FIELDS, SCHEMA, page_name

_BUCKETS = {"accounts": "balance", "contracts": "balance", "jobs": "escrow", "evm": "balance"}


def import_slice(store, package, genesis, pin, fetch, *, max_records=MAX_ROWS):
    """Authenticate each imported page, checkpoint the cursor in the shard commit."""
    _integer(max_records, 1, MAX_ROWS, "record budget")
    _object(pin, HEAD_FIELDS, "independently trusted native head")
    _integer(pin["height"], 1, label="certified native height")
    for field in HEAD_FIELDS - {"height"}:
        history._commitment(pin[field], field)
    _object(package, {"schema", "head", "index"}, "native state manifest")
    index = package["index"]
    if (genesis.get("launch_profile") != "pq-only-valueless-v1"
            or digest("genesis", genesis) != pin["chain_id"] or package["schema"] != SCHEMA
            or package["head"] != pin or state_pages.root(index) != pin["state_root"]):
        raise ValueError("projection needs the exact pinned valueless native snapshot and genesis")
    supply = sum(_integer(record["balance"], label="genesis balance") for record in genesis["accounts"].values())
    layout = state_pages.layout(index)
    cursor = store.cursor()
    if cursor is not None and cursor["head"] != pin:
        raise ValueError("cannot resume projection from a different native checkpoint")
    before = store.root()
    if cursor is None:
        if before != EMPTY[256].hex():
            raise ValueError("native migration needs an empty or matching resumable store")
        cursor = {"head": pin, "page": 0, "row": 0, "previous": "", "counts": {},
                  "buckets": {key: 0 for key in _BUCKETS}, "complete": False}
        if "account_tree" in index:
            cursor["subtree"] = ""
        expected_cursor = None
    else:
        expected_cursor = deepcopy(cursor)
    if cursor["complete"]:
        return {"cursor": cursor, "root": before}
    pages = index["pages"]
    totals = {name: count for name, _, count in layout}
    totals["accounts"] = index["count"]
    processed = 0

    def append(section, chunk):
        nonlocal before, expected_cursor, processed
        rows = []
        for identity, record in chunk:
            rows.append((section, identity, record))
            if section in _BUCKETS:
                cursor["buckets"][section] += _integer(record[_BUCKETS[section]], label="native custody")
        processed += len(rows)
        cursor["counts"][section] = cursor["counts"].get(section, 0) + len(rows)
        if cursor["counts"][section] > totals[section]:
            raise ValueError("native projection exceeds its committed section count")
        if cursor.get("subtree") is None and cursor["page"] == len(pages):
            if (sum(cursor["buckets"].values()) != supply
                    or any(cursor["counts"].get(name, 0) != count for name, count in totals.items())):
                raise ValueError("native projection failed supply or section-count reconciliation")
            cursor["complete"] = True
        before = store.append(rows, before, cursor=expected_cursor, next_cursor=cursor)
        expected_cursor = deepcopy(cursor)

    if cursor.get("subtree") is not None:
        for prefix, bucket, following in native_accounts.buckets_from(index["account_tree"], cursor["subtree"], fetch):
            while True:
                offset = cursor["row"]
                chunk = bucket[offset:offset + min(OPEN_SHARDS, max_records - processed)]
                if not chunk:
                    raise ValueError("invalid native account bucket cursor")
                end = offset + len(chunk)
                finished = end == len(bucket)
                cursor["row"] = 0 if finished else end
                cursor["subtree"] = following if finished else prefix
                if finished and following is None and cursor["counts"].get("accounts", 0) + len(chunk) != index["count"]:
                    raise ValueError("native account tree differs from its committed population")
                append("accounts", chunk)
                if processed == max_records:
                    return {"cursor": cursor, "root": before}
                if finished:
                    break
    first = 0
    for section, size, count in layout:
        length = (count + size - 1) // size
        while first <= cursor["page"] < first + length and processed < max_records:
            position, row = cursor["page"], cursor["row"]
            page = fetch(pages[position])
            if (type(page) is not list or len(page) != min(size, count - (position - first) * size)
                    or state_pages.page_digest(page) != pages[position]):
                raise ValueError("native projection page differs from its authenticated manifest")
            chunk = page[row:row + min(OPEN_SHARDS, max_records - processed)]
            if not chunk:
                raise ValueError("invalid or truncated native page cursor")
            for entry in chunk:
                if type(entry) is not list or len(entry) != 2 or type(entry[0]) is not str:
                    raise ValueError("invalid partitioned migration row")
                identity, record = entry
                if identity <= cursor["previous"] or type(record) is not dict:
                    raise ValueError("invalid or out-of-order native section record")
                cursor["previous"] = identity
            cursor["row"] += len(chunk)
            if cursor["row"] == len(page):
                cursor["page"], cursor["row"] = position + 1, 0
                if cursor["page"] == first + length:
                    cursor["previous"] = ""
            append(section, chunk)
        first += length
        if processed == max_records:
            break
    return {"cursor": cursor, "root": before}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    migrate = sub.add_parser("import", help="import one bounded slice from a certified valueless snapshot")
    migrate.add_argument("directory", type=Path)
    migrate.add_argument("--snapshot", type=Path, required=True)
    migrate.add_argument("--genesis", type=Path, required=True)
    migrate.add_argument("--pins", type=Path, required=True, help="independently trusted chain_id, height, block_id, state_root")
    migrate.add_argument("--bits", type=int, default=4, help="physical partition prefix width")
    migrate.add_argument("--max-records", type=int, default=MAX_ROWS)
    motion = sub.add_parser("propose-reservation", help="prepare an unsigned native storage expansion for enrolled reviewers")
    motion.add_argument("--history", type=Path, required=True)
    motion.add_argument("--pins", type=Path, required=True)
    motion.add_argument("--pages", type=int, required=True)
    motion.add_argument("--reserved-bytes", type=int, required=True)
    motion.add_argument("--source", required=True)
    motion.add_argument("--dependencies", required=True, help="reviewed dependency commitment")
    motion.add_argument("--evidence", required=True, help="reviewed qualification commitment")
    export = sub.add_parser("proof", help="export a record or absence from a completed projection")
    discover = sub.add_parser("discover", help="page through one section at an externally retained projection root")
    discover.add_argument("directory", type=Path)
    discover.add_argument("--section", required=True)
    discover.add_argument("--root", required=True)
    discover.add_argument("--slot", type=int, default=0)
    discover.add_argument("--after", default="")
    discover.add_argument("--limit", type=int, default=32)
    check = sub.add_parser("verify")
    export.add_argument("directory", type=Path)
    check.add_argument("packet", type=Path)
    for command in (export, check):
        command.add_argument("--root", required=True, help="independently reproduced projection root")
        command.add_argument("--section", required=True)
        command.add_argument("--identity", required=True)
    args = parser.parse_args(argv)
    if args.command == "propose-reservation":
        from . import application_storage
        from qualification.checkpoint_sync import state_head
        from qualification.native_history import NativeHistory, seal_reader

        pins = wallet.read_json(args.pins)
        history = NativeHistory(wallet.read_json(args.history / "genesis.json"), pins["chain_id"],
                                seal_reader(args.history / "seals"), retain_blocks=False)
        ledger, _ = history.advance(pins["height"], pins["block_id"])
        if state_head(ledger) != pins:
            raise ValueError("storage motion source differs from the independently trusted native head")
        result = application_storage.prepare(ledger, pages=args.pages, reserved_bytes=args.reserved_bytes,
                                             source=args.source, dependencies=args.dependencies, evidence=args.evidence)
    elif args.command == "import":
        result = import_slice(PartitionedState(args.directory, bits=args.bits),
                              wallet.read_json(args.snapshot / "manifest.json"), wallet.read_json(args.genesis),
                              wallet.read_json(args.pins), lambda h: wallet.read_json(args.snapshot / "pages" / page_name(h)),
                              max_records=args.max_records)
    elif args.command in ("proof", "discover"):
        store = PartitionedState(args.directory)
        if not (store.cursor() or {}).get("complete"):
            raise ValueError("native projection is incomplete")
        if args.command == "discover":
            result = store.discover(args.section, args.root, slot=args.slot, after=args.after, limit=args.limit)
        else:
            result = store.proof(args.section, args.identity, args.root)
    else:
        record = verify(wallet.read_json(args.packet), args.root, args.section, args.identity)
        result = {"verified": True, "present": record is not None, "value": record}
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
