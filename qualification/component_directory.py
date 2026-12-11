"""Independently pinned, paged contact directories for rotating TEST committees."""

from argparse import ArgumentParser
from bisect import bisect_right
from collections import defaultdict
from collections.abc import Mapping
from functools import lru_cache
from pathlib import Path

from cryptogenesis.codec import canonical, loads
from cryptogenesis.ledger import _identifier
from cryptogenesis.peer_tls import CHAIN_ID, Endpoint, _address, _pinned
from cryptogenesis.research_storage import read_bounded, retain, sha256


FORMAT = "cryptogenesis.component-contact-directory.v2"
PAGE_BYTES = 256 * 1024
CACHE_PAGES = 8
ENDPOINT_FIELDS = {"address", "port", "name", "pin"}
BUCKETS = frozenset(f"{index:02x}" for index in range(256))


def _bucket(key):
    return sha256(key.encode("ascii"))[:2]


def _observers(values):
    if (type(values) is not list or len(values) > 32 or any(not _pinned(pin) for pin in values)
            or len(set(values)) != len(values)):
        raise ValueError("invalid pinned directory observers")
    return tuple(sorted(values))


def _endpoint(row):
    if type(row) is not dict or row.keys() != ENDPOINT_FIELDS:
        raise ValueError("invalid pinned directory endpoint")
    return Endpoint(**row)


class PagedEndpoints(Mapping):
    """Read authenticated pages on demand under an independently retained manifest pin."""

    def __init__(self, root, manifest, chain_id):
        if (type(manifest) is not dict or set(manifest) != {"format", "chain_id", "roles", "leaves", "observer_pins"}
                or manifest["format"] != FORMAT or manifest["chain_id"] != chain_id
                or type(chain_id) is not str or not CHAIN_ID.fullmatch(chain_id)):
            raise ValueError("contact directory does not match the trusted chain and format")
        self.root = root
        self.observer_pins = _observers(manifest["observer_pins"])
        self.indexes = {}
        for kind in ("roles", "leaves"):
            index = manifest[kind]
            if type(index) is not dict or not index or index.keys() - BUCKETS:
                raise ValueError("invalid contact directory page index")
            for row in index.values():
                if (type(row) is not dict or row.keys() != {"sha256", "count"} or not _pinned(row["sha256"])
                        or type(row["count"]) is not int or not 1 <= row["count"] <= PAGE_BYTES):
                    raise ValueError("invalid contact directory page pin or count")
            self.indexes[kind] = index
        self.buckets = tuple(sorted(self.indexes["roles"]))
        self.offsets = [0]
        for bucket in self.buckets:
            self.offsets.append(self.offsets[-1] + self.indexes["roles"][bucket]["count"])
        if sum(row["count"] for row in self.indexes["leaves"].values()) != self.offsets[-1]:
            raise ValueError("contact directory role and leaf counts differ")
        self._page = lru_cache(maxsize=CACHE_PAGES)(self._read_page)

    def _read_page(self, kind, bucket):
        record = self.indexes[kind].get(bucket)
        if record is None:
            return {}
        raw = read_bounded(self.root / (record["sha256"] + ".json"), PAGE_BYTES)
        if sha256(raw) != record["sha256"]:
            raise ValueError("contact directory page differs from its manifest pin")
        values = loads(raw, max_bytes=PAGE_BYTES)
        if type(values) is not dict or len(values) != record["count"] or canonical(values) != raw:
            raise ValueError("contact directory page count or canonical order disagrees")
        if any(_bucket(key) != bucket for key in values):
            raise ValueError("contact directory page entries belong to a different bucket")
        return values

    def __len__(self):
        return self.offsets[-1]

    def __iter__(self):
        for bucket in self.buckets:
            yield from self._page("roles", bucket)

    def _raw_role(self, role):
        _identifier(role, "contact directory role")
        return _endpoint(self._page("roles", _bucket(role))[role])

    def role_for_pin(self, pin):
        if not _pinned(pin) or pin in self.observer_pins:
            raise KeyError(pin)
        role = self._page("leaves", _bucket(pin))[pin]
        if self._raw_role(role).pin != pin:
            raise ValueError("contact directory leaf and role indexes disagree")
        return role

    def __getitem__(self, role):
        endpoint = self._raw_role(role)
        if self.role_for_pin(endpoint.pin) != role:
            raise ValueError("contact directory role lacks exclusive transport pin")
        return endpoint

    def window(self, cursor, limit):
        count = min(len(self), limit)
        cursor %= len(self)
        names = []
        offset = cursor
        while len(names) < count:
            page = bisect_right(self.offsets, offset) - 1
            keys = tuple(self._page("roles", self.buckets[page]))
            start = offset - self.offsets[page]
            batch = keys[start:start + count - len(names)]
            names.extend(batch)
            offset = (offset + len(batch)) % len(self)
        return tuple(names), cursor + count


def write_contact_directory(output, chain_id, entries, observers):
    """Compile a public directory for separate operator pinning. Never certify membership."""
    if type(chain_id) is not str or not CHAIN_ID.fullmatch(chain_id):
        raise ValueError("invalid contact directory chain identifier")
    observers = _observers(list(observers))
    roles, leaves = defaultdict(dict), defaultdict(dict)
    pins, addresses = set(observers), set()
    count = 0
    for role, row in entries:
        _identifier(role, "contact directory role")
        endpoint = _endpoint(row)
        address = _address(endpoint.address), endpoint.port
        role_page = roles[_bucket(role)]
        if role in role_page or endpoint.pin in pins or address in addresses:
            raise ValueError("contact directory roles, leaves and addresses must be distinct")
        pins.add(endpoint.pin)
        addresses.add(address)
        role_page[role] = row
        leaves[_bucket(endpoint.pin)][endpoint.pin] = role
        count += 1
    if not count:
        raise ValueError("contact directory needs at least one public peer")
    output.mkdir(mode=0o700)
    pages = output / "pages"
    manifest = {"format": FORMAT, "chain_id": chain_id, "observer_pins": list(observers)}
    for kind, buckets in (("roles", roles), ("leaves", leaves)):
        index = {}
        for bucket, page in buckets.items():
            canonical(page, max_bytes=PAGE_BYTES)
            index[bucket] = {"sha256": retain(pages, page), "count": len(page)}
        manifest[kind] = index
    raw = canonical(manifest)
    (output / "topology.json").write_bytes(raw)
    return {"sha256": sha256(raw), "contacts": count}


def _entries(path):
    with path.open("rb") as stream:
        while row := stream.readline(2049):
            value = loads(row, max_bytes=2048)
            if type(value) is not dict or value.keys() != ENDPOINT_FIELDS | {"role"}:
                raise ValueError("expected one bounded public contact per line")
            yield value.pop("role"), value


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("contacts", type=Path, help="JSON lines with role, address, port, name and pin")
    parser.add_argument("output", type=Path)
    parser.add_argument("--chain-id", required=True)
    parser.add_argument("--observer-pin", action="append", default=[])
    args = parser.parse_args()
    result = write_contact_directory(args.output, args.chain_id, _entries(args.contacts), args.observer_pin)
    print(canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()
