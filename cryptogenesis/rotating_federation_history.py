"""Keyless, incremental authority index for rotating native TEST federation receipts.

A receiver must acquire and verify public source history before admitting a
dependent transaction. Receipt references do not convey their own authority.
The local index is reconstructible from retained public histories and carries
no signing material. A stalled source leaves unrelated local work available.
"""

from copy import deepcopy

from . import native_federation as federation
from .codec import digest
from .ledger import LedgerError, PQ_ONLY_ALGORITHMS, _integer, _object, block_id


RECEIPT_SCHEMA = "sovereign.rotating-test-federation-receipt.v1"
RECEIPT_FIELDS = {"schema", "source", "chain_id", "height", "epoch", "checkpoint", "action"}
CERTIFIED_ACTIONS = frozenset({"domain_reserve", "domain_claim", "domain_cancel"})


def _exportable(chain, items):
    if len(items) != 1:
        return False
    intent = items[0]["body"]
    if intent["kind"] in CERTIFIED_ACTIONS:
        return True
    if "linked_test_jobs" in chain._genesis:
        from .linked_federation import is_dispatch
        return is_dispatch(intent)
    return False


def receipt_reference(chain, block):
    body = block["body"]
    items = body["transactions"]
    if not _exportable(chain, items):
        raise LedgerError("rotating TEST receipt requires one certified settlement action")
    if body["chain_id"] != chain.chain_id:
        raise LedgerError("rotating TEST receipt is for a different source chain")
    return {"schema": RECEIPT_SCHEMA, "source": federation.slot(chain), "chain_id": body["chain_id"],
            "height": body["height"], "epoch": body["epoch"], "checkpoint": block_id(body),
            "action": digest("rotating-test-federation-action-v1", items[0]["body"])}


class RotatingFederationHistory:
    """Replay once per source and resolve retained receipts from verified checkpoints."""

    def __init__(self, receiver, *, receipt_budget):
        if not federation.rotating(receiver._genesis):
            raise LedgerError("rotating history requires an enrolled TEST receiver")
        self.registry = deepcopy(receiver._genesis[federation.FIELD]["registry"])
        self.budget = _integer(receipt_budget, 1, label="rotating TEST receipt index budget")
        self._sources = {}
        self._receipts = {}
        self._signer_slots = {}
        self._ledger_type = type(receiver)
        self._backend = receiver.crypto
        self.bind(receiver)

    def bind(self, ledger):
        config = ledger._genesis.get(federation.FIELD)
        if not federation.rotating(ledger._genesis) or config["registry"] != self.registry:
            raise LedgerError("rotating history does not belong to the receiver's monetary origin")
        previous = getattr(ledger, "_rotating_federation_history", None)
        if previous is not None and previous is not self:
            raise LedgerError("cannot replace a ledger's verified federation history")
        ledger._rotating_federation_history = self

    def _check_signers(self, chain):
        slot = federation.slot(chain)
        keys = {key for policy in chain._state["validators"].values() for key in policy["keys"].values()}
        if any(self._signer_slots.get(key, slot) != slot for key in keys):
            raise LedgerError("rotating TEST domains reused a validator signing key")
        return keys

    def add_source(self, genesis):
        chain = self._ledger_type(genesis, self._backend)
        self.bind(chain)
        slot = federation.slot(chain)
        if slot in self._sources:
            raise LedgerError("rotating TEST source is already enrolled in the history index")
        self._signer_slots.update(dict.fromkeys(self._check_signers(chain), slot))
        self._sources[slot] = chain

    def append(self, slot, block):
        """Verify exactly one new public block from an authenticated source head."""
        parent = self._sources.get(slot)
        if parent is None:
            raise LedgerError("rotating TEST source genesis is missing")
        approvals = _object(block["certificate"], label="rotating TEST source certificate")
        if any(type(bundle) is not dict or set(bundle) != set(PQ_ONLY_ALGORITHMS)
               for bundle in approvals.values()):
            raise LedgerError("rotating TEST source certificate requires both signing families")
        advanced = parent.fork(reuse_proposal=False)
        # Native commit binds height, parent, epoch and quorum to the previous
        # certified state, and executes the existing governed handoff proofs.
        advanced.commit(block)
        keys = self._check_signers(advanced)
        items = block["body"]["transactions"]
        if _exportable(advanced, items):
            if len(self._receipts) >= self.budget:
                raise LedgerError("rotating TEST receipt index budget exhausted")
            reference = receipt_reference(advanced, block)
            self._receipts[slot, advanced.height] = reference, deepcopy(items[0]["body"])
        self._sources[slot] = advanced
        self._signer_slots.update(dict.fromkeys(keys, slot))
        return {"height": advanced.height, "checkpoint": advanced.tip, "epoch": advanced._state["epoch"]}

    def resolve(self, receiver, reference, kind, expected_slot=None):
        if getattr(receiver, "_rotating_federation_history", None) is not self:
            raise LedgerError("rotating TEST receiver is not bound to this verified history")
        _object(reference, RECEIPT_FIELDS, "rotating TEST receipt reference")
        remote = _integer(reference["source"], 0, self.registry["domains"] - 1, "rotating TEST source slot")
        if remote == federation.slot(receiver) or (expected_slot is not None and remote != expected_slot):
            raise LedgerError("rotating TEST receipt names the wrong source domain")
        height = _integer(reference["height"], 1, label="rotating TEST certified height")
        _integer(reference["epoch"], label="rotating TEST certified epoch")
        record = self._receipts.get((remote, height))
        if record is None:
            raise LedgerError("rotating TEST receipt awaits its verified source checkpoint")
        expected, intent = record
        if reference != expected or intent["kind"] != kind:
            raise LedgerError("rotating TEST receipt differs from the certified source, epoch, checkpoint or action")
        return remote, deepcopy(intent)
