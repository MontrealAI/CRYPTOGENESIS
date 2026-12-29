"""AURARCHY design companion. Disposable local TEST only, no network entry point."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from cryptogenesis import codec, ledger as L, evolution38 as E, founding37 as F
from cryptogenesis.founding37 import require
import aur_cases

REFERENCE = "31013c49e980b29e99586d317f2ee9263d7c807fc742047a1118a7a488bb45f9"
PACKAGE = "47258a2fc2182faea07820570e8f67e20b2a2d982a6f2f91009ec9a59d5a9ede"
BASE = "885c0ce34c1ffb123799c93f1ee375dcfb2f21f8"
WHEEL = "0b0b7397d30015f102b3ff05196baa829aa8e094719d6e7a9c33c5cd34ae05c3"
MISSIONS = dict(axiom="continuity", concord="voluntary cooperation",
                noesis="invention", veritas="evidence", praxis="operations",
                aeon="resilience", plenum="productive value", horizon="long-term capability")
# This fixture excludes author/replicator and operator/assessor combinations.
SEPARATE = ({"noesis", "veritas"}, {"praxis", "veritas"})


def manifest():
    return dict(base=BASE, review=PACKAGE, proposal=REFERENCE, wheel=WHEEL,
                profile="aurarchy-1-disposable-TEST", authority="none from design",
                scope="responsibility labels and one funded simulation under a separate C decision",
                modules={p.name: sha256(p.read_bytes()).hexdigest()
                         for p in (Path(__file__), Path(aur_cases.__file__))})


def commitment(obj):
    return sha256(codec.canonical(obj)).hexdigest()


def same(a, b):
    return codec.canonical(a) == codec.canonical(b)


def assignment(state, seat, missions):
    b, a = state["a27"], state["aur"]
    governor = b["seats"][seat]
    return dict(seat=seat, missions=sorted(missions), version=a["revision"]+1,
                control=governor["control"], eligibility=governor["evidence"],
                consent=True, interest="own portfolio", scope="advisory only",
                terms="unpaid within existing seat; voluntary release; preserve accrued rights",
                competence=commitment([seat, sorted(missions), governor["policy"]]))


def leads(a):
    return {k:v for k,v in a["missions"].items() if k in ("noesis","plenum","veritas")
            and not (k == "veritas" and v == "gov-1")}


def release(b, a):
    if a["permit"]:
        a["permit"] = {}
        b["remaining"] += 1


def charter(state, until):
    """One case file. Its signers approve all terms together, before any run."""
    b, a = state["a27"], state["aur"]
    return dict(case="wing", route="C", version=a["generation"]+1, expires=until,
                purpose="one remote comparison from supplied synthetic data",
                leads=leads(a), assignment_revision=a["revision"],
                interests={"gov-1":"inventor; recused from this decision"},
                assumptions=aur_cases.solar(0), mandate=F.SCOPE, epoch=b["epoch"],
                parties=dict(principal="human", delegate="agent", operator="admitter",
                             payer="reserve", recipient="provider"),
                rights="owner retains design; declining sites keep service; no site data",
                limits=dict(runs=1, total_TEST=1, fees=0, setup=0, service=1, exit=0,
                            delegation=False, tools=["solar"], field=False, purchase=False),
                delivery="record outcome or stop; keep incumbent, no live dependency",
                recovery="restore certified state, never repeat a completed run",
                result="unobserved; recognize no asset; compare independently before escalation",
                bindings={n:commitment(state["accounts"][n]["policy"])
                          for n in ("human", "agent", "provider", "reserve")})


class Companion(E.Evolution):
    def __init__(self, origin, trusted, crypto=None):
        super().__init__(origin, trusted, crypto)
        require(F.opening.PINS["package"] == PACKAGE and trusted["build"] == commitment(manifest()),
                "companion binding")
        self._state["aur"] = dict(revision=0, missions={}, generation=0, permit={},
                                  veto=False, result={}, recommendation={}, report="unchanged")

    def _apply(self, state, item, height):
        body = L._object(L._object(item, label="item").get("body"), label="body")
        action = body.get("action")
        b, a = state["a27"], state["aur"]
        if a["permit"] and height > a["permit"]["expires"]:
            release(b, a)
        if not (type(action) is str and action.startswith("aur-")):
            super()._apply(state, item, height)
            p = a["permit"]
            if p and (b["epoch"] != p["epoch"] or any(commitment(state["accounts"][n]["policy"]) != pin
                                                      for n,pin in p["bindings"].items())):
                release(b, a)
            return
        require(b["mode"] == "G", "ordinary authority required")
        L._object(item, {"body","signatures"}, "companion")
        data = L._object(body.get("data"), label="decision data")
        until = L._integer(body.get("until"), height, label="expiry")
        require(same(body, self.proposal(action, data, until)), "stale decision")
        sigs = L._object(item["signatures"], label="signatures")
        roles, accounts, voters = dict(b["roles"]), state["accounts"], b["seats"]

        def collective(required, recused=None):
            require(recused not in sigs, "recused voter")
            # Count against every seat, including the seat excluded above.
            self.check(sigs, body, required, roles, accounts, voters)

        def sole(name, policy):
            L._object(sigs, {name}, "single capacity")
            self._authorize(policy, sigs[name], F.message(name, body), [], all_keys=True)

        if action == "aur-assign":
            seat = L._identifier(data.get("seat"))
            names = data.get("missions")
            require(seat in voters and type(names) is list and all(type(n) is str for n in names),
                    "established Governor only")
            portfolio = set(names)
            require(len(names) == len(portfolio) and portfolio <= set(MISSIONS)
                    and not any(pair <= portfolio for pair in SEPARATE), "mission compatibility")
            require(same(data, assignment(state, seat, names)), "assignment scope or eligibility")
            active = a["missions"]
            keep = {k:v for k,v in active.items() if v != seat}
            require(not portfolio.intersection(keep), "release incumbent first")
            updated = dict(keep, **dict.fromkeys(names, seat))
            require(updated != active, "unchanged assignment")
            roles["accept"] = voters[seat]["policy"]
            collective({"founder","accept"}, seat)
            # No change to appointment, threshold, powers or earlier decisions.
            a.update(revision=data["version"], missions=updated)
            if a["permit"] and leads(a) != a["permit"]["leads"]:
                release(b, a)
        elif action == "aur-charter":
            require(not a["veto"] and not a["result"] and not a["permit"]
                    and not state["a28"]["dispute"], "mandate unavailable")
            expires = L._integer(data.get("expires"), height+1, label="term")
            require(same(data, charter(state, expires)), "case terms")
            require(b["remaining"] >= 1 and b["due"]+1 <= accounts["reserve"]["balance"], "funding")
            collective({"founder","reserve","provider","human","admitter"}, "gov-1")
            b["remaining"] -= 1
            a.update(generation=data["version"], permit=deepcopy(data))
        elif action in ("aur-veto", "aur-withdraw", "aur-suspend", "aur-revoke"):
            if action == "aur-revoke":
                sole("human", accounts["human"]["policy"])
            else:
                sole("founder", roles["founder"])
            require(same(data, dict(case="wing", version=a["generation"])), "case scope")
            if action in ("aur-suspend", "aur-revoke"):
                require(bool(a["permit"]), "no unused permit")
                release(b, a)
            else:
                require(a["veto"] == (action == "aur-withdraw"), "veto state")
                a["veto"] = not a["veto"]
        elif action == "aur-run":
            sole("agent", accounts["agent"]["policy"])
            p = a["permit"]
            require(p and not a["veto"] and height <= p["expires"] and not state["a28"]["dispute"],
                    "stopped or exhausted")
            require(p["epoch"] == b["epoch"] and all(
                commitment(accounts[n]["policy"]) == pin for n,pin in p["bindings"].items()),
                "changed electorate or principal")
            require(same(data, dict(version=a["generation"], output=aur_cases.solar())),
                    "outside simulation")
            b["due"] += 1
            a.update(permit={}, result=dict(authorized=commitment(p), actual=deepcopy(data),
                                             at=height, booked=0))
        elif action == "aur-recommend":
            sole("agent", accounts["agent"]["policy"])
            require(not a["recommendation"] and same(data, aur_cases.governance()), "proposal only")
            a["recommendation"] = deepcopy(data)
        elif action == "aur-reuse":
            study = a["recommendation"]
            require(study and a["report"] == "unchanged" and study["recommendation"] == "reuse"
                    and same(data, dict(study=commitment(study), change="one report, two judgments",
                                        fallback="unchanged")), "protection or scope")
            collective({"admitter"})
            a["report"] = "reuse"
        else:
            raise L.LedgerError("unknown companion action")
        b["sequence"] += 1
        b["anchor"] = codec.digest("aurarchy-test", [height, self.tip, body])
