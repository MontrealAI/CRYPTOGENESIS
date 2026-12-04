"""Authenticated state-page representation for Prague contract storage."""

from . import evm_storage_tree

HEADER_FIELDS = {"code", "nonce", "balance", "storage"}
ACTIVATION = "evm_storage_activation"
# Bound serialized storage independently of the address-header reserve.
# The largest canonical branch plus a leaf fits this per-populated-slot reserve.
WORD_RESERVE = 768


def header(record):
    tree = record["storage"]
    if type(tree) is not evm_storage_tree.SlotTree:
        raise ValueError("authenticated contract slots require a verified tree")
    return {**record, "storage": {"root": tree.root, "count": len(tree)}}


def validate_record(address, record):
    from sovereign_compute import evm
    from .ledger import _object

    _object(record, HEADER_FIELDS, "authenticated EVM account")
    header(record)
    evm.validate_world({address: {**record, "storage": {}}})


def migrate(compute, height):
    """Replace only legacy slot maps after validating every original word."""
    from sovereign_compute import evm

    migrated = {}
    for address, record in compute.get("evm", {}).items():
        evm.validate_world({address: record})
        migrated[address] = {**record, "storage": evm_storage_tree.SlotTree.from_slots(record["storage"])}
    compute["evm"] = migrated
    compute[ACTIVATION] = height


def restore(records, total, fetch):
    declared = 0
    for record in records.values():
        if type(record) is not dict or set(record) != HEADER_FIELDS:
            raise ValueError("invalid authenticated EVM account header")
        storage = record["storage"]
        if (type(storage) is not dict or set(storage) != {"root", "count"}
                or type(storage["count"]) is not int or not 0 <= storage["count"] <= total - declared):
            raise ValueError("invalid authenticated EVM slot reservation")
        declared += storage["count"]
    if declared != total:
        raise ValueError("contract slot counts differ from the certified manifest")
    restored = {}
    for address, record in records.items():
        storage = record["storage"]
        restored[address] = {**record, "storage": evm_storage_tree.restore(storage["root"], storage["count"], fetch)}
        validate_record(address, restored[address])
    return restored
