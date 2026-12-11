"""Bounded, lossless transport and storage for native dual-family TEST round proofs."""

from base64 import b64decode, b64encode
from dataclasses import dataclass
from hashlib import sha384
import os
import re

from cryptogenesis.codec import MAX_BYTES, canonical, loads
from cryptogenesis.crypto import ALGORITHMS
from cryptogenesis.ledger import PQ_ONLY_ALGORITHMS, LedgerError, _integer, _object
from cryptogenesis.research_storage import directory as ensure_directory, read_bounded, retain_bytes, sha256
from cryptogenesis.wallet import write_json
from cryptogenesis.wallet_storage import sync_directory


FORMAT = "sovereign.test-round-components.v1"
KINDS = ("progress", "decision", "seal")
SUITES = PQ_ONLY_ALGORITHMS
WIDTHS = tuple(ALGORITHMS[name].signature_bytes for name in SUITES)
PAIR_BYTES = sum(WIDTHS)
PAGE_PAIRS = 16
PAGE_BYTES = PAIR_BYTES * PAGE_PAIRS
# Five native quorums, a spare quorum for carried progress, and individual votes/intents.
MAX_PAIRS = 6 * 33 + 64
MAX_PARTS = (MAX_PAIRS + PAGE_PAIRS - 1) // PAGE_PAIRS
MAX_PROOF_BYTES = MAX_BYTES + MAX_PAIRS * PAIR_BYTES
PART_ID = re.compile(r"[0-9a-f]{64}\Z")
ROOT_ID = re.compile(r"[0-9a-f]{96}\Z")
ROOT_DOMAIN = b"CRYPTOGENESIS/test-round-component-manifest/v1\x00"


def anchor(parent):
    from cryptogenesis.codec import digest

    state = parent._state
    return {"chain_id": parent.chain_id, "height": parent.height + 1,
            "parent": parent.tip, "epoch": state["epoch"],
            "roster": digest("unified-round-roster-v1", {
                "validators": state["validators"], "retired_families": state["retired_families"],
                "admitted_reserves": state.get("admitted_reserves", [])})}


def root(manifest):
    return sha384(ROOT_DOMAIN + canonical(manifest)).hexdigest()


def pairs_to_bytes(values):
    result = []
    for suite, size in zip(SUITES, WIDTHS, strict=True):
        value = values[suite]
        if type(value) is not str or len(value) != 4 * ((size + 2) // 3):
            raise LedgerError("invalid native signature width")
        raw = b64decode(value, validate=True)
        if len(raw) != size or b64encode(raw).decode("ascii") != value:
            raise LedgerError("noncanonical native signature encoding")
        result.append(raw)
    return b"".join(result)


def bytes_to_pairs(raw):
    boundary = WIDTHS[0]
    return {SUITES[0]: b64encode(raw[:boundary]).decode("ascii"),
            SUITES[1]: b64encode(raw[boundary:]).decode("ascii")}


@dataclass(frozen=True)
class Prepared:
    manifest: dict
    pages: dict

    @property
    def wire_bytes(self):
        return len(canonical(self.manifest)) + sum(map(len, self.pages.values()))


def prepare(value, kind, expected_anchor):
    if kind not in KINDS or type(value) is not dict:
        raise LedgerError("invalid native proof component use")
    identities, pairs, references = {}, [], []

    def project(item, path):
        if type(item) is dict:
            if (item.keys() == set(SUITES)
                    and all(type(item[suite]) is str and len(item[suite]) == 4 * ((width + 2) // 3)
                            for suite, width in zip(SUITES, WIDTHS, strict=True))):
                raw = pairs_to_bytes(item)
                index = identities.get(raw)
                if index is None:
                    index = len(pairs)
                    if index >= MAX_PAIRS:
                        raise LedgerError("native proof pair budget exceeded")
                    identities[raw] = index
                    pairs.append(raw)
                if len(references) >= MAX_PAIRS * 4:
                    raise LedgerError("native proof reference budget exceeded")
                references.append([path, index])
                return None
            return {key: project(item[key], path + [key]) for key in sorted(item)}
        if type(item) is list:
            return [project(element, path + [i]) for i, element in enumerate(item)]
        return item

    projection = project(value, [])
    pages = {}
    parts = []
    for offset in range(0, len(pairs), PAGE_PAIRS):
        payload = b"".join(pairs[offset:offset + PAGE_PAIRS])
        identity = sha256(payload)
        pages[identity] = payload
        parts.append({"id": identity, "pairs": len(payload) // PAIR_BYTES})
    fields = {"format": FORMAT, "kind": kind, "anchor": expected_anchor,
              "parts": parts, "references": references, "value": projection}
    manifest = {**fields, "root": root(fields)}
    canonical(manifest)
    return Prepared(manifest, pages)


def parse_manifest(raw, kind, expected_anchor):
    value = loads(raw)
    names = {"format", "kind", "anchor", "parts", "references", "value", "root"}
    _object(value, names, "native proof manifest")
    if (value["format"], value["kind"], value["anchor"]) != (FORMAT, kind, expected_anchor):
        raise LedgerError("native proof manifest is for a different profile, role, or certified parent")
    if (type(value["root"]) is not str or not ROOT_ID.fullmatch(value["root"])
            or value["root"] != root({key: val for key, val in value.items() if key != "root"})
            or canonical(value) != raw):
        raise LedgerError("native proof manifest commitment differs")
    parts, references = value["parts"], value["references"]
    if type(parts) is not list or len(parts) > MAX_PARTS or type(references) is not list or len(references) > MAX_PAIRS * 4:
        raise LedgerError("native proof inventory exceeds bounds")
    total, seen = 0, set()
    for index, part in enumerate(parts):
        _object(part, {"id", "pairs"}, "native proof component")
        identity = part["id"]
        if type(identity) is not str or not PART_ID.fullmatch(identity) or identity in seen:
            raise LedgerError("invalid or duplicate native proof component identity")
        count = _integer(part["pairs"], 1, PAGE_PAIRS, "component pair count")
        if index + 1 < len(parts) and count != PAGE_PAIRS:
            raise LedgerError("nonfinal native proof component must be full")
        seen.add(identity)
        total += count
    if total > MAX_PAIRS or len(raw) + PAIR_BYTES * total > MAX_PROOF_BYTES:
        raise LedgerError("native proof exceeds aggregate proof budget")
    return value, total


def reconstruct(raw, read_component, kind, expected_anchor, *, prefetch=None):
    """Restore the original packet. Its native signatures still require verification."""
    manifest, total = parse_manifest(raw, kind, expected_anchor)
    if prefetch is not None:
        read_component = prefetch(manifest["parts"], read_component)
    values = []
    for part in manifest["parts"]:
        data = read_component(part["id"], part["pairs"] * PAIR_BYTES)
        if type(data) is not bytes or len(data) != part["pairs"] * PAIR_BYTES or sha256(data) != part["id"]:
            raise LedgerError("missing or corrupt native proof component")
        values.extend(bytes_to_pairs(data[i:i + PAIR_BYTES]) for i in range(0, len(data), PAIR_BYTES))
    document, used = manifest["value"], set()
    if type(document) is not dict:
        raise LedgerError("native proof value must be an object")
    for reference in manifest["references"]:
        if type(reference) is not list or len(reference) != 2:
            raise LedgerError("invalid native proof reference")
        path, pair = reference
        if type(path) is not list or not 1 <= len(path) <= 24:
            raise LedgerError("invalid native proof reference path")
        pair = _integer(pair, 0, total - 1, "native proof reference index")
        parent = document
        for index, part in enumerate(path):
            if type(parent) is dict and type(part) is str and part in parent:
                pass
            elif type(parent) is list and type(part) is int and 0 <= part < len(parent):
                pass
            else:
                raise LedgerError("native proof reference path differs from the manifest")
            if index + 1 < len(path):
                parent = parent[part]
            elif parent[part] is not None:
                raise LedgerError("native proof reference replaces occupied data")
            else:
                parent[part] = values[pair]
        used.add(pair)
    if len(used) != total:
        raise LedgerError("native proof manifest has unreferenced signatures")
    return document


def read_page(folder, identity, limit):
    """Read legacy full pages or reassemble a local page from its public signature pairs."""
    if not PART_ID.fullmatch(identity):
        raise LedgerError("invalid native proof component identity")
    try:
        return read_bounded(folder / (identity + ".bin"), limit)
    except FileNotFoundError:
        pass
    # This local index never changes the wire manifest. Even a compromised
    # index cannot select a path or change an accepted byte of the page.
    index = read_bounded(folder / (identity + ".pairs"), 32 * PAGE_PAIRS)
    if len(index) < 64 or len(index) % 32 or len(index) // 32 * PAIR_BYTES > limit:
        raise LedgerError("invalid local native proof page index")
    pieces = []
    for offset in range(0, len(index), 32):
        key = index[offset:offset + 32].hex()
        pair = read_bounded(folder / (key + ".bin"), PAIR_BYTES)
        if len(pair) != PAIR_BYTES or sha256(pair) != key:
            raise LedgerError("corrupt stored native proof signature pair")
        pieces.append(pair)
    page = b"".join(pieces)
    if sha256(page) != identity:
        raise LedgerError("stored signature order differs from native proof page")
    return page


def publish(directory, prepared, *, replace=False, public_pool=None):
    _publish(directory, prepared, prepared.pages, {}, replace=replace, public_pool=public_pool)


def _publish(directory, prepared, blobs, indexes, *, replace=False, public_pool=None):
    parts = ensure_directory(directory / "parts")
    for identity, page in blobs.items():
        existing = parts / (identity + ".bin")
        if existing.is_file() and read_bounded(existing, len(page)) == page:
            continue
        pool = parts if public_pool is None else public_pool
        shared = pool / existing.name
        if public_pool is not None and shared.is_file():
            if read_bounded(shared, len(page)) != page:
                raise LedgerError("shared public proof differs from the authenticated bytes")
        elif retain_bytes(pool, page) != identity:
            raise LedgerError("native proof component retention mismatch")
        if public_pool is not None:
            try:
                os.link(pool / existing.name, existing)
            except FileExistsError:
                if read_bounded(existing, len(page)) != page:
                    raise LedgerError("stored native component differs from the authenticated bytes")
    for identity, index in indexes.items():
        # Link every immutable pair into the local archive before exposing its
        # ordered page index. Local replay never depends on the shared pool.
        shared = public_pool / (identity + ".pairs")
        if not shared.is_file():
            folder = public_pool / "page-indexes"
            key = retain_bytes(folder, index)
            try:
                os.link(folder / (key + ".bin"), shared)
            except FileExistsError:
                pass
            sync_directory(public_pool)
        if read_bounded(shared, len(index)) != index:
            raise LedgerError("conflicting shared native proof page index")
        existing = parts / shared.name
        try:
            os.link(shared, existing)
        except FileExistsError:
            if read_bounded(existing, len(index)) != index:
                raise LedgerError("stored native proof page index differs")
    if public_pool is not None:
        sync_directory(parts)
    manifest = directory / "manifest.json"
    if public_pool is None or replace:
        write_json(manifest, prepared.manifest, replace=replace)
        return
    # This is itself an immutable public proof record. The node's durable
    # hard link is separate from the refetchable lookup cache.
    raw = canonical(prepared.manifest) + b"\n"
    manifests = public_pool / "manifests"
    identity = sha256(raw)
    content = manifests / (identity + ".bin")
    if not content.is_file():
        retain_bytes(manifests, raw)
    if read_bounded(content, len(raw)) != raw:
        raise LedgerError("shared native proof manifest differs from the authenticated bytes")
    try:
        os.link(content, manifest)
    except FileExistsError:
        if read_bounded(manifest, len(raw)) != raw:
            raise LedgerError("stored native proof manifest differs from the authenticated bytes")
    sync_directory(directory)


def load(directory, kind, expected_anchor):
    raw = read_bounded(directory / "manifest.json", MAX_BYTES + 1)
    if not raw.endswith(b"\n"):
        raise LedgerError("durable native proof manifest lacks its record delimiter")
    return reconstruct(raw[:-1],
                       lambda key, limit: read_page(directory / "parts", key, limit),
                       kind, expected_anchor)
