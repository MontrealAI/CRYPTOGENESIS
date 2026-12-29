"""Narrow experimental Class C path for independently contesting service evidence."""
from . import codec, ledger as L, founding37 as F
from .founding37 import require

PURPOSE = "contest-new-service-only"
COSTS = dict(setup=1, operation=1, recovery=1, exit=1, holder=0, third_party=0)
GOV = {"establish", "enroll", "activate", "contest", "resolve"}


def compare(level, absent=1):
    """Replay the same observations and outages with and without recusal.

    A technical fallback with the same path count is included. Reusing
    a reviewer as the source of a finding excludes that reviewer from
    its disposition. Rights and the three independent votes stay fixed.
    """
    L._integer(level, 1)
    L._integer(absent, 0, 4)
    results = {}
    for name, paths in [("unchanged", level), ("reuse", level+1), ("candidate", level+1)]:
        eligible = 4 - absent - int(name == "reuse")
        samples = []
        for lost in (0, level):
            for disputed in (False, True):
                # The last surviving route returns the same signed observation.
                observed = None if paths <= lost else disputed
                held = observed is not False
                resolved = observed is not None and (not held or eligible >= 3)
                samples.append(dict(lost=lost, dispute=disputed, held=held,
                                    correct=resolved and held == disputed))
        costs = dict(COSTS) if name != "unchanged" else dict.fromkeys(COSTS, 0)
        results[name] = dict(paths=paths, cases=samples, correct=sum(s["correct"] for s in samples),
                             eligible_reviewers=eligible, incremental=costs)
    return results


def select(arms):
    # Prefer no change then reuse on ties. Never weaken a required check.
    return next((name for name in ("unchanged", "reuse", "candidate")
                 if arms[name]["correct"] == len(arms[name]["cases"])), "hold")


def plan(level, name, predecessor):
    return dict(office=name, predecessor=predecessor, purpose=PURPOSE, level=level,
                comparison=compare(level), terms="unpaid-holder-replace-only-after-ready",
                remedy="review-and-governors", funding="reserve-to-provider")


class Evolution(F.TrialLedger):
    def __init__(self, origin, trusted, crypto=None):
        super().__init__(origin, trusted, crypto)
        require(F.PROFILE == "r38-disposable-test-1" and F.opening.PROFILE == "sovereign.r38.isolated.test.1",
                "wrong edition")
        self._state["a28"] = dict(active="", pending="", dispute="", offices={}, generation=0)

    def _distinct(self, state):
        b = state["a27"]
        seen = set()
        for policy in [*b["roles"].values(), *state["validators"].values(),
                       *(a[k] for a in state["accounts"].values() for k in ("policy", "recovery") if k in a),
                       *(s["policy"] for s in b["seats"].values()),
                       *(o["policy"] for o in state["a28"]["offices"].values() if "policy" in o)]:
            self._unique_genesis_keys(policy, seen)

    def _apply(self, state, item, height):
        b, e = state["a27"], state["a28"]
        offices = e["offices"]
        body = L._object(L._object(item, label="item").get("body"), label="body")
        action = body.get("action")
        if body.get("kind") != "a28":
            require(not (e["dispute"] and action == "commit"), "service evidence under review")
            if action == "appoint" and isinstance(body.get("data"), dict):
                require(all(o.get("control") != body["data"].get("control") for o in offices.values()),
                        "office control")
            super()._apply(state, item, height)
            self._distinct(state)
            return
        L._object(item, {"body", "signatures"}, "decision")
        require(type(action) is str and action in GOV and b["mode"] == "G", "not an admitted power")
        data = L._object(body.get("data"), label="action data")
        expected = self.office(action, data, L._integer(body.get("until"), height))
        require(codec.canonical(body) == codec.canonical(expected), "stale authority")
        name = L._identifier(data.get("office"))
        roles, accounts = dict(b["roles"]), state["accounts"]
        voters = b["seats"]
        sigs = L._object(item["signatures"], label="signatures")
        approvals = {"founder", "reserve", "provider", "admitter"}
        prior = e["active"]
        if action == "establish":
            require(not e["pending"] and not e["dispute"] and name not in offices, "pending or duplicate")
            level = e["generation"]+1
            proposed = plan(level, name, prior)
            require(codec.canonical(data) == codec.canonical(proposed), "unqualified design")
            arms = proposed["comparison"]
            require(select(arms) == "candidate", "reuse sufficient")
            cost = sum(COSTS.values())
            require(b["remaining"] >= cost and b["due"]+cost <= accounts["reserve"]["balance"], "coverage")
            if prior:
                roles["outgoing"] = offices[prior]["policy"]
                approvals.add("outgoing")
            self.check(sigs, body, approvals, roles, accounts, voters)
            b["remaining"] -= cost
            b["due"] += cost
            e["pending"] = name
            offices[name] = dict(plan=proposed, created=height, stage="established", electorate=b["epoch"])
        elif action in ("enroll", "activate"):
            require(name == e["pending"] and not e["dispute"], "no pending office or unresolved remedy")
            o = offices[name]
            if action == "enroll":
                L._object(data, {"office", "control", "policy", "voluntary", "conflict", "evidence"}, "holder")
                renew = o["stage"] == "enrolled" and o["electorate"] != b["epoch"]
                if renew:
                    require(all(data[k] == o[k] for k in ("policy", "control", "evidence")),
                            "renew only the same appointment")
                require((o["stage"] == "established" or renew) and data["voluntary"] is True
                        and data["conflict"] is False, "eligibility")
                control = L._identifier(data["control"])
                L._identifier(data["evidence"])
                require(control not in set(roles) | set(accounts) | set(state["validators"])
                        | {v["control"] for v in voters.values()}
                        | {v.get("control") for key, v in offices.items() if key != name}, "common control")
                policy = data["policy"]
                self._policy(policy, [], 1, admitted=L.PQ_ONLY_ALGORITHMS)
                roles["accept"] = policy
                self.check(sigs, body, {"founder", "accept"}, roles, accounts, voters)
                o.update(stage="enrolled", enrolled=height, policy=policy, control=control,
                         evidence=data["evidence"], electorate=b["epoch"])
                self._distinct(state)
            else:
                require(o["stage"] == "enrolled" and data == {"office": name}, "not enrolled")
                require(o["electorate"] == b["epoch"], "renew changed electorate")
                # The Founder authorized this precise deployment at establishment
                # and enrollment. No new discretion or extra Founder vote.
                roles["ready"] = o["policy"]
                self.check(sigs, body, {"ready", "admitter"}, roles, accounts, voters)
                if prior:
                    offices[prior].update(stage="retired", retired=height)
                o.update(stage="active", activated=height)
                e.update(active=name, pending="", generation=e["generation"]+1)
        elif action == "contest":
            require(name == prior and not e["dispute"], "inactive or duplicate")
            L._object(data, {"office", "finding"}, "scoped contest")
            L._object(sigs, {"holder"}, "holder only")
            self._authorize(offices[name]["policy"], sigs["holder"], F.message("holder", body), [], all_keys=True)
            e["dispute"] = L._identifier(data["finding"])
        else:
            require(name == prior and e["dispute"] and data == {"office": name, "finding": e["dispute"],
                    "decision": "corrected"}, "wrong remedy")
            self.check(sigs, body, set(), roles, accounts, voters)
            e["dispute"] = ""
        b["sequence"] += 1
        b["anchor"] = codec.digest("office38", [height, self.tip, body])

    def office(self, action, data, until=None):
        return dict(self.proposal(action, data, until), kind="a28")
