"""Two paid local TEST undertakings under one signed, conditional authorization."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from cryptogenesis import ledger as L, codec, evolution38 as E, founding37 as F
from cryptogenesis.founding37 import require
import aurarchy as A
from aurarchy import commitment, same
import rise_design
import rise_work as work
import rise_causal as causal

BASE = "f7305c4ec7000617e0884a286c8685ed7c3df992"
PACKAGE = "7b55d73ee082ad6fa95fc05280b81396d06e9c6b2e6a5b9045296488e3d788d9"
EXPANDED = "28488963dca44115918950fae09a87fba60e5d431e83129753f828fbba8f5415"
PREVIOUS = "80913062a4cea2aababa2c2df90fb09f95d33e56ca534957453d1ddb56978e63"
WHEEL = "10fead5fb067548ef495c5041e7c2b41ce64d572beaade9f56c63d383cdcedb4"
ADVICE = dict(holder="agent", mission="horizon", votes=0, scope="nonbinding observations only")
PARTIES = {"human", "provider", "agent"}
APPROVALS = PARTIES | {"founder", "admitter"}
# Single, fixed-price package per accepted result. No pay on nonacceptance.
COSTS = [dict(setup=1, execution=1, review=0, recovery=1, exit=1, fees=0),
         dict(setup=0, execution=3, review=0, recovery=1, exit=1, fees=0)]
GROSS = [9, 10]


def manifest():
    files = [Path(mod.__file__) for mod in (A, A.aur_cases, rise_design, work, causal)] + [Path(__file__)]
    return dict(base=BASE, review=PACKAGE, predecessor=PREVIOUS, proposal=A.REFERENCE, expanded=EXPANDED, wheel=WHEEL,
                profile="r311-disposable-test-1", scope=F.SCOPE, status="unsigned TEST rehearsal",
                rules=["8.8", "8.9", "8.10", "17.9", "A29", "Q19", "8.11", "16.6", "A30", "Q20"],
                offices=sorted(rise_design.DESIGN), formal="Governor", extra_votes=0,
                mission_terms="8.9 by exact source. Advisory while eligible. Voluntary release. Existing seat coverage.",
                controls="No review of own work. Prior claims survive. Unassigned work returns to the body.",
                modules={p.name: sha256(p.read_bytes()).hexdigest() for p in files})


def material(state):
    a, b = state["aur"], state["a27"]
    return dict(leads={k:v for k,v in a["missions"].items() if k in ("noesis","veritas","praxis","plenum")},
                bindings={n:commitment(state["accounts"][n]["policy"]) for n in PARTIES},
                epoch=b["epoch"], watch=state["a28"]["active"])


def mandate(state, until):
    r = state["rise"]
    return dict(**material(state), assignment_revision=state["aur"]["revision"], expires=until,
                version=r["version"]+1, route="C", source=PACKAGE, scope=F.SCOPE,
                purpose="two local weighted scheduling jobs on origin-derived inputs",
                lead="provider", principal="human", worker="agent", tools=["schedule"],
                conflicts={"gov-1":"inventor recused"}, independent="enrolled reviewers, exact enumeration",
                alternative="conventional local search and cold solve with the same jobs and objective",
                demand="two synthetic orders, no external value",
                limits=dict(gross=GROSS, costs=COSTS, steps=2, retries=1, subdelegate=False,
                            foreign_data=False, live=False, purchases=False),
                terms="conditional TEST clearing only. Human pays provider. Provider pays worker. No other debit.",
                ownership="provider retains table. Customer receives output. Prior ownership preserved.",
                reserve="hold quoted fees, provider may separately commit first net to second cost, no speculative credit",
                evidence="retain objections, overhead counterexample and full results, including failures",
                remedy="independent appeal against refusal, one correction. No acceptance by delay.",
                recovery="restore from certified blocks. No new work on dispute. Settle accrued claims.",
                exit="end on withdrawal or expiry. Retain verified work only. No recurring commitments.")


def prior(r):
    return r["rounds"][-1]["proposal"] if r["rounds"] else {}


def close(r, why):
    if r["invested"] and not r["claim"]:
        r["available"] += r["invested"]
        r["invested"] = 0
    r.update(grant={}, submission={}, contested=False, stopped=why)


def reserved(r):
    # Pending approval reserves only signed funds. Accepted claims outlive a stop.
    if r["grant"]:
        i = len(r["rounds"])
        return sum(GROSS[i:]), sum(COSTS[i].values()) if not i or r["invested"] else 0
    claim = r["claim"]
    return claim.get("gross", 0), claim.get("costs", 0)


def covered(state):
    cash, fee = reserved(state["rise"])
    accounts = state["accounts"]
    require(accounts["human"]["balance"] >= cash and accounts["provider"]["balance"] >= fee,
            "reserved obligations")


class Ascent(A.Companion):
    def __init__(self, origin, trusted, crypto=None):
        # Use the installed successor profile. The inherited companion constructor
        # is deliberately exclusive to the original R3.8 instrument.
        E.Evolution.__init__(self, origin, trusted, crypto)
        require(F.PROFILE == "r311-disposable-test-1" and F.opening.PINS["package"] == PACKAGE
                and F.opening.PINS["predecessor"] == PREVIOUS
                and trusted["build"] == commitment(manifest()), "R3.11 authority binding")
        self._state["aur"] = dict(revision=0, missions={}, generation=0, permit={},
                                  veto=False, result={}, recommendation={}, report="unchanged")
        self._state["rise"] = dict(version=0, grant={}, submission={}, adverse=[], rounds=[],
                                   contested=False, claim={}, stopped="", comparison={}, advice={},
                                   available=0, invested=0, study={})

    def _apply(self, state, item, height):
        r, b, accounts = state["rise"], state["a27"], state["accounts"]
        tx = L._object(L._object(item, label="item").get("body"), label="body")
        action = tx.get("action")
        if r["grant"] and height > r["grant"]["expires"]:
            close(r, "expired")
        if not (type(action) is str and action.startswith("rise-")):
            if action == "resolve" and state["a28"]["dispute"] == "unverified-schedule":
                require("gov-1" not in L._object(item.get("signatures"),label="signatures"), "inventor recused")
            super()._apply(state, item, height)
            if tx.get("kind") == "transfer" and tx.get("actor") == "provider":
                r["available"] = max(0, r["available"] - tx["payload"]["amount"])
            if r["grant"] and any(not same(r["grant"][k],v) for k,v in material(state).items()):
                close(r, "material change")
            covered(state)
            return

        require(b["mode"] == "G", "ordinary governance required")
        L._object(item, {"body","signatures"}, "undertaking")
        data = L._object(tx.get("data"), label="data")
        until = L._integer(tx.get("until"), height, label="expiry")
        require(same(tx, self.proposal(action,data,until)), "stale authority")
        sigs = L._object(item["signatures"], label="signatures")
        roles, seats = b["roles"], b["seats"]
        grant, claim = r["grant"], r["claim"]
        i = len(r["rounds"])
        stage = dict(version=r["version"], generation=i+1)
        disputed = state["a28"]["dispute"]

        def single(name):
            L._object(sigs, {name}, "single capacity")
            policy = accounts[name]["policy"] if name in accounts else roles[name]
            self._authorize(policy, sigs[name], F.message(name,tx), [], all_keys=True)

        def collective(names, voters=False):
            self.check(sigs,tx,names,roles,accounts,seats if voters else None)

        if action == "rise-advice":
            single("agent")
            require(not r["advice"] and same(data, ADVICE), "advisory scope")
            r["advice"] = deepcopy(data)
        elif action == "rise-open":
            expiry = L._integer(data.get("expires"),height+1,label="work expiry")
            require(not grant and not claim and not disputed and i == 0, "already in progress or completed")
            require(same(data,mandate(state,expiry)), "scope, class or terms")
            require("gov-1" not in sigs and data["leads"].get("veritas") != "gov-1", "author recused")
            collective(APPROVALS,True)
            r.update(version=data["version"],grant=deepcopy(data),stopped="")
        elif action == "rise-release":
            require(grant and same(data,stage), "inactive grant")
            who = next(iter(sigs), "")
            require(who in PARTIES | {"founder"}, "no stop authority")
            single(who)
            close(r, "withdrawn")
        elif action == "rise-invest":
            single("provider")
            cost = sum(COSTS[1].values())
            require(i == 1 and grant and not disputed and not claim and not r["invested"]
                    and r["available"] >= cost and same(data,dict(**stage,amount=cost,
                    earned=commitment(r["rounds"][0]))), "no available earnings or authority")
            r["available"] -= cost
            r["invested"] = cost
        elif action == "rise-settle":
            require(claim and same(data,dict(**stage,claim=commitment(claim))), "no matching claim")
            single("admitter")
            # All three owners signed the exact conditional debits at opening.
            # No recipient, amount or independent account is chosen by the caller.
            gross, cost = claim["gross"], claim["costs"]
            accounts["human"]["balance"] -= gross
            accounts["provider"]["balance"] += gross - cost
            accounts["agent"]["balance"] += cost
            r["rounds"].append(dict(**claim, receipt=height, net=gross-cost))
            r["claim"] = {}
            # Investing earmarks working capital. Settlement recovers it exactly
            # once. The second charge is already included in the second net.
            r["available"] += gross - cost + r["invested"]
            r["invested"] = 0
            if i == 1 and r["grant"]:
                close(r,"fulfilled")
        elif action == "rise-study":
            require(i == 2 and not r["study"] and not r["grant"] and not claim, "unsettled or closed")
            collective({"provider"})
            study = causal.study(self.chain_id, *[entry["proposal"] for entry in r["rounds"]])
            study["costs"]["rejected_transitions"] = sum(
                row["proposal"]["transitions"] for row in r["adverse"])
            require(same(data,dict(**stage,study=study,disposition="retain evidence, retire trial",
                                   award=0,external_value=0)), "unsupported gain or continuing obligation")
            r["study"] = study
        elif action == "rise-compare":
            require(not disputed and i == 2 and r["study"] and not r["comparison"] and
                    same(data,dict(**stage,study=work.comparison(),route="B")), "review protection")
            require("gov-1" not in sigs, "interested holder")
            collective({"admitter"},True)
            r["comparison"] = deepcopy(data["study"])
        else:
            require(grant and not disputed and not claim and i < 2 and (not i or r["invested"]), "no available authority")
            entry = r["submission"]
            if action == "rise-submit":
                single("agent")
                require(not entry and not r["contested"], "occupied or challenged")
                proposed = work.propose(self.chain_id,i+1,prior(r))
                # One explicitly funded negative-control input. No arbitrary agent payload.
                allowed = same(data,dict(**stage,proposal=proposed))
                if not r["adverse"] and i == 0:
                    adverse = dict(proposed,loss=proposed["loss"]+1)
                    allowed |= same(data,dict(**stage,proposal=adverse))
                require(allowed, "work scope or generation")
                r["submission"] = deepcopy(data["proposal"])
            else:
                require(entry and same(data,dict(**stage,evidence=commitment(entry))), "missing or stale evidence")
                if action == "rise-refuse":
                    single("review4")
                    require(not r["contested"] and not work.verify(self.chain_id,i+1,prior(r),entry),
                            "unsubstantiated refusal")
                    r["adverse"].append(dict(height=height,version=r["version"],proposal=deepcopy(entry),
                                             reason="independent objective mismatch"))
                    r["contested"] = True
                elif action == "rise-appeal":
                    require(r["contested"] and "review4" not in sigs, "disinterested appeal")
                    collective({"agent"})
                    r.update(submission={}, contested=False)
                else:
                    require(action == "rise-accept" and not r["contested"], "approval withheld")
                    collective(set())
                    require(work.verify(self.chain_id,i+1,prior(r),entry), "independent evidence failed")
                    cost = sum(COSTS[i].values())
                    require(not i or r["rounds"][0]["net"] >= cost, "earnings insufficient")
                    r.update(claim=dict(**stage,proposal=entry,capability=commitment(entry["retained"]),
                                        decision=commitment(grant),accepted=height,gross=GROSS[i],
                                        costs=cost,reused=cost if i else 0), submission={})
        covered(state)
        b["sequence"] += 1
        b["anchor"] = codec.digest("rise-test",[height,self.tip,tx])
