"""Read-only verification of the pinned paid-seven-v1 diagnostic. No admission."""
from hashlib import sha256

from cryptogenesis import ledger, native_committee_handoff as election, validator_registry_governance as registry
from qualification import committee_evidence, validator_certificate_duties
from qualification.unified_network import verify_certified
from qualification.unified_rules import StandardNativeLedger

VERSION = "paid-seven-v1"
ROLES = [f"seat-{i}" for i in range(7)]
ROTATIONS = [8, 11, *range(17, 45, 3)]
TRANSFERS = {9: 13, 12: 17, 13: 11, 14: 7, **dict.fromkeys(range(15, 43, 3), 1), 47: 19}


def check(condition, reason):
    if not condition:
        raise ValueError("paid-seven-v1: " + reason)


def window_ok(plan, window, audit, samples, required, epochs):
    draws = plan["rotations"]
    if (required != 7 or epochs != 12 or plan["smoke_schedule"] != VERSION
            or not plan["generated_at_ms"] <= window["start_utc_ms"] < window["end_utc_ms"]
            or plan["chain_id"] != audit["checkpoint"]["chain_id"]
            or plan["missing"] or plan["disjoint_required"] or plan["disjoint"] or audit["handoff"] != {
                "height": 11, "disjoint": False} or audit["queued_17_test"] != [12]
            or not plan["last_epoch"] == window["selection_epoch_limit"] == window["last_selection_epoch"] == 12
            or not plan["eligible"] == window["common_synchronized"] == window["scheduled"] == window["performed"] == ROLES
            or draws != audit["verified_elections"] or [r["epoch"] for r in draws] != list(range(1, 13))
            or [r["height"] for r in draws] != ROTATIONS
            or [len(r["outgoing"]) for r in draws] != [4, 5, 4] + [6]*9
            or [len(r["incoming"]) for r in draws] != [5, 4] + [6]*10
            or any(a["incoming"] != b["outgoing"] for a, b in zip(draws, draws[1:]))
            or window["start_after_height"] != 14 or window["end_height"] != 44
            or audit["observed_heights"] != list(range(15, 45)) or audit["certified_duty_heights"] != 30
            or not audit["counts"]["scheduled_duties"] == audit["counts"]["performed_duties"] == 174
            or audit["checkpoint"]["height"] != 47 or [s["height"] for s in samples] != list(range(1, 48))
            or plan["proposal_tips"] != [s["tip"] for s in samples]):
        return False
    pids = None
    for index, sample in enumerate(samples[14:44]):
        draw = draws[2 + index // 3]
        rotation = index % 3 == 2
        active = draw["incoming" if rotation else "outgoing"]
        workers = sample["runtimes"]
        current = {r: w["pid"] for r, w in workers.items()}
        if (sorted(current) != ROLES or len(set(current.values())) != 7 or pids and current != pids
                or rotation and sample["tip"] != draw["tip"]
                or any(w["active"] is not (r in active) or w["tip"] != sample["tip"] or w["height"] != sample["height"]
                       for r, w in workers.items())):
            return False
        pids = current
    return True


def check_body(h, body, balances, outgoing):
    """Derive every debit and credit without the producer or the ledger fee splitter."""
    kind, payload = body["kind"], body["payload"]
    if h in TRANSFERS:
        amount = TRANSFERS[h]
        check(kind == "transfer" and body["actor"] == "alice" and payload == {"to": "bob", "amount": amount, "fee": 60},
              f"incorrect transfer at {h}")
        balances["alice"] -= amount + 60
        balances["bob"] += amount
        share, remainder = divmod(60, len(outgoing))
        check(not remainder and share >= 10, "unexpected fee split")
        for role in outgoing:
            balances["payee-" + role] += share
    elif h in (1, 3, 5):
        account = f"payee-seat-{4+h//2}"
        check(kind == "sponsor_account" and payload["account"] == account and payload["amount"] == 0,
              "incorrect opening allocation")
        balances[account] = 0
    else:
        check(kind == ledger.SOV_DYNAMIC_ROSTER_OPERATION, f"incorrect action at {h}")
        change = payload["change"]
        if h in (2, 4, 6, 45, 46):
            check(change["kind"] == {45: registry.EXIT, 46: registry.ROTATE_TEST_KEYS}.get(h, registry.REGISTER),
                  f"incorrect lifecycle action at {h}")
        elif h in ROTATIONS:
            check(change["kind"] == election.ROTATE and change["selection_epoch"] == ROTATIONS.index(h)+1,
                  "rotation at wrong epoch")
        else:
            epoch = ROTATIONS.index(h+1)+1
            seed = sha256(f"MontrealAI/CRYPTOGENESIS#184/paid-seven-v1/{epoch}".encode()).hexdigest()
            check(change["kind"] == election.COMMIT and change["selection_epoch"] == epoch
                  and change["seed"] == seed, "wrong commitment or seed")


def reconcile(public, report, plan):
    genesis, read = validator_certificate_duties.read_archive(public, "component")
    chain = StandardNativeLedger(genesis)
    check(report["scope"] == committee_evidence.LIVE and report["smoke_schedule"] == VERSION
          and report["test_supply"] == 1000 and report["duty_committee_size"] == 6
          and genesis["native_fees"] == {"transfer": 60, "registration": 0, "collector": "fees"}
          and genesis["validator_economics"]["share_bps"] == 10000, "wrong smoke profile")
    balances = {"alice": 1000, "bob": 0, "fees": 0, **{"payee-"+r: 0 for r in ROLES[:4]}}
    check({k: v["balance"] for k, v in chain._state["accounts"].items()} == balances, "opening balances")
    for h in range(1, 48):
        seal = read(chain, h)
        advanced = verify_certified(chain, seal)
        tx, = seal["native_block"]["body"]["transactions"]
        check_body(h, tx["body"], balances, sorted(chain._state["validators"]))
        check(balances == {k: v["balance"] for k, v in advanced._state["accounts"].items()}
              and sum(balances.values()) == 1000 and advanced.tip == plan["proposal_tips"][h-1]
              and advanced.tip == report["blocks"][h-1]["checkpoint"]["tip"], f"forecast or balance mismatch at {h}")
        if h == 44:
            retired, = set(ROLES) - set(advanced._state["validators"])
            rewards = {r: balances["payee-"+r] for r in ROLES}
            check(rewards == plan["rewards_before_exit"] and min(rewards.values()) > 0
                  and retired == report["permanently_exited"]
                  and rewards[retired] == report["retirement_retained_paid_reward"], "unpaid or wrong retiree")
        chain = advanced
    check(balances == plan["terminal_balances"] and balances["alice"] == 23 and balances["bob"] == 77
          and balances["payee-"+retired] == rewards[retired], "incorrect terminal allocation")
    return dict(schedule=VERSION, rewards_before_exit=rewards, retired=retired, terminal_balances=balances)
