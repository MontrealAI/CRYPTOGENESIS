"""First membership of a continuously verifying, locked local TEST observer.

Loaded only by the disposable TEST worker launcher. No serialized prefix
memo, delegated verification, altered polling or change to cold startup.
"""
from pathlib import Path
import sys
import gc
from subprocess import Popen, PIPE

from cryptogenesis.codec import canonical, MAX_BYTES
from cryptogenesis.ledger import block_id
from cryptogenesis.node import NodeError
from cryptogenesis.research_storage import read_bounded, sha256
from qualification import component_consensus as cc, component_operator, proof_components as parts
from qualification.unified_network import verify_certified


def require(value, reason):
    if not value:
        raise NodeError(reason)


def receipt(parent, advanced, seal, source):
    """Only after full certificate verification by this observer."""
    block = seal["native_block"]
    body = block["body"]
    h = parent.height + 1
    require(parent.committee_test and parent.chain_id == advanced.chain_id == body["chain_id"]
            and h == body["height"] == advanced.height and parent.tip == body["parent_hash"]
            and advanced.tip == block_id(body) and body["state_root"] == advanced.state_commitment(),
            "observer history does not extend the exact TEST parent")
    prepared = parts.prepare(dict(source=source, seal=seal), "seal", parts.anchor(parent))
    pages = tuple((key, len(data)) for key, data in prepared.pages.items())
    return (h, parent.tip, advanced.tip, JoinStore.reference + sha256(canonical(block)),
            sha256(canonical(prepared.manifest) + b"\n"), pages)


def verify_files(root, chain_id, rows):
    parent = chain_id
    for index, (height, previous, tip, reference, manifest, pages) in enumerate(rows, 1):
        require(index == height and previous == parent, "broken observer sequence")
        folder = root / f"{height:08d}"
        require(not folder.is_symlink() and not (folder/"parts").is_symlink()
                and sha256(read_bounded(folder/"manifest.json", MAX_BYTES+1)) == manifest,
                "changed TEST manifest")
        for key, size in pages:
            raw = parts.read_page(folder/"parts", key, size)
            require(len(raw) == size and sha256(raw) == key, "changed TEST page")
        parent = tip
        yield height, tip, reference


class JoinStore(cc.ComponentBlockStore):
    join_plan = None
    just_joined = False

    def install_member(self, validator, archive, expected_tip, keys, *, blocks=None):
        if self.join_plan is None:
            return super().install_member(validator, archive, expected_tip, keys, blocks=blocks)
        role, parent, advanced, rows = self.join_plan
        self.join_plan = None
        with self.mutex:
            require(validator == role and self._lock is not None
                    and self.validator is self._pinned_validator is self.keys is None
                    and self.membership and self.ledger.committee_test and self.base_height == self.ledger.height == 0
                    and archive is None and blocks is not None and not self.just_joined
                    and validator not in self.ledger.genesis["validators"] and validator not in parent._state["validators"]
                    and self.ledger.chain_id == parent.chain_id == advanced.chain_id
                    and len(rows) == advanced.height == parent.height+1 and rows[-1][1] == parent.tip
                    and expected_tip == rows[-1][2] == advanced.tip, "invalid observer enrollment")
            # Rehash all retained bytes before creating any signer row.
            index = list(verify_files(self.directory.parent/"seals", self.ledger.chain_id, rows))
            native = self._retained_native(advanced.height)
            require(rows[-1][3] == self.reference + sha256(canonical(native)), "different terminal block")
            current = parent.fork()
            current.commit(native)
            policy = current._state["validators"].get(validator)
            require(current.tip == expected_tip and current.state_commitment() == advanced.state_commitment()
                    and policy is not None and {k:v.public_key for k,v in keys.items()} == policy["keys"],
                    "certified history does not authorize this wallet")
            anchor = dict(validator=validator, height=current.height, tip=current.tip)
            self.db.execute("BEGIN IMMEDIATE")
            try:
                require(not self.db.execute("SELECT 1 FROM votes UNION ALL SELECT 1 FROM blocks LIMIT 1").fetchone()
                        and not self.db.execute("SELECT 1 FROM metadata WHERE key IN ('validator','membership_bootstrap','verified_snapshot')").fetchone()
                        and self.db.execute("SELECT value FROM metadata WHERE key='genesis'").fetchone()
                        == (canonical(self.ledger.genesis).decode(),), "prior signer records or changed genesis")
                self.db.executemany("INSERT INTO blocks VALUES (?,?,?)", index)
                self.db.execute("INSERT INTO metadata VALUES ('validator',?)", (validator,))
                self.db.execute("INSERT INTO metadata VALUES ('membership_bootstrap',?)", (canonical(anchor).decode(),))
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
            self.ledger = current
            self._pinned_validator = validator
            self.just_joined = True
            return anchor


def bind(node):
    store = node.store
    require(store.just_joined and store._pinned_validator == node.identity, "wrong joined signer")
    store.just_joined = False
    store.bind_existing(node.identity, node._wallet)
    store.outages = node.outages


class JoinNode(component_operator.ObservedComponentNode):
    def _activate(self):
        if isinstance(self.store, JoinStore) and self.store.just_joined:
            bind(self)
            return
        super()._activate()

    def _install(self, seal, source, *, durable=False, advanced=None):
        st = self.store
        if (not isinstance(st, JoinStore) or st._pinned_validator is not None or self.base_height
                or not self.disk_history or not self.ledger.committee_test or self.public_proof_reservation is None
                or self.external_signing or self.federation_feed is not None):
            return super()._install(seal, source, durable=durable, advanced=advanced)
        # The installed live poll verifies a received seal before passing advanced.
        # Startup has no such object and must reconstruct the full prefix.
        if advanced is None:
            advanced = verify_certified(self.ledger, seal, witness_keys=self.checkpoint_witnesses)
        if not hasattr(self, "_observed"):
            self._observed = []
        require(len(self._observed) == self.ledger.height, "unverified observer prefix")
        row = receipt(self.ledger, advanced, seal, source)
        joining = self.identity in advanced._state["validators"]
        if joining:
            st.join_plan = (self.identity, self.ledger, advanced, self._observed + [row])
        try:
            # Persistence, transport, wallet resolution, final index comparison
            # and reporting remain in the installed operator.
            super()._install(seal, source, durable=durable, advanced=advanced)
        finally:
            st.join_plan = None
        if joining:
            require(st.validator == self.identity and st.ledger.tip == advanced.tip, "incomplete enrollment")
            self._observed.clear()
        else:
            self._observed.append(row)


def pool_type(campaign):
    class JoinPool(campaign.OperatorPool):
        def __init__(self):
            self.server = Popen([sys.executable, "-IB", str(Path(__file__).resolve()), "worker"],
                                stdin=PIPE, stdout=PIPE, text=True)
    return JoinPool


if __name__ == "__main__":
    require(sys.argv[1:] == ["worker"] and sys.flags.isolated and __debug__, "isolated TEST worker only")
    from qualification import component_worker_pool
    cc.ComponentBlockStore = JoinStore
    component_operator.ObservedComponentNode = JoinNode
    gc.disable()
    gc.freeze()
    component_worker_pool.serve()
