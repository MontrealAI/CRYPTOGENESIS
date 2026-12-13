"""Extra checks for a fresh exact 250. Requires the native account and pinned inventory."""
from hashlib import sha256

from combined_250 import PIN, TRIAL
from exact_duty import parse
from duty_cpu import Split
from follower_phases import account
from exact_ladder import FAILED_250, geometry, require

# Original full observed interval h501..706. Use integer cross multiplication
# instead of comparing rounded rates. This is not a whole-job fit calculation.
BASE_MS, BASE_HEIGHTS, CUT_PER_100000 = 10_133_815, 206, 34_714
NS = 1_000_000


def integer(x):
    return type(x) is int and x >= 0


def duty_ms(window, stage):
    start, end = window["start_utc_ms"], window["end_utc_ms"]
    require(integer(start) and integer(end) and end > start and
            window["start_after_height"] == stage["first"]-1 and
            window["end_height"] == stage["last"], "incorrect service window")
    heights = stage["last"]-stage["first"]+1
    require((end-start)*BASE_HEIGHTS*100000 <= BASE_MS*heights*(100000-CUT_PER_100000),
            "live duty time reduction below 34.714%")
    return end-start


def verify(folder, plan, receipt, blocks):
    stage = geometry(250)
    trial = plan["projection"]["combined_trial"]
    require(plan["stage"] == stage and plan["host"]["run"] not in FAILED_250
            and trial["adapter"] == TRIAL and trial["basis_sha256"] == PIN
            and trial["parent_run"] == 49030351092, "wrong service basis")
    window = receipt["duty_window"]
    elapsed = duty_ms(window, stage)
    roles = set(window["common_synchronized"])
    require(roles == {f"seat-{i}" for i in range(stage["operators"])}, "wrong service roster")
    elections = {x["height"]: x for x in receipt["duty_audit"]["verified_elections"]}
    handoff, payment = stage["handoff"], stage["settlement"]
    first, last = stage["first"], stage["last"]
    cold = parse((folder/"native/cold-proof-recovery.json").read_bytes())
    parked = cold["returning_role"]
    require(parked in elections[handoff]["outgoing"] and parked not in elections[handoff]["incoming"]
            and cold["checkpoint"]["height"] == first-1 and integer(cold["recovery_ms"])
            and cold["recovery_ms"] <= 30000, "wrong returning worker or clock")
    digest = sha256()
    last_end = 0
    followers = []
    committee = set(elections[handoff]["outgoing"])
    cpu = Split()
    served = set()
    totals = [0]*4
    with ((folder/"combined-service.jsonl").open("rb") as src,
          (folder/"native/local-runtime-samples.jsonl").open("rb") as runtime):
        for _ in range(first-1):
            require(runtime.readline(), "missing runtime prefix")

        def take():
            raw = src.readline()
            digest.update(raw)
            row = parse(raw)
            require(row["complete"] is True, "interrupted service trace")
            return row

        for h in range(handoff, last+1):
            row = take()
            begin, end = row["start_ns"], row["end_ns"]
            require(row["height"] == h and integer(begin) and integer(end) and begin < end
                    and row["outstanding"] == [], "service order or convergence")
            if h in (handoff, payment):
                # Only these two calls carry the original overlapping submission
                # clocks into collect. Retention happens inside the traced call.
                block = blocks[h-1]
                retained = block["submission_to_retention_ms"]
                require(block["height"] == h and integer(retained) and retained <= 100000
                        and retained*NS <= end-begin+NS//2, "retention outside handoff clock")
            if h == payment:
                offset = begin-motion
                require(motion <= begin < last_end < end and integer(row["payment_offset_ns"])
                        and row["payment_offset_ns"] == offset, "lost payment overlap")
            else:
                require(begin >= last_end and row["payment_offset_ns"] is None, "service clock reversal")
            if h == handoff:
                motion = begin
            if h == first:
                duty_start = begin
            last_end = end
            expected_masks = len(roles) if h in (handoff, payment, first, last) else None
            require(type(row["checked_leader_masks"]) is type(expected_masks) and row["checked_leader_masks"] == expected_masks, "missing CPU check")
            old = committee
            if h in elections:
                require(set(elections[h]["outgoing"]) == old, "changed committee")
                committee = set(elections[h]["incoming"])
            adjacent = old | committee
            served.update(adjacent)
            live = roles-{parked} if payment < h < first else roles
            seen = row["first_seen_ns"]
            require(row["adjacent"] == sorted(adjacent) and set(seen) == live
                    and all(integer(t) and t <= end-begin for t in seen.values()), "invalid peer trace")
            if h in (handoff, payment):
                require(max(seen.values()) <= retained*NS+NS//2, "peers after retention")
                if h == payment:
                    require(begin+min(seen.values()) >= previous_motion_end,
                            "payment observation before handoff collection returned")
                else:
                    previous_motion_end = end
            tail = max(seen[k] for k in live-adjacent)
            require(integer(row["follower_last_ns"]) and row["follower_last_ns"] == tail,
                    "wrong follower delay")
            if h >= first:
                observation = parse(runtime.readline())
                require(observation["height"] == h, "wrong CPU runtime height")
                cpu.add(row, {k:v["pid"] for k,v in observation["runtimes"].items()}, old, committee)
                values = account(row["follower_phases"], h, {k:v["pid"] for k,v in observation["runtimes"].items()},
                                 adjacent, served, end-begin)
                totals = [a+b for a,b in zip(totals, values, strict=True)]
                followers.append(tail)
            if h == first-1:
                restart = take()
                a, b = restart["cold_start_ns"], restart["cold_seen_ns"]
                require(restart["height"] == h and restart["role"] == parked
                        and integer(a) and integer(b) and end <= a <= b
                        and b-a <= cold["recovery_ms"]*NS+NS//2, "cold observation outside recovery")
                last_end = b
        require(not src.read(1), "unexpected extra service record")
    pin = digest.hexdigest()
    require((folder/"combined-service.sha256").read_bytes() ==
            f"{pin}  combined-service.jsonl\n".encode(), "service digest mismatch")
    # The UTC window encloses the monotonic collection calls. Allow 1 ms
    # for endpoint quantization. Neither clock may replace the original one.
    require(last_end-duty_start <= (elapsed+1)*NS, "duty clock shorter than observed collections")
    return dict(follower_phases=dict(zip(("checks", "verify_cpu_ns", "commits", "commit_cpu_ns"), totals, strict=True)),
                duty_cpu=cpu.summary(), trace_sha256=pin, duty_elapsed_ms=elapsed, duty_heights=len(followers),
                payment_offset_ns=offset, cold_seen_after_ns=b-a,
                max_duty_follower_observed_ns=max(followers), qualification_credit=False)
