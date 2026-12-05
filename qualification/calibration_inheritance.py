"""Source-scoped calibration inheritance for pinned engineering observations."""

from dataclasses import dataclass

from . import successor_observations as obs


CATALOG = "sovereign.calibration-catalog.v1"
SNAPSHOT = "sovereign.calibration-snapshot.v1"


def admitted(raw, expected):
    if not isinstance(expected, str) or not obs.HEX.fullmatch(expected) or obs.digest(raw) != expected:
        raise ValueError("the independently selected evidence pin differs")
    return obs.parse(raw)


def valid_sha(value):
    return isinstance(value, str) and obs.HEX.fullmatch(value) is not None


def catalogue(raw, expected):
    data = admitted(raw, expected)
    if (type(data) is not dict or set(data) != {"schema", "scope", "revision", "previous_catalog", "sources"}
            or data["schema"] != CATALOG or data["scope"] != "read-only engineering observations"
            or not isinstance(data["revision"], str) or not obs.SOURCE_ID.fullmatch(data["revision"])
            or not (data["previous_catalog"] is None or valid_sha(data["previous_catalog"]))
            or not isinstance(data["sources"], dict) or not 1 <= len(data["sources"]) <= 16
            or any(not obs.SOURCE_ID.fullmatch(key) or not valid_sha(value) for key, value in data["sources"].items())):
        raise ValueError("invalid or out-of-scope calibration catalogue")
    return data


def snapshot(raw, expected):
    data = admitted(raw, expected)
    if (type(data) is not dict or set(data) != {"schema", "catalog", "previous_snapshot", "sources"}
            or data["schema"] != SNAPSHOT or not valid_sha(data["catalog"])
            or not (data["previous_snapshot"] is None or valid_sha(data["previous_snapshot"]))
            or not isinstance(data["sources"], dict) or not 1 <= len(data["sources"]) <= 16
            or any(not obs.SOURCE_ID.fullmatch(name) or not isinstance(record, dict)
                   or set(record) != {"source_sha256", "calibration_sha256"}
                   or any(not valid_sha(value) for value in record.values())
                   for name, record in data["sources"].items())):
        raise ValueError("invalid calibrated snapshot")
    return data


@dataclass(frozen=True)
class Capability:
    index: obs.Index
    receipt: bytes

    @classmethod
    def create(cls, name, raw, source_pin):
        pinned = {name: source_pin}
        originals = {name: raw}
        index = obs.Index.compile(originals, pinned)
        return cls(index, obs.calibrate(index, originals, pinned))

    def record(self, name, expected_source):
        pin = obs.digest(self.receipt)
        header = obs.authenticated_receipt(self.receipt, pin)
        if header != self.index.header or header["sources"] != {name: expected_source}:
            raise ValueError("cached capability does not describe the selected source")
        return {"source_sha256": expected_source, "calibration_sha256": pin}

    def retained(self):
        return obs.canonical({"receipt": self.receipt.decode(), "rows": self.index.rows})

    @classmethod
    def restore(cls, raw, name, expected_record):
        retained = obs.parse(raw)
        if set(retained) != {"receipt", "rows"} or not isinstance(retained["rows"], list):
            raise ValueError("invalid retained capability")
        receipt = retained["receipt"].encode()
        header = obs.authenticated_receipt(receipt, expected_record["calibration_sha256"])
        rows = retained["rows"]
        keys = [tuple(row[:2]) for row in rows]
        tree = obs.levels(rows)
        if (header["sources"] != {name: expected_record["source_sha256"]} or header["count"] != len(rows)
                or header["root"] != tree[-1][0].hex() or keys != sorted(set(keys))):
            raise ValueError("retained rows differ from previously audited source")
        obs.selectors(keys, header["sources"])
        return cls(obs.Index(rows, keys, tree, header), receipt)


def rollover(catalog_bytes, catalog_pin, raw_changes, *, previous=None, previous_pin=None, retained=None):
    """Require complete authorized membership and recalibrate only exact changed sources."""
    current = catalogue(catalog_bytes, catalog_pin)
    if previous is None:
        if previous_pin is not None or current["previous_catalog"] is not None or retained:
            raise ValueError("successor requires its authenticated predecessor")
        old = {"sources": {}}
    else:
        old = snapshot(previous, previous_pin)
        if old["catalog"] != current["previous_catalog"] or old["catalog"] == catalog_pin:
            raise ValueError("catalogue does not extend the admitted predecessor")

    pins = current["sources"]
    cache = retained or {}
    if set(cache) - set(old["sources"]) or set(raw_changes) - set(pins):
        raise ValueError("undeclared source in calibration input")
    records, active, reused, rebuilt = {}, {}, [], []
    for name, source_pin in sorted(pins.items()):
        prior_record = old["sources"].get(name)
        if name in raw_changes:
            entry = Capability.create(name, raw_changes[name], source_pin)
            rebuilt.append(name)
        elif name in cache and prior_record and prior_record["source_sha256"] == source_pin:
            entry = cache[name]
            if entry.record(name, source_pin) != prior_record:
                raise ValueError("cached calibration did not match its retained anchor")
            reused.append(name)
        else:
            raise ValueError("current source needs fresh calibration data")
        records[name] = entry.record(name, source_pin)
        active[name] = entry

    receipt = obs.canonical({"schema": SNAPSHOT, "catalog": catalog_pin, "previous_snapshot": previous_pin,
                             "sources": records})
    return receipt, active, {"reused": reused, "recalibrated": rebuilt,
                             "retired": sorted(set(old["sources"]) - set(pins)),
                             "source_bytes_recalibrated": sum(len(raw_changes[name]) for name in rebuilt)}


def grouped(request):
    result = {}
    for name, pointer in sorted(set(request)):
        obs.split_pointer(pointer)
        result.setdefault(name, []).append((name, pointer))
    if not result:
        raise ValueError("empty detached observation request")
    return result


def response(request, active, snapshot_pin):
    packets = {name: {"receipt": active[name].receipt.decode(), "proof": active[name].index.prove(pointers)}
               for name, pointers in grouped(request).items()}
    return obs.canonical({"snapshot": snapshot_pin, "sources": packets})


def verify_response(raw, request, snapshot_bytes, snapshot_pin, catalog_bytes, catalog_pin):
    expected = catalogue(catalog_bytes, catalog_pin)
    trusted = snapshot(snapshot_bytes, snapshot_pin)
    source_pins = {name: record["source_sha256"] for name, record in trusted["sources"].items()}
    if trusted["catalog"] != catalog_pin or source_pins != expected["sources"]:
        raise ValueError("snapshot differs from the independently approved source catalogue")
    packet = obs.parse(raw)
    requests = grouped(request)
    if (set(packet) != {"snapshot", "sources"} or packet["snapshot"] != snapshot_pin
            or set(packet["sources"]) != set(requests) or set(requests) - set(source_pins)):
        raise ValueError("response is stale or exceeds its source scope")
    opened = {}
    for name, pointers in requests.items():
        provided = packet["sources"][name]
        record = trusted["sources"][name]
        if set(provided) != {"receipt", "proof"}:
            raise ValueError("invalid detached source evidence")
        receipt = provided["receipt"].encode()
        header = obs.authenticated_receipt(receipt, record["calibration_sha256"])
        if header["sources"] != {name: source_pins[name]}:
            raise ValueError("calibration source identity differs")
        opened.update(obs.verify(provided["proof"], pointers, receipt, record["calibration_sha256"]))
    return opened
