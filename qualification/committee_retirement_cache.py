"""Reuse a continuously verified TEST prefix only to refuse a parked process.

The single-threaded keyless launcher owns the public cursor. Its forked child
can append exactly one verified exit to that role's retained seals. This
helper cannot install voting authority or supply state to a signing process.
"""

from contextlib import closing
from itertools import zip_longest
from pathlib import Path
from sqlite3 import connect

from cryptogenesis.codec import canonical
from cryptogenesis.ledger import COMMITTEE_TEST_PROFILE, LedgerError, block_id
from cryptogenesis.research_storage import sha256
from cryptogenesis.wallet import read_json
from cryptogenesis.wallet_storage import private_lock

from . import proof_components as pages
from .committee_test_transport import CommitteeTestTransport, permanently_exited
from .component_consensus import ComponentBlockStore, ComponentCrypto
from .component_directory import PagedEndpoints
from .unified_network import verify_certified
from .unified_rules import StandardNativeLedger


def seal_commitment(scope, record):
    """Normalize only whether the verified seal arrived locally or via sync."""
    if set(record) != {"source", "seal"} or record["source"] not in ("local-quorum", "peer-sync"):
        raise LedgerError("unexpected TEST certificate carrier")
    prepared = pages.prepare({"source": "peer-sync", "seal": record["seal"]}, "seal", scope)
    return bytes.fromhex(prepared.manifest["root"])


class PublicCursor:
    def __init__(self, archive, library, identity):
        self.archive = Path(archive)
        self.provider = sha256(Path(library).read_bytes())
        self.chain = StandardNativeLedger(read_json(self.archive / "genesis.json"), ComponentCrypto(Path(library)))
        if (self.chain.genesis.get("validator_capacity") != COMMITTEE_TEST_PROFILE
                or not self.chain.committee_test or self.chain.chain_id != identity):
            raise LedgerError("a pinned rotating TEST genesis is required")
        self.verified = []
        self.feed = None
        if "test_federation" in self.chain.genesis:
            from .federation_history_feed import FederationHistoryFeed
            self.feed = FederationHistoryFeed(self.archive / "verified-feed", self.chain, receipt_budget=1024)

    def advance(self, height, other_public_seals=()):
        if height != self.chain.height + 1:
            raise LedgerError("public cursor requires the next contiguous height")
        if self.feed is not None:
            self.feed.catch_up()
            if self.feed.blocked:
                raise LedgerError("federation cursor cannot use unverified TEST history")
        scope = pages.anchor(self.chain)
        record = pages.load(self.archive / "seals" / f"{height:08d}", "seal", scope)
        advanced = verify_certified(self.chain, record["seal"])
        commitments = {seal_commitment(scope, record)}
        observed_files = set()
        for folder in other_public_seals:
            folder = Path(folder)
            metadata = (folder / "manifest.json").stat(follow_symlinks=False)
            file_id = (metadata.st_dev, metadata.st_ino)
            if file_id in observed_files:
                continue
            observed_files.add(file_id)
            alternative = pages.load(folder, "seal", scope)
            digest = seal_commitment(scope, alternative)
            if digest in commitments:
                continue
            # Distinct valid threshold subsets may certify one exact block.
            # Authenticate every alternative under the same outgoing committee.
            candidate = verify_certified(self.chain, alternative["seal"])
            if (candidate.height != advanced.height or candidate.tip != advanced.tip
                    or candidate.state_commitment() != advanced.state_commitment()):
                raise LedgerError("different certified decision at a single TEST height")
            commitments.add(digest)
        # At most one digest per distinct retained seal per height. This index
        # follows the physically bounded certified archive, never the roster alone.
        self.verified.append(frozenset(commitments))
        self.chain = advanced
        return self.chain.tip

    def match_public_archive(self, seals, index):
        """Check every local page and native index commitment against prior verification."""
        for height, row in zip_longest(range(1, self.chain.height + 1), index):
            if not row or height is None or row[0] != height:
                raise LedgerError("noncontiguous retained TEST block references")
            folder = seals / f"{height:08d}"
            scope = read_json(folder / "manifest.json")["anchor"]
            record = pages.load(folder, "seal", scope)
            block = record["seal"]["native_block"]
            if (row[1] != block_id(block["body"]) or
                    row[2] != ComponentBlockStore.reference + sha256(canonical(block))):
                raise LedgerError("retained TEST block reference differs from its native seal")
            if seal_commitment(scope, record) not in self.verified[height - 1]:
                raise LedgerError(f"unverified parked TEST proof at height {height}")

    def matches_exit(self, identity, role, retirement):
        if retirement is not None:
            return True
        # Normal operator startup gets no retirement flag. Its only shortcut
        # is a verified local next seal that permanently excludes this role.
        if identity in self.chain._state["validators"] or permanently_exited(self.chain, identity):
            return False
        target = role / "seals" / f"{self.chain.height + 1:08d}"
        if not (target / "manifest.json").exists():
            return False
        seal = pages.load(target, "seal", pages.anchor(self.chain))["seal"]
        return permanently_exited(verify_certified(self.chain, seal), identity)

    def hold(self, initial, identity, role, library_pin, topology, retirement, pool, reservation):
        parent = self.chain
        if (initial.chain_id != parent.chain_id or self.provider != library_pin or not initial.committee_test
                or identity in parent._state["validators"] or permanently_exited(parent, identity)
                or pool is None or reservation is None):
            raise LedgerError("offline retirement requires the verified parked TEST parent")
        directory = role / "native"
        database = directory / "ledger.sqlite3"
        if directory.is_symlink() or database.is_symlink():
            raise LedgerError("invalid TEST block index")
        seals = role / "seals"
        target = seals / f"{parent.height + 1:08d}"
        with private_lock(directory / "process.lock"), closing(connect(database.absolute().as_uri() + "?mode=ro",
                                                                      uri=True, timeout=1)) as connection:
            connection.execute("BEGIN")
            metadata = dict(connection.execute("SELECT key, value FROM metadata WHERE key IN ('validator', 'genesis')"))
            if metadata != {"validator": identity, "genesis": canonical(parent.genesis).decode()}:
                raise LedgerError("offline TEST role or chain differs from the private store")
            retained = [int(x.name) for x in seals.iterdir() if x.name.isdecimal()]
            expected = parent.height + (1 if retirement is None else 0)
            if sorted(retained) != list(range(1, expected + 1)):
                raise LedgerError("retirement must extend the exact retained TEST history")
            self.match_public_archive(seals, connection.execute("SELECT height,id,data FROM blocks ORDER BY height"))
            scope = pages.anchor(parent)
            record = pages.load(retirement if retirement is not None else target, "seal", scope)
            seal = record["seal"]
            advanced = verify_certified(parent, seal)
            pins = () if isinstance(topology.endpoints, PagedEndpoints) else topology.allowed_clients()
            transport = CommitteeTestTransport(topology.endpoints, pins)
            for transaction in seal["native_block"]["body"]["transactions"]:
                transport.check_intent(parent, transaction)
            transport.allowed_at(advanced)
            if not permanently_exited(advanced, identity):
                raise LedgerError("offline retirement proof does not retire this TEST committee identity")
            if retirement is not None:
                # This is exactly the durable-first phase of normal seal installation.
                # Never write native metadata, private vote locks or signer credentials.
                prepared = pages.prepare({"source": "peer-sync", "seal": seal}, "seal", scope)
                reservation.publish(target, prepared)
                if pages.load(target, "seal", scope)["seal"] != seal:
                    raise LedgerError("offline exit readback disagrees")
        raise LedgerError("the retained certified retirement holds this TEST operator")
