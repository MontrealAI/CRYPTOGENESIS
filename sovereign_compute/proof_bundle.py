"""Compact, reusable proofs for multiple application records at one certified head."""

from copy import deepcopy

from cryptogenesis.wallet import read_json

from cryptogenesis import state_pages
from cryptogenesis.codec import canonical
from cryptogenesis.ledger import LedgerError, MAX_TRANSACTIONS, _identifier, _integer, _object

from . import native, native_jobs, ordinary_job_archive, wide_economy


SCHEMA = "sovereign.application-proof-bundle.v1"
SECTIONS = {name for name, _, _ in state_pages.EVM_SECTIONS} | {wide_economy.FIELD}


def load_history(source, pins):
    return verified_history(source, pins).ledger


def verified_history(source, pins):
    from qualification.native_history import NativeHistory, seal_reader

    chain = NativeHistory(read_json(source / "genesis.json"), pins["chain_id"], seal_reader(source / "seals"),
                          retain_blocks=False)
    current, _ = chain.advance(pins["height"], pins["tip"])
    if current.state_commitment() != pins["root"]:
        raise ValueError("source history differs from the frozen state commitment")
    return chain


def _selection(values):
    if type(values) is not list or not 1 <= len(values) <= MAX_TRANSACTIONS:
        raise LedgerError("select a bounded group of application records")
    selected = []
    for item in values:
        if type(item) is not list or len(item) != 2:
            raise LedgerError("proof selection requires a section and record")
        section, key = item
        if type(section) is not str or section not in SECTIONS:
            raise LedgerError("unknown application proof section")
        if section == wide_economy.FIELD:
            selected.append((section, wide_economy.record_key(key)))
        else:
            identifier = native_jobs.job_identifier if section == "jobs" else _identifier
            selected.append((section, identifier(key, "application record")))
    if len(set(selected)) != len(selected):
        raise LedgerError("proof selection repeats an application record")
    return sorted(selected)


def _pages(manifest):
    offset = 0
    positions = {}
    for name, size, count in state_pages.layout(manifest):
        for start in range(0, count, size):
            positions[offset] = (name, min(size, count - start))
            offset += 1
    return positions


def create(ledger, wanted):
    expected = _selection(wanted)
    state = ledger.state
    manifest = state_pages.index(state)
    positions = _pages(manifest)
    remains = set(expected)
    references, witnesses = [], []
    for position, page in enumerate(state_pages.contents(state)):
        physical = positions[position][0]
        section = "jobs" if physical == ordinary_job_archive.SECTION else physical
        if section not in SECTIONS:
            continue
        matches = [(section, key) for key, _ in page if (section, key) in remains]
        if matches:
            witnesses.append({"position": position, "page": page})
            for match in matches:
                references.append({"section": section, "record": match[1], "position": position})
                remains.remove(match)
        if not remains:
            break
    if remains:
        raise LedgerError("one or more requested application records are absent")
    proof = {"schema": SCHEMA, "manifest": manifest,
             "references": sorted(references, key=lambda ref: (ref["section"], ref["record"])), "witnesses": witnesses}
    canonical(proof)
    return proof


def verify(proof, trusted_root, wanted):
    """Verify exact requested application records against an independently supplied root."""
    expected = _selection(wanted)
    canonical(proof)
    _object(proof, {"schema", "manifest", "references", "witnesses"}, "application proof bundle")
    if proof["schema"] != SCHEMA or state_pages.root(proof["manifest"]) != native.commitment(trusted_root):
        raise LedgerError("application proof bundle differs from the trusted state root")
    positions = _pages(proof["manifest"])
    references, witnesses = proof["references"], proof["witnesses"]
    if (type(references) is not list or len(references) != len(expected) or type(witnesses) is not list
            or not 1 <= len(witnesses) <= len(references)):
        raise LedgerError("invalid application proof bundle layout")
    used = set()
    for binding, (section, key) in zip(references, expected, strict=True):
        _object(binding, {"section", "record", "position"}, "application proof reference")
        position = _integer(binding["position"], label="referenced page")
        physical = positions.get(position, (None,))[0]
        logical = "jobs" if physical == ordinary_job_archive.SECTION else physical
        if (binding["section"], binding["record"]) != (section, key) or logical != section:
            raise LedgerError("proof bundle differs from the exact request or certified section")
        used.add(position)
    pages = {}
    for witness, position in zip(witnesses, sorted(used), strict=True):
        _object(witness, {"position", "page"}, "application page witness")
        actual = _integer(witness["position"], label="witness page")
        page = witness["page"]
        if (actual != position or type(page) is not list or len(page) != positions[position][1]
                or state_pages.page_digest(page) != proof["manifest"]["pages"][position]):
            raise LedgerError("proof page differs from the certified commitment")
        previous = ""
        entries = {}
        for entry in page:
            if type(entry) is not list or len(entry) != 2 or type(entry[0]) is not str or previous >= entry[0]:
                raise LedgerError("noncanonical page entries")
            previous, record = entry
            entries[previous] = record
        pages[position] = entries
    result = []
    for binding in references:
        key = binding["record"]
        if key not in pages[binding["position"]]:
            raise LedgerError("certified page omits a requested application record")
        if positions[binding["position"]][0] == ordinary_job_archive.SECTION:
            ordinary_job_archive.validate_terminal(key, pages[binding["position"]][key])
        result.append({"section": binding["section"], "record": key,
                       "value": deepcopy(pages[binding["position"]][key])})
    return result
