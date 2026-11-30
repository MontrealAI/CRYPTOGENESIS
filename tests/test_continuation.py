"""Verify recovery from primary process loss with independent relay state."""

from pathlib import Path
import select
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from cryptogenesis.archive import write_archive
from cryptogenesis.codec import canonical
from cryptogenesis.history import demo as witness_demo
from cryptogenesis.history_renewal import bootstrap
from cryptogenesis.node import NodeError
from cryptogenesis.operations import transfer
from cryptogenesis.continuation import continue_once
from cryptogenesis.ledger import envelope, tx_message
from cryptogenesis.network import Coordinator, LocalNetwork, initialize
from cryptogenesis.wallet import load_wallet, read_json, sign_message, write_json


CRASH_BOUNDARY = """
import signal
import sys
from pathlib import Path
from cryptogenesis.network import Coordinator
from cryptogenesis.operations import transfer

def before_certificate(*unused):
    # Freeze after native quorum voting, before any certificate is saved or delivered.
    print("votes persisted", flush=True)
    signal.pause()

Coordinator._save_certificate = before_certificate
transfer(Path(sys.argv[1]), "alice", "bob", 17)
"""


def _standby(primary, alternate):
    alternate.mkdir(mode=0o700)
    for name in ("genesis.json", "control.json", "endpoints.json"):
        write_json(alternate / name, read_json(primary / name))
    return Coordinator(alternate)


def _proposal(coordinator, ledger, amount):
    keys = load_wallet(coordinator.root / "wallets" / "alice.wallet.json", ledger.crypto)
    body = ledger.transaction("transfer", "alice", {"to": "bob", "amount": amount})
    transaction = envelope(body, sign_message(ledger.crypto, keys, tx_message(body)))
    return ledger.prepare_block([transaction])


class ContinuationTests(unittest.TestCase):
    def test_new_relay_rebuilds_native_quorum_after_primary_is_killed(self):
        with TemporaryDirectory(prefix="cg-crash-") as work:
            primary = Path(work) / "primary"
            initialize(primary)
            with LocalNetwork(primary):
                alternate = Path(work) / "standby"
                standby = _standby(primary, alternate)
                process = subprocess.Popen((sys.executable, "-c", CRASH_BOUNDARY, str(primary)),
                                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                try:
                    ready, _, _ = select.select([process.stdout], [], [], 30)
                    self.assertTrue(ready, "primary did not reach the durable vote boundary")
                    self.assertEqual(process.stdout.readline().strip(), "votes persisted")
                    self.assertIsNone(process.poll())
                finally:
                    if process.poll() is None:
                        process.kill()
                    _, errors = process.communicate(timeout=10)
                self.assertLess(process.returncode, 0, errors)
                self.assertEqual(standby.snapshot()[0].height, 0)
                self.assertFalse((alternate / "pending").exists())
                self.assertFalse((alternate / "wallets").exists())
                original, = (primary / "pending").glob("1-*.json")
                self.assertFalse(list((primary / "pending").glob("*-certified.json")))

                result = continue_once(standby)
                chain, blocks = standby.snapshot()
                self.assertEqual(result["status"], "continued")
                self.assertEqual(len(result["committed_nodes"]), 4)
                self.assertEqual(chain.height, 1)
                self.assertEqual(chain.state["accounts"]["bob"]["balance"], 17)
                self.assertEqual(blocks[0]["body"], read_json(original))
                self.assertEqual(continue_once(standby)["status"], "idle")

    def test_read_only_recovery_abstains_on_low_support_and_incompatible_locks(self):
        with TemporaryDirectory(prefix="cg-locks-") as work:
            primary = Path(work) / "primary"
            initialize(primary)
            with LocalNetwork(primary):
                coordinator = Coordinator(primary)
                ledger, _ = coordinator.snapshot()
                peers = coordinator.endpoints()
                first, second = _proposal(coordinator, ledger, 17), _proposal(coordinator, ledger, 18)
                context = {"chain_id": ledger.chain_id, "height": 1, "parent_hash": ledger.tip}
                first_peer, second_peer = coordinator.validators[:2]
                req = Request(peers[first_peer] + "/pending-vote", data=canonical(context),
                              headers={"Content-Type": "application/json"})
                with self.assertRaises(HTTPError) as rejected:
                    with urlopen(req, timeout=5):
                        self.fail("unauthenticated pending-vote request succeeded")
                self.assertEqual(rejected.exception.code, 403)
                rejected.exception.close()

                def vote(peer, proposal):
                    return coordinator._request(peers[peer], "/vote", data=proposal,
                                                token=coordinator.control["tokens"][peer])

                first_vote = vote(first_peer, first)
                self.assertEqual(continue_once(coordinator)["status"], "waiting_for_signed_support")
                vote(second_peer, second)
                result = continue_once(coordinator)
                self.assertEqual(result["status"], "held_conflicting_locks")
                self.assertEqual(coordinator.snapshot()[0].height, 0)
                self.assertEqual(vote(first_peer, first), first_vote)
                self.assertFalse((primary / "pending").exists())


    def test_witness_preflight_catches_up_cold_peer_and_rejects_untrusted_history(self):
        with TemporaryDirectory(prefix="cg-checkpoint-") as work:
            root = Path(work)
            primary = root / "primary"
            initialize(primary)
            with LocalNetwork(primary) as network:
                cold = network.validators[-1]
                network.stop_validator(cold)
                transfer(primary, "alice", "bob", 19)
                coordinator = Coordinator(primary)
                ledger, blocks = coordinator.snapshot()
                source = root / "public.jsonl"
                write_archive(source, ledger.genesis, blocks)
                now = int(time.time())

                def witness_state(name, stamp):
                    destination = root / f"{name}-bundle"
                    witness_demo(source, destination, at_unix=stamp)
                    state = root / f"{name}-state"
                    bootstrap(state, source, read_json(destination / "policy.json"),
                              (destination / "demo-policy-digest.txt").read_text().strip(),
                              read_json(destination / "checkpoint.json"), at_unix=stamp)
                    return state

                primary_pin = witness_state("fresh", now)
                expired_pin = witness_state("expired", now - 7200)
                network.start_validator(cold)
                standby = _standby(primary, root / "fresh-standby")
                self.assertEqual(standby._status(cold, standby.endpoints()[cold])["height"], 0)

                with patch.object(standby, "_request") as requests:
                    result = continue_once(standby, history_state=expired_pin)
                    self.assertEqual(result["status"], "checkpoint_unavailable")
                    self.assertIn("expired", result["detail"])
                    requests.assert_not_called()
                result = continue_once(standby, history_state=primary_pin)
                self.assertEqual(result["status"], "idle")
                self.assertEqual(result["checkpoint"]["block_id"], ledger.tip)
                self.assertIn(cold, result["synchronized_peers"])
                self.assertEqual(standby._status(cold, standby.endpoints()[cold])["height"], 1)

                wrong_tip = {**result["checkpoint"], "block_id": "0" * 96 + ":" + "0" * 96}
                with self.assertRaisesRegex(NodeError, "consistent with the retained checkpoint"):
                    standby.snapshot(checkpoint=wrong_tip)

                foreign = root / "foreign-genesis"
                initialize(foreign)
                unrelated = Coordinator(foreign)
                with patch.object(unrelated, "_request") as requests:
                    result = continue_once(unrelated, history_state=primary_pin)
                    self.assertEqual(result["status"], "no_verified_history")
                    self.assertIn("another genesis", result["detail"])
                    requests.assert_not_called()
