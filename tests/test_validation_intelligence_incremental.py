from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase, mock

from cryptogenesis.codec import digest
from cryptogenesis.peer_tls import Endpoint
from qualification.validation_intelligence import distributed, incremental, native, queue
from qualification.validation_intelligence.measure import workload


def _pin(height):
    return {"chain_id": digest("incremental-test", "chain"), "height": height,
            "tip": digest("incremental-test", ["tip", height]), "state_root": digest("incremental-test", ["root", height])}


def _mission(height):
    return {"version": 1, "id": f"native-{height}", "purpose": "Test checkpoint succession.",
            "claim": {"kind": "native-checkpoint", **_pin(height)}}


def _ledger(height):
    checkpoint = _pin(height)
    return SimpleNamespace(chain_id=checkpoint["chain_id"], height=height, tip=checkpoint["tip"],
                           state_commitment=lambda: checkpoint["state_root"])


def _trust(height):
    head = _pin(height)
    head["block_id"] = head.pop("tip")
    return {"schema": incremental.TRUST, "policy": {}, "policy_pin": digest("incremental-test", "witness"),
            "head": head}


class IncrementalTests(TestCase):
    def test_reject_ambiguous_or_unbounded_claims_before_read(self):
        same_height = _mission(2)
        same_height["claim"]["tip"] = digest("incremental-test", "different")
        inputs = ([_mission(2), same_height], [_mission(native.MAX_HEIGHT + 1)], [])
        with mock.patch.object(incremental, "read_document") as read:
            for missions in inputs:
                with self.assertRaises(native.ContractError):
                    incremental.verify_successors(missions, "/unused")
            read.assert_not_called()

    def test_high_witness_bootstrap_checks_only_new_seals_with_exact_precedence(self):
        # A bounded suffix can start beyond the R2 lifetime height ceiling.
        start = 70
        heights = [start + 3, start, start + 2]
        with (mock.patch.object(incremental, "read_document", return_value={}),
              mock.patch.object(incremental, "_admitted_genesis", return_value=True),
              mock.patch.object(incremental, "_restore",
                                return_value=(_ledger(start), {"witness-key"}, "statement",
                                              {"issued_at": 10, "valid_until": 30})),
              mock.patch.object(incremental.native_history, "seal_reader",
                                return_value=mock.Mock(side_effect=lambda height: height)) as seals,
              mock.patch.object(incremental.native_history, "verify_certified",
                                side_effect=lambda prior, height, witness_keys: _ledger(height)) as check):
            result = incremental.verify_successors([_mission(h) for h in heights], "/unused", checkpoint="/unused",
                                                   trust=_trust(start), as_of=20)
        self.assertEqual(seals.return_value.call_args_list, [mock.call(h) for h in range(start + 1, start + 4)])
        self.assertTrue(all(call.kwargs["witness_keys"] == {"witness-key"} for call in check.call_args_list))
        self.assertEqual(result["verified_seals"], 3)
        self.assertEqual([row["observation"]["height"] for row in result["receipts"]], heights)

    def test_an_expired_live_anchor_cannot_publish_a_result_from_its_earlier_state(self):
        with (mock.patch.object(incremental, "read_document", return_value={}),
              mock.patch.object(incremental, "_admitted_genesis", return_value=True),
              mock.patch.object(incremental, "_restore",
                                return_value=(_ledger(7), (), "statement", {"issued_at": 10, "valid_until": 30})),
              mock.patch.object(incremental.time, "time", side_effect=[29, 30])):
            result = incremental.verify_successors([_mission(7)], "/unused", checkpoint="/unused", trust=_trust(7))
        self.assertEqual(result["mode"], "current-witness")
        self.assertEqual(result["receipts"][0]["reason"], "WITNESS_OUTSIDE_VALIDITY")


class DispatcherTests(TestCase):
    def test_reference_matches_original_receipts_even_with_malformed_and_duplicate_effects(self):
        for index in range(80):
            mission, evidence = workload(index)
            if mission["claim"]["kind"] != "escrow-reconciliation":
                continue
            for proof in (evidence, {"effects": [{"id": "bad", "kind": "payment", "amount": "0"}],
                                     "outstanding": "0"}, None):
                self.assertEqual(distributed.reference(mission, proof), queue.check(mission, proof))

    def test_oversized_aggregate_is_split_and_preserves_every_eligible_row(self):
        worker = distributed.Worker(Endpoint("127.0.0.1", 443, "test.example", "1" * 64), capacity=16)
        client = mock.Mock()
        client.post_json.side_effect = lambda _, __, request: distributed.compute(request)
        coordinator = distributed.Coordinator(client, [worker])
        with TemporaryDirectory() as path, closing(queue.open_queue(Path(path) / "queue.sqlite")) as db:
            queue.enqueue(db, [workload(i * 8) for i in range(9)])
            with mock.patch.object(distributed, "MAX_REQUEST", 1000):
                report = coordinator.run(db)
            self.assertEqual(report["completed"], 9)
            self.assertGreater(report["requests"], 1)
            self.assertEqual(report["wire_refused"], 0)
            self.assertEqual(queue.pending(db, 64), [])
