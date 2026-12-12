"""U3 cold replay of a causally ordered cut of installed rotating TEST archives."""

from hashlib import sha256
from pathlib import Path

from cryptogenesis import native_committee_handoff as election
from cryptogenesis import native_federation as fed
from cryptogenesis import validator_registry_governance as members
from cryptogenesis.codec import MAX_BYTES, loads
from cryptogenesis.ledger import LedgerError, SOV_DYNAMIC_ROSTER_OPERATION, _integer, _object
from cryptogenesis.research_storage import read_bounded
from cryptogenesis.rotating_federation_history import RotatingFederationHistory
from qualification import proof_components as parts
from qualification.component_consensus import ComponentCrypto
from qualification.consensus_scale_ramp import checkpoint
from qualification.unified_network import verify_certified
from qualification.unified_rules import StandardNativeLedger


def _seal(directory, chain, expected_sha256):
    """Read each proof once. The pinned manifest commits to every wire page."""
    raw = read_bounded(directory / "manifest.json", MAX_BYTES + 1)
    if not raw.endswith(b"\n") or sha256(raw).hexdigest() != expected_sha256:
        raise LedgerError("retained seal differs from externally pinned manifest")
    record = parts.reconstruct(raw[:-1],
                               lambda key, size: parts.read_page(directory / "parts", key, size),
                               "seal", parts.anchor(chain))
    _object(record, {"source", "seal"}, "retained seal")
    return record["seal"]


def _reserve(owners, chain, roles):
    """Keep former and parked keys reserved across pools as well as active keys."""
    for role in roles:
        owner = (fed.slot(chain), role)
        row = chain._state[members.FIELD][role]
        for fingerprint in row["key_fingerprints"]:
            if owners.setdefault(fingerprint, owner) != owner:
                raise LedgerError("eligible validator credential shared across identities or pools")


def _authority(chain):
    state = chain._state
    handoff = state[election.FIELD]
    return dict(epoch=state["epoch"], selection_epoch=handoff["selection_epoch"],
                eligible=handoff["registry"].copy(), committee=sorted(state["validators"]),
                roster=parts.anchor(chain)["roster"], quorum=chain.quorum)


def _pending(chains):
    for chain in chains:
        for identity, route in chain._state[fed.FIELD]["outgoing"].items():
            if route["status"] == "reserved":
                destination = chains[route["destination"]]._state[fed.FIELD]
                decision = destination["incoming"].get(identity)
                yield dict(entitlement=identity, origin=route["origin"], destination=route["destination"],
                           amount=route["amount"], decision=decision["status"] if decision else "pending")


def replay(archives, *, registry, checkpoints, manifest_order, receipt_budget, library):
    """Consume trusted registry, end checkpoints and (pool, SHA-256) manifest pins.

    Pins come from the independent run record. Each archive has genesis.json and
    seals/<height>/ using the installed public component representation. The
    order must place each source before its first dependent destination.
    """
    _object(registry, {"domains", "root", "supply"}, "pinned federation")
    count = _integer(registry["domains"], 2, label="pinned pool count")
    _integer(registry["supply"], 1, label="pinned TEST supply")
    fed.commitment(registry["root"], "pinned federation")
    if len(archives) != count or len(checkpoints) != count:
        raise LedgerError("one archive and pinned checkpoint required per pool")

    crypto = ComponentCrypto(library)
    chains, owners, changes = [], {}, []
    history = None
    for slot, (archive, pin) in enumerate(zip(archives, checkpoints, strict=True)):
        _object(pin, {"chain_id", "height", "tip", "state_root"}, "pinned checkpoint")
        _integer(pin["height"], 0, label="pinned terminal height")
        genesis = loads(read_bounded(Path(archive) / "genesis.json", MAX_BYTES))
        _object(genesis, label="pool genesis")
        if not fed.rotating(genesis) or genesis[fed.FIELD].get("registry") != registry:
            raise LedgerError("rotating TEST genesis differs from pinned federation")
        chain = StandardNativeLedger(genesis, crypto)
        if fed.slot(chain) != slot or chain.chain_id != pin["chain_id"]:
            raise LedgerError("wrong pool slot or chain identity")
        if members.FIELD not in chain._state:
            raise LedgerError("managed eligible registry required for cross-pool custody checks")
        _reserve(owners, chain, chain._state[members.FIELD])
        if history is None:
            history = RotatingFederationHistory(chain, receipt_budget=receipt_budget)
        else:
            history.bind(chain)
        history.add_source(genesis)
        chains.append(chain)

    for slot, expected_hash in manifest_order:
        _integer(slot, 0, count - 1, "pool slot")
        parent = chains[slot]
        height = parent.height + 1
        if height > checkpoints[slot]["height"]:
            raise LedgerError("proof exceeds externally pinned cut")
        path = Path(archives[slot]) / "seals" / f"{height:08}"
        seal = _seal(path, parent, expected_hash)
        advanced = verify_certified(parent, seal)
        block = seal["native_block"]
        # No receipt reference is resolvable until phase and application
        # certificates have both passed at the exact parent in this cut.
        indexed = history.append(slot, block)
        if indexed != dict(height=height, checkpoint=advanced.tip, epoch=advanced._state["epoch"]):
            raise LedgerError("source history index differs from certified round replay")
        intent = block["body"]["transactions"][0]["body"]
        if intent["kind"] == SOV_DYNAMIC_ROSTER_OPERATION:
            change = intent["payload"]["change"]
            if change["kind"] in (members.REGISTER, members.ROTATE_TEST_KEYS):
                _reserve(owners, advanced, [change["role"]])
            changes.append(dict(slot=slot, height=height, kind=change["kind"], role=change.get("role"),
                                before=_authority(parent), after=_authority(advanced)))
        chains[slot] = advanced
    observed = [checkpoint(chain) for chain in chains]
    if observed != list(checkpoints):
        raise LedgerError("replayed cut differs from externally pinned checkpoints")
    totals = fed.reconcile(chains, registry)
    return dict(checkpoints=observed, authority=[_authority(chain) for chain in chains],
                changes=changes, totals=totals, unresolved=list(_pending(chains)))
