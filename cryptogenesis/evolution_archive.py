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


def _validate_archived_evm(genesis, previous, successor):
    from . import evolution_registry as ev
    from sovereign_compute import prague, prague_resource_execution, prague_resources
    from sovereign_compute import prague_state_intent, prague_temporal_intent

    from sovereign_compute import forks, capacity_v7_renewal

    implementation = successor["implementation"]
    if implementation in capacity_v7_renewal.PROFILES:
        if ("financial_authority" in genesis or "certified_time" not in genesis
                or not capacity_v7_renewal.matched(successor)):
            raise LedgerError("unsupported archived TEST capacity")
        return
    if implementation in forks.PROFILES:
        if "financial_authority" in genesis or not forks.matches(successor):
            raise LedgerError("unsupported archived TEST fork")
        return
    # The archive commits the earlier edges and retains the final exact descriptor.
    reviewed = {prague.PROFILE: prague.specification,
                prague_resources.PROFILE: prague_resource_execution.specification}.get(implementation)
    if reviewed is not None:
        if ("interpreter" in successor or successor["specification"] != reviewed()
                or successor["dependencies"] != prague.dependencies()):
            raise LedgerError("unsupported archived Prague execution")
        return
    if "certified_time" in genesis:
        for profile in (prague_temporal_intent, prague_state_intent):
            if implementation == profile.PROFILE:
                archived = {ev.FIELD: {"active": {"evm": successor}}}
                if "interpreter" in successor or not profile.active(archived):
                    raise LedgerError("unsupported archived certified-time execution")
                return
    ev._edge("evm", previous, successor)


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
                if name == "evm":
                    _validate_archived_evm(genesis, baseline[name], successor)
                    from sovereign_compute import capacity_v7_renewal
                    if (successor["implementation"] in capacity_v7_renewal.PROFILES
                            and successor["reservation"]["policy"]["activation_height"] > checkpoint["height"]):
                        raise LedgerError("archived capacity activation is outside the authenticated segment")
                else:
                    ev._edge(name, baseline[name], successor)
                if name == ev.application_storage.COMPONENT:
                    ev.application_storage.validate_growth(genesis["native_compute"]["storage"], successor["reservation"])
                ev._validate_approved_code(name, successor)
        else:
            role = ev.authority(name)
            from sovereign_compute import erc1820_predeploy
            if name == erc1820_predeploy.COMPONENT:
                if role!="evm" or "financial_authority" in genesis or "certified_time" not in genesis:
                    raise LedgerError("unsupported archived ERC1820 compatibility slot")
                erc1820_predeploy.validate_edge(installed[role],successor)
                continue
            if role not in ("wasm", "storage") or role == name:
                raise LedgerError("unknown archived capability slot")
            ev._edge(name, installed[role], successor)
            ev._validate_approved_code(name, successor)
