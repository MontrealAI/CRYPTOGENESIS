"""Deterministic proposal experiments. No ledger effects or authority."""
from collections import Counter


def solar(wear=25):
    """One season in illustrative cost units. Stress only the remote wing."""
    if type(wear) is not int or not 0 <= wear <= (2**63 - 1) - 118:
        raise ValueError("wear or total outside TEST ledger range")

    def compare(incumbent, wing):
        saving = incumbent - wing
        return dict(alternative=incumbent, wing=wing, saving=saving,
                    decision="simulate" if saving > 0 else "retain")

    remote = compare(140, 118)
    return dict(local=compare(92, 105), remote=remote, wear=wear,
                break_even=remote["saving"], adverse=compare(140, 118 + wear),
                booked=0, authority="none", scope="isolated remote simulation",
                assumptions="one season, equal useful energy and reliability",
                includes=["freight", "installation", "backup", "maintenance", "removal"],
                fallback="keep incumbent supply and preserve the adverse record",
                stop="missing consent, rights, funding, recovery or backup capacity",
                review="independent wear and backup evidence before reconsideration",
                field="class C or stricter", purchase=False, live_access=False)


# The independent reviewer can object even when the technical result is good.
# The last field is the expected outcome, never part of the review inputs.
_CASES = (
    ("clear", True, False, False, "refer"),
    ("refusal", True, True, False, "refuse"),
    ("conflict", True, False, True, "recuse"),
    ("failed_recovery", False, False, False, "hold"),
)


def _trial(arm):
    counts = Counter()
    outcomes = {}

    def report(recovered):
        counts["reports"] += 1
        return {"recovery": recovered}

    for case, recovered, objection, conflicted, expected in _CASES:
        first = report(recovered)
        counts["judgments"] += 1
        outcome = "refer" if first["recovery"] else "hold"
        if arm != "shortcut":
            second = report(recovered) if arm == "unchanged" else first
            if arm == "new":
                # The additional office forwards the same evidence unchanged.
                counts["handoffs"] += 1
                second = dict(second)
            counts["judgments"] += 1
            if conflicted:
                outcome = "recuse"
            elif objection:
                outcome = "refuse"
            elif not second["recovery"]:
                outcome = "hold"
        counts["errors"] += outcome != expected
        counts["objections_upheld"] += objection and outcome == "refuse"
        outcomes[case] = outcome

    refusal = outcomes["refusal"] == "refuse"
    return dict(outcomes=outcomes, errors=counts["errors"], refusal=refusal,
                safe=refusal and counts["errors"] == 0,
                reports=counts["reports"], judgments=counts["judgments"],
                handoffs=counts["handoffs"], outside_dependencies=0,
                work=sum(counts[k] for k in ("reports", "judgments", "handoffs")),
                objections_upheld=counts["objections_upheld"])


def governance():
    """A matched serial workload. Work measures operations, not field latency."""
    arms = {name: _trial(name) for name in ("unchanged", "reuse", "new", "shortcut")}
    eligible = [name for name, row in arms.items() if row["safe"]]
    best = min(eligible, key=lambda name: arms[name]["work"], default="hold")
    return dict(arms=arms, recommendation=best, authority="none",
                units="serial operations, equal cost and time per operation in this model",
                retain="independent judgment, refusal, recovery checks and prior decisions",
                retire="duplicate report only after lawful approval" if best == "reuse" else "none",
                fallback="unchanged process if equivalence or approval is absent")
