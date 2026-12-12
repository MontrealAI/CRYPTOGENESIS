"""Synthetic TEST structures. No live or certification credit."""
import copy
from unittest import TestCase

from scripts.scale_test import federation_capacity as cap, host_ladder as ladder, receipt_bridge
from tests.test_federation_capacity import trial


def envelope(n=250, **changes):
    host = dict(run=1, attempt=1, free_bytes=600*ladder.GIB, free_inodes=20_000_000,
                available_kib=80*1024**2, effective_cores=8, busy_fraction=.01, fd_soft=65536, spare_tasks=None)
    return ladder.budget(n, host | changes, "a"*40, "b"*40)


def structure(plan):
    stage = plan["stage"]
    n, last, epochs = (stage[k] for k in ("operators", "last", "epochs"))
    row = trial("last")
    roles = [f"seat-{i}" for i in range(n)]
    groups = [roles[:4], roles[:5], roles[5:9]]
    groups += [sorted(roles[i%(n//5)*5:i%(n//5)*5+5]) for i in range(epochs-2)]
    heights = list(range(2*n+1,last+1))
    draws = [dict(epoch=e, height=h, outgoing=groups[e-1], incoming=groups[e], tip=f"draw{e}")
             for e,h in enumerate([2*n-6,2*n-3,*heights[1::2]],1)]
    audit = row["duty_audit"]
    retired = min(set(roles)-set(groups[-1]))
    rotated = groups[-1][0]
    identities = {k: sorted(roles) for k in ("scheduled","performed","certificate_included")}
    included = 2*(3+4*(epochs-3))
    audit.update(verified_elections=draws, certified_duty_heights=len(heights), observed_heights=heights,
                 duty_identities=identities, handoff=dict(height=2*n-3,disjoint=True), queued_17_test=[2*n-2],
                 exit_events=[[last+1,retired]], key_events=[[last+2,rotated]], successor_signed={rotated:True})
    audit["checkpoint"]["height"] = last+3
    audit["counts"].update(performed_duties=stage["duties"], scheduled_duties=stage["duties"],
                           certificate_included_duties=included)
    row["parked_restart"].update(role=retired, height=last, discovered_height=last, proof_count=last,
                                 indexed_verified=last, tip=draws[-1]["tip"])
    row.update(keyless_prefix_replay_height=last+3, certified_common_positions=heights)
    row["campaign_export"].update(envelope=cap.fingerprint(plan), checkpoint_sha256=cap.fingerprint(audit["checkpoint"]),
                                  schedule=cap.fingerprint(draws), roster=cap.fingerprint(sorted(roles)))
    row["duty_window"].update(**identities, common_synchronized=sorted(roles), last_selection_epoch=epochs,
                              selection_epoch_limit=epochs, start_after_height=2*n, end_height=last)
    row["metrics"]["duty_resource_cost"]["operators"]["processes"] = n
    row["metrics"].update(shared_pool_bytes=410000000, peak_pss_kib=8500000, mean_cpu_cores=7,
                          bytes_per_checkpoint=410000000/(last+3),
                          workspace_free_bytes_minimum_sampled=plan["limits"]["minimum_workspace_free_bytes"])
    return row


class LadderTests(TestCase):
    def test_exact_geometry(self):
        for n, width, last, duties in ((250,160,816,1578),(500,160,1316,1578),(1000,203,2402,2008)):
            s = ladder.geometry(n)
            self.assertEqual((s["epochs"],s["last"],s["duties"]),(width,last,duties))
            plan = envelope(n)
            row = structure(plan)
            binding = row["campaign_export"].copy()
            verify = lambda r: ladder.check_receipt(r,plan,binding)
            verify(row)
            with self.assertRaises(ValueError):
                cap._trial(row)
            self.assertEqual(receipt_bridge.refuse_mutations(row, verify), 70)
            for field in binding:
                changed = copy.deepcopy(row)
                changed["campaign_export"][field] = None
                with self.assertRaises(ValueError):
                    verify(changed)

    def test_shortfall_and_rewritten_budget(self):
        for changed in (dict(available_kib=4*1024**2),dict(free_bytes=10*ladder.GIB),
                        dict(busy_fraction=.9),dict(spare_tasks=100),dict(free_inodes=3),dict(attempt=2)):
            with self.assertRaises(ValueError):
                ladder.validate(envelope(**changed),250,"a"*40,"b"*40)
        plan = envelope()
        self.assertGreater(plan["runtime"]["public_proof_reservation_bytes"],cap.PROOF_BYTES)
        self.assertEqual(cap.PROOF_BYTES,335544320)
        for key in plan["limits"]:
            fake = copy.deepcopy(plan)
            fake["limits"][key] += 1
            with self.assertRaises(ValueError):
                ladder.validate(fake,250,"a"*40,"b"*40)
        for wrong in ((500,"a"*40,"b"*40),(250,"c"*40,"b"*40),(250,"a"*40,"d"*40)):
            with self.assertRaises(ValueError):
                ladder.validate(plan,*wrong)

    def test_terminal(self):
        rows = [dict(after=dict(balances={"alice":633,"bob":67,"fees":0,"payee-r":300},escrow=0),
                     balance_changes={"bob":19}) for _ in range(4)]
        reconciliation = dict(test_supply=1000,transitions=rows)
        report = dict(checkpoint=dict(height=4),test_supply=1000,permanently_exited="r",
                      retirement_retained_paid_reward=300)
        ladder.terminal(reconciliation,report)
        rows[-1]["balance_changes"]["bob"] = 18
        with self.assertRaises(ValueError):
            ladder.terminal(reconciliation,report)
