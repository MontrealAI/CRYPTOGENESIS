from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.ledger import LedgerError
from qualification.distributed_peer import Peer, signed_message


class TimeoutRules:
    """Isolate SQLite and packet binding from reserve cryptography in unit controls."""

    def __init__(self, *, epoch=0):
        self.anchor = {"chain_id": "test-chain", "parent": "test-parent", "height": 1,
                       "epoch": epoch, "roster": "test-roster"}
        self.state = {"validators": dict.fromkeys(("v1", "v2", "v3", "v4"))}
        self.ledger = SimpleNamespace(quorum=3)
        self.proposals = ()

    @staticmethod
    def binding(message, suite):
        return digest("timeout-retention-unit-fixture", {"packet": message.hex(), "suite": suite})

    def authorize_packet(self, packet, message):
        signatures = packet["signatures"]
        if (set(signatures) not in ({"incumbent-a", "incumbent-b"}, {"incumbent-b", "reserve"})
                or any(value != self.binding(message, suite) for suite, value in signatures.items())):
            raise LedgerError("timeout fixture signature is outside the selected parent or route")

    def proof(self):
        packets = []
        for index, identity in enumerate(("v1", "v2", "v3")):
            packet = {"kind": "timeout", "round": 0, "validator": identity}
            suites = ("incumbent-b", "reserve") if index == 2 else ("incumbent-a", "incumbent-b")
            message = signed_message(self, packet)
            packet["signatures"] = {suite: self.binding(message, suite) for suite in suites}
            packets.append(packet)
        return packets


@contextmanager
def peer_at(path, rules):
    with closing(sqlite3.connect(path, isolation_level=None)) as db:
        endpoint = SimpleNamespace()
        yield Peer("v4", None, db, rules, [], {}, endpoint, None)


class PeerTimeoutRetentionTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "round.sqlite3"
        self.rules = TimeoutRules()
        self.proof = self.rules.proof()

    def test_restart_replays_and_relays_the_exact_mixed_route_quorum(self):
        with peer_at(self.path, self.rules) as peer:
            for packet in self.proof:
                peer.receive(packet)
            self.assertEqual(peer.number, 0)
            peer.consensus()
            self.assertEqual(peer.number, 1)
            self.assertEqual(peer.db.execute("SELECT proof FROM peer_timeouts").fetchone(), (canonical(self.proof),))

        with peer_at(self.path, self.rules) as restarted:
            self.assertEqual(restarted.number, 1)
            self.assertEqual(restarted.own, {})
            self.assertEqual(restarted.quorum("timeout", 0), self.proof)
            with peer_at(self.path.with_name("other.sqlite3"), self.rules) as other:
                for packet in loads(restarted.server.wire):
                    other.receive(packet)
                other.consensus()
                self.assertEqual(other.number, 1)
                self.assertEqual(other.quorum("timeout", 0), self.proof)

    def test_interrupted_advance_commits_neither_position_nor_proof(self):
        with peer_at(self.path, self.rules) as peer:
            for packet in self.proof:
                peer.receive(packet)
            peer.db.execute("""CREATE TRIGGER abort_advance BEFORE INSERT ON peer_state
                               WHEN NEW.name='round' BEGIN SELECT RAISE(ABORT, 'controlled write stop'); END""")
            with self.assertRaisesRegex(sqlite3.IntegrityError, "controlled write stop"):
                peer.consensus()
            self.assertEqual(peer.number, 0)
            self.assertEqual(peer.db.execute("SELECT * FROM peer_timeouts").fetchall(), [])
            self.assertEqual(peer.db.execute("SELECT * FROM peer_state").fetchall(), [])
            peer.db.execute("DROP TRIGGER abort_advance")
            peer.consensus()
            self.assertEqual(peer.number, 1)

    def test_legacy_position_backfills_only_a_complete_current_parent_quorum(self):
        with peer_at(self.path, self.rules) as peer:
            peer.db.execute("INSERT INTO peer_state VALUES ('round', 1)")
        with peer_at(self.path, self.rules) as legacy:
            self.assertEqual(legacy.number, 1)
            self.assertEqual(legacy.quorum("timeout", 0), [])
            for packet in TimeoutRules(epoch=1).proof():
                legacy.receive(packet)
            self.assertEqual(legacy.quorum("timeout", 0), [])
            for packet in self.proof[:-1]:
                legacy.receive(packet)
            self.assertEqual(legacy.db.execute("SELECT * FROM peer_timeouts").fetchall(), [])
            legacy.receive(self.proof[-1])
            self.assertEqual(legacy.db.execute("SELECT proof FROM peer_timeouts").fetchone(), (canonical(self.proof),))

    def test_restart_rechecks_retained_packet_authentication(self):
        with peer_at(self.path, self.rules) as peer:
            peer.db.execute("INSERT INTO peer_state VALUES ('round', 1)")
            peer.db.execute("INSERT INTO peer_timeouts VALUES (0, ?)", (canonical(TimeoutRules(epoch=1).proof()),))
        with self.assertRaisesRegex(LedgerError, "outside the selected parent"):
            with peer_at(self.path, self.rules):
                self.fail("a different epoch cannot supply prior timeout evidence")
