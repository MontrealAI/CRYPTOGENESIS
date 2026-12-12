"""No network, no selection, no live tickets. Exercise the smoke's refusal boundaries."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from unittest import TestCase

from cryptogenesis import ledger
from qualification import committee_rotation_campaign as c
from scripts.scale_test import paid_seven as smoke, federation_capacity as cap, window_checks


class PaidSeven(TestCase):
    def test_pinned_seeds_and_coverage_heights(self):
        self.assertEqual(sha256("".join(c.smoke_seed(i) for i in range(1, 13)).encode()).hexdigest(),
                         "f23a247eb752197291f2657c861474e01fd32dd7794a6ed331167922bbe22824")
        for epoch, height in enumerate(smoke.ROTATIONS, 1):
            change = dict(kind=c.election.COMMIT, selection_epoch=epoch, seed=c.smoke_seed(epoch))
            body = dict(kind=ledger.SOV_DYNAMIC_ROSTER_OPERATION, payload=dict(change=change))
            smoke.check_body(height-1, body, {}, [])
            change["seed"] = "f"*64
            with self.assertRaises(ValueError):
                smoke.check_body(height-1, body, {}, [])

    def test_fee_schedule_refuses_substitution(self):
        balances = dict(alice=1000, bob=0, **{"payee-"+r: 0 for r in smoke.ROLES})
        for h, amount in sorted(smoke.TRANSFERS.items()):
            outgoing = smoke.ROLES[:5 if h == 9 else 4 if h <= 15 else 6]
            body = dict(kind="transfer", actor="alice", payload=dict(to="bob", amount=amount, fee=60))
            smoke.check_body(h, body, balances, outgoing)
            for key, value in [("amount", amount+1), ("fee", 59), ("to", "alice")]:
                bad = {**body, "payload": {**body["payload"], key: value}}
                with self.assertRaises(ValueError):
                    smoke.check_body(h, bad, balances, outgoing)
        self.assertEqual((balances["alice"], balances["bob"], sum(balances.values())), (23, 77, 1000))

    def test_no_other_campaign_or_offline_mode(self):
        with self.assertRaisesRegex(ledger.LedgerError, "restricted"):
            c._measure(None, None, operators=100, duty_epochs=160, paid_seven=True)
        with self.assertRaisesRegex(ledger.LedgerError, "offline input"):
            c.run(None, None, offline_export_fixture=True, paid_seven=True)

    def test_all_added_heights_all_processes_and_legacy_isolation(self):
        prior = json.loads((Path(__file__).parent / "fixtures/receipt-bridge-16585830134.json").read_bytes())
        self.assertEqual(cap.diagnostic_seven(prior)["qualifying_trials"], 0)
        with self.assertRaises(ValueError):
            cap.diagnostic_paid_seven(prior)
        audit, window = prior["duty_audit"], prior["duty_window"]
        draws = audit["verified_elections"]
        for draw, h in zip(draws, smoke.ROTATIONS, strict=True):
            draw.update(height=h, tip=str(h))
        window["end_height"] = 44
        audit["checkpoint"]["height"] = 47
        audit.update(observed_heights=list(range(15,45)), certified_duty_heights=30)
        audit["counts"].update(performed_duties=174, scheduled_duties=174)
        plan = dict(eligible=smoke.ROLES, rotations=deepcopy(draws), smoke_schedule=smoke.VERSION,
                    chain_id=audit["checkpoint"]["chain_id"], generated_at_ms=1, missing=[], disjoint_required=False,
                    disjoint=False, last_epoch=12, proposal_tips=list(map(str,range(1,48))))
        samples = [dict(height=h, tip=str(h)) for h in range(1,48)]
        for i, row in enumerate(samples[14:44]):
            roles = draws[2+i//3]["incoming" if i%3 == 2 else "outgoing"]
            row["runtimes"] = {r: dict(pid=j+1, active=r in roles, height=row["height"], tip=row["tip"])
                               for j,r in enumerate(smoke.ROLES)}
        args = plan, window, audit, samples, 7, 12
        self.assertTrue(smoke.window_ok(*args))
        self.assertFalse(window_checks.check_schedule(*args))
        for i in range(14,44):
            worker = samples[i]["runtimes"]["seat-0"]
            for k, v in (("pid", 55), ("active", not worker["active"]), ("tip", "-"), ("height", 0)):
                saved, worker[k] = worker[k], v
                self.assertFalse(smoke.window_ok(*args))
                worker[k] = saved
            plan["proposal_tips"][i] = "changed"
            self.assertFalse(smoke.window_ok(*args))
            plan["proposal_tips"][i] = str(i+1)
        for field in ("scheduled_duties", "performed_duties"):
            audit["counts"][field] -= 1
            self.assertFalse(smoke.window_ok(*args))
            audit["counts"][field] += 1
        audit["queued_17_test"].append(15)
        self.assertFalse(smoke.window_ok(*args))
