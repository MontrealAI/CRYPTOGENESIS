import unittest
from ladder import schedule, NS
from native_pilot import validate, select, snapshot, SEATS


class NativePilot(unittest.TestCase):
    def test_separate_workloads(self):
        for kind in ("payment", "job", "refund"):
            validate(schedule(kind, 1, pilot=True), 64 * NS)

    def test_mutated_schedule(self):
        for key, value in [("due_ns", 1), ("actor", "worker"), ("amount", 10**5), ("final_ns", 1)]:
            rows = schedule("payment", 1, pilot=True)
            rows[0][key] = value
            with self.assertRaises(ValueError):
                validate(rows, 64 * NS)
        with self.assertRaises(ValueError):
            validate(schedule("payment", 1), 64 * NS)

    def test_ready_actor_bypasses_pending_nonce(self):
        rows = schedule("payment", 1, pilot=True)
        actions = {r["id"]: [(r["actor"], "transfer", {})] for r in rows}
        for r in rows:
            r.update(heights=[])
        self.assertEqual([r for r, _ in select(rows, actions, {}, NS-1)], rows[:1])
        self.assertEqual([r for r, _ in select(rows, actions, {}, 50 * NS)], rows[:2])
        self.assertEqual([r for r, _ in select(rows, actions, {"alice"}, 50 * NS)], rows[1:2])
        rows[0]["final_ns"] = 10 * NS
        self.assertEqual([r for r, _ in select(rows, actions, {"bob"}, 50 * NS)], rows[2:3])

    def test_next_stage_waits_for_certificate(self):
        row = dict(id="test", heights=[], due_ns=0)
        actions = {"test": [("sponsor", "commission"), ("worker", "submit")]}
        self.assertEqual(list(select([row], actions, {"sponsor"}, NS)), [])
        row["heights"].append(1)
        self.assertEqual(list(select([row], actions, {"sponsor"}, NS))[0][1][0], "worker")

    def test_missing_or_duplicate_worker(self):
        class Fixture:
            states = {r: dict(active=True, pid=i+1, height=0, tip="a") for i, r in enumerate(SEATS)}
            def _read_status(self, role):
                return self.states[role]
        f = Fixture()
        self.assertEqual(len(snapshot(f)), 7)
        f.states[SEATS[0]]["pid"] = 2
        with self.assertRaises(ValueError):
            snapshot(f)
        f.states[SEATS[0]] = None
        with self.assertRaises(ValueError):
            snapshot(f)


if __name__ == "__main__":
    unittest.main()
