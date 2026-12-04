"""Constitution-preserving, bounded working journal for valueless protocol transitions."""
from copy import deepcopy

from .codec import digest
from .ledger import LedgerError, _integer, _object

PROFILE = "authenticated-segment-journal-v1"
WINDOW = 16
MAX_ACTIVE_SLOTS = 24


def enrollment(genesis):
    return genesis.get("evolution_registry", {}).get("history") == PROFILE


def origin(genesis_active, constitution):
    return {"count": 0, "height": 0, "active": deepcopy(genesis_active),
            "root": digest("sovereign-evolution-archive-origin-v1", {"active":genesis_active, "constitution":constitution})}


def fold(anchor, rows):
    """Commit every outgoing descriptor, exact parent, authenticated predecessor and height in order."""
    checkpoint = deepcopy(anchor)
    for row in rows:
        checkpoint["root"] = digest("sovereign-evolution-archive-link-v1", [checkpoint["root"], row])
        checkpoint["count"] += 1
        checkpoint["height"] = row["height"]
        checkpoint["active"][row["component"]] = deepcopy(row["successor"])
    return checkpoint


def validate_anchor(genesis, checkpoint, height):
    from . import evolution_registry as ev
    from sovereign_compute.native import commitment
    _object(checkpoint, {"count", "height", "active", "root"}, "capability archive checkpoint")
    count = _integer(checkpoint["count"], 0, height, "archived transitions")
    _integer(checkpoint["height"], count, height, "archived transition height")
    if count % WINDOW:
        raise LedgerError("incomplete capability archive segment")
    commitment(checkpoint["root"])
    cfg = genesis[ev.FIELD]
    baseline = cfg["active"]
    if not count:
        if checkpoint != origin(baseline, cfg["constitution"]):
            raise LedgerError("capability archive origin differs")
        return
    installed = _object(checkpoint["active"], label="archived active capabilities")
    if set(baseline) - set(installed) or len(installed) > MAX_ACTIVE_SLOTS:
        raise LedgerError("archived capabilities differ from enrolled authority or exceed active capacity")
    for name, item in installed.items():
        successor = ev.validate_descriptor(item)
        if name in baseline:
            if successor != baseline[name]:
                if name == "evm" and "certified_time" in genesis:
                    from sovereign_compute import prague_state_intent, prague_temporal_intent

                    for profile in (prague_temporal_intent, prague_state_intent):
                        if successor["implementation"] != profile.PROFILE:
                            continue
                        if "interpreter" in successor or not profile.active({"evolution_registry": {
                            "active": {"evm": successor},
                        }}):
                            raise LedgerError("unsupported archived certified-time execution")
                        break
                    else:
                        ev._edge(name, baseline[name], successor)
                else:
                    ev._edge(name, baseline[name], successor)
                if name == ev.application_storage.COMPONENT:
                    ev.application_storage.validate_growth(genesis["native_compute"]["storage"], successor["reservation"])
                ev._validate_approved_code(name, successor)
        else:
            role = ev.authority(name)
            if role not in ("wasm", "storage") or role == name:
                raise LedgerError("unknown archived capability slot")
            ev._edge(name, installed[role], successor)
            ev._validate_approved_code(name, successor)
