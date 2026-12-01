"""Public wallet handoffs, deterministic review and authenticated application records."""

from copy import deepcopy
import re

from cryptogenesis import state_pages
from cryptogenesis.codec import digest
from cryptogenesis.ledger import LedgerError, _identifier, _integer, _object, envelope

from . import native


HANDOFF = "sovereign.native-compute-proposal.v1"
PROOF = "sovereign.native-compute-record.v1"
MAX_HANDOFF = 64 * 1024


def simulate(ledger, body):
    """Simulate at an already verified head, on a copy without signing or submitting."""
    expected = ledger.transaction("compute", body["actor"], body["payload"],
                                  valid_for=body["valid_until"] - ledger.height)
    if body != expected:
        raise LedgerError("Compute simulation requires an exact current native intent")
    scratch = ledger.state
    receipt = native.apply(ledger, scratch, envelope(body), ledger.height + 1, charge=False)
    return {"head": ledger.tip, "height": ledger.height, "chain_id": ledger.chain_id,
            "input": review_data(body["payload"]), "execution": receipt}


def review_data(payload):
    data = deepcopy(payload["input"])
    if "module" in data:
        data["module"] = digest("sovereign-compute-module-v1", data["module"])
    return {"action": payload["action"], "fee": payload["fee"], "input": data}


def proposal(ledger, actor, action, inputs):
    payload = ledger.transaction("compute", actor, {"action": action, "input": inputs})["payload"]
    return {"schema": HANDOFF, "chain_id": ledger.chain_id, "actor": actor, "payload": payload}


def read_proposal(ledger, selected_account, value):
    _object(value, {"schema", "chain_id", "actor", "payload"}, "Compute wallet proposal")
    _identifier(selected_account, "selected wallet account")
    if (value["schema"] != HANDOFF or value["actor"] != selected_account
            or value["chain_id"] != ledger.chain_id):
        raise LedgerError("Compute proposal differs from the selected account or chain")
    payload = _object(value["payload"], {"action", "input", "fee"}, "Compute wallet payload")
    return deepcopy(payload)


def _section(manifest, section):
    if manifest.get("schema") != state_pages.COMPUTE_SCHEMA:
        raise LedgerError("application records require a version two state manifest")
    counts = _object(manifest.get("compute_counts"), {name for name, _, _ in state_pages.COMPUTE_SECTIONS},
                     "Compute proof counts")
    account_count = _integer(manifest.get("count"), 1, state_pages.MAX_ACCOUNTS, "proof account count")
    offset = (account_count + state_pages.PAGE_SIZE - 1) // state_pages.PAGE_SIZE
    selected = None
    for name, size, capacity in state_pages.COMPUTE_SECTIONS:
        count = _integer(counts[name], 0, capacity, "proof section count")
        pages = (count + size - 1) // size
        if section == name:
            selected = size, count, range(offset, offset + pages)
        offset += pages
    if type(manifest.get("pages")) is not list or len(manifest["pages"]) != offset or selected is None:
        raise LedgerError("invalid Compute proof page index or section")
    return selected


def record_proof(ledger, section, key):
    state = ledger.state
    manifest = state_pages.index(state)
    _, _, bounds = _section(manifest, section)
    pages = state_pages.contents(state)
    for position, page in enumerate(pages):
        if position in bounds and any(name == key for name, _ in page):
            return {"schema": PROOF, "manifest": manifest, "section": section, "position": position,
                    "key": key, "page": page}
    raise LedgerError("record is absent from the current certified state")


def verify_record_proof(proof, trusted_root, section, key):
    """Verify a record against a root obtained from verified finality or a pinned checkpoint."""
    _object(proof, {"schema", "manifest", "section", "position", "key", "page"}, "Compute record proof")
    if proof["schema"] != PROOF or (proof["section"], proof["key"]) != (section, key):
        raise LedgerError("unexpected application proof format, section, or identity")
    manifest = _object(proof["manifest"], {"schema", "count", "metadata", "pages", "compute_counts"},
                       "Compute proof manifest")
    if state_pages.root(manifest) != native.commitment(trusted_root):
        raise LedgerError("Compute proof does not match the verified state root")
    size, count, positions = _section(manifest, section)
    position = _integer(proof["position"], label="Compute proof position")
    page = proof["page"]
    if (position not in positions or type(page) is not list
            or len(page) != min(size, count - (position - positions.start) * size)
            or state_pages.page_digest(page) != manifest["pages"][position]):
        raise LedgerError("Compute proof page differs from its authenticated section")
    previous = ""
    match = None
    for entry in page:
        if type(entry) is not list or len(entry) != 2 or type(entry[0]) is not str or entry[0] <= previous:
            raise LedgerError("proof records are not in canonical order")
        previous, value = entry
        if previous == key:
            match = value
    if match is None:
        raise LedgerError("Compute proof page omits the requested record")
    return deepcopy(match)


def inspect_application(ledger, section, key):
    if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}", key):
        raise LedgerError("enter a canonical application record ID")
    proof = record_proof(ledger, section, key)
    root = ledger.state_commitment()
    record = verify_record_proof(proof, root, section, key)
    if section == "contracts":
        record.pop("module")
    return {"height": ledger.height, "tip": ledger.tip, "state_root": root, "record": record}
