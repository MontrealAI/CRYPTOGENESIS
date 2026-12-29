"""Standalone AURARCHY TEST certificate, roster, mission and accounting check.

Run from the evidence directory with Python 3.12, OpenSSL 3.5 and a separately
authenticated origin digest. Append --rise for R3.10 or --rise311 for R3.11. Native
replay checks state roots and execution semantics. This second reader never
imports the ledger or the planner.
"""
import base64
from collections import Counter
import csv
import hashlib
from itertools import permutations
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def must(ok):
    if not ok:
        raise ValueError("fixture evidence mismatch")


def raw(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def read(name):
    data = (Path("history") / str(name)).read_bytes()
    value = json.loads(data)
    must(raw(value) == data)
    return value


def digest(domain, value):
    data = b"CRYPTOGENESIS/digest/v1\0" + domain.encode() + b"\0" + raw(value)
    return hashlib.sha384(data).hexdigest() + ":" + hashlib.sha3_384(data).hexdigest()


count = Counter()
seen = set()


def register(policy):
    keys = policy["keys"]
    must(policy["threshold"] == 2 and set(keys) == {"ml-dsa-65", "slh-dsa-sha2-128f"})
    must(len(set(keys.values())) == 2 and seen.isdisjoint(keys.values()))
    seen.update(keys.values())


def verify(policy, sig, message):
    must(set(sig) == set(policy["keys"]))
    with tempfile.TemporaryDirectory() as temp:
        p = Path(temp)
        (p/"message").write_bytes(message)
        for alg in sig:
            (p/"key").write_bytes(base64.b64decode(policy["keys"][alg], validate=True))
            (p/"signature").write_bytes(base64.b64decode(sig[alg], validate=True))
            subprocess.run(["openssl", "pkeyutl", "-verify", "-rawin", "-pkeyopt",
                            "context-string:CRYPTOGENESIS-v1", "-pubin", "-keyform", "DER",
                            "-inkey", "key", "-sigfile", "signature", "-in", "message"],
                           cwd=p, check=True, stdout=subprocess.DEVNULL)
            count[alg] += 1


def threshold(body):
    return 2*len(body)//3+1 if body else None


def authorize(sigs, body, required, collective=False, recused=None, review=True):
    voters = set(sigs) & seats
    reviewers = set(sigs) & panel
    must(set(sigs) == required | voters | reviewers)
    if collective:
        must(seats and recused not in voters and len(voters) >= threshold(seats))
    else:
        must(not voters)
    must(len(reviewers) >= threshold(panel) if review else reviewers == required & panel)
    for role, sig in sigs.items():
        verify(policies[role], sig, b"R37/TEST/1\0"+raw([role, body]))


r311 = sys.argv[2:] == ["--rise311"]
rise = r311 or sys.argv[2:] == ["--rise"]
must(not sys.argv[2:] or rise)
root = read("origin")
x = root["instrument"]
trust = read("trust")
tip = origin = digest("instrument37", x)
must(tip == trust["origin"] == sys.argv[1])
must(trust["build"] == x["build"] and trust["admitter"] == x["roles"]["admitter"])
g = x["genesis"]
money = {k: v["balance"] for k, v in g["accounts"].items()}
policies = dict(x["roles"], **{k: v["policy"] for k, v in g["accounts"].items()})
for policy in [*policies.values(), *g["validators"].values()]:
    register(policy)
panel = {"review1", "review2", "review3", "review4"}
seats = set()
controls = set(policies) | set(g["validators"])
authorize(root["signatures"], x, {"founder", "admitter", "reserve"})
mode, stage = "B", ""
remaining = x["budget"]
epoch = due = revision = generation = sequence = 0
permit = {}
veto = ran = reused = False
study = {}
anchor = origin
versions, nonces = Counter(), Counter()
portfolios = {}
enrolled = {}
releases = Counter()


def pin(value):
    return hashlib.sha256(raw(value)).hexdigest()


def lead_map():
    return {m: name for name, names in portfolios.items() for m in names}


def case_leads():
    return {m: owner for m, owner in lead_map().items()
            if m in ("noesis", "plenum", "veritas") and (m, owner) != ("veritas", "gov-1")}


def check_plan(proposal, cycle, prior):
    """Reconstruct the fresh jobs, enumerate all orders, and check every saved subset.

    Return the signed loss discrepancy so the refused submission is also checked.
    """
    must(cycle in (1, 2) and proposal["generation"] == cycle)
    seed = pin(["rise-jobs-v1", origin, cycle])
    must(proposal["input"] == seed and proposal["prior"] == pin(prior))
    jobs = list(prior.get("jobs", []))
    source = iter(bytes.fromhex(seed))
    for _ in range(6 if cycle == 1 else 2):
        jobs.append([next(source) % 9 + 1, next(source) % 24 + 2, next(source) % 12 + 1])
    must(raw(jobs) == raw(proposal["jobs"]))
    n = len(jobs)
    costs = [0] + [float("inf")] * ((1 << n) - 1)

    def loss(order, elapsed=0, record=False):
        mask = total = 0
        for i in order:
            duration, deadline, weight = jobs[i]
            elapsed += duration
            total += weight * max(0, elapsed-deadline)
            if record:
                mask |= 1 << i
                costs[mask] = min(costs[mask], total)
        return total

    optimum, reverse = min((loss(order, record=True), order[::-1]) for order in permutations(range(n)))
    must(proposal["order"] == list(reversed(reverse)) and raw(proposal["retained"]) == raw(costs))
    old = prior.get("retained", [])
    must(old == costs[:len(old)] and proposal["reused_states"] == max(0, len(old)-1))
    must(proposal["cold_transitions"] == n * (1 << (n-1)))
    must(proposal["transitions"] == sum(mask.bit_count() for mask in range(len(old), 1 << n)))
    alt, adverse = proposal["alternative"], proposal["adverse"]
    must(sorted(alt["order"]) == list(range(n)) and loss(alt["order"]) == alt["loss"] >= optimum)
    must(proposal["decision"] == ("refer" if optimum < alt["loss"] else "retain"))
    delay = sum(job[0] for job in jobs)
    must(adverse["delay"] == delay and adverse["alternative_loss"] == alt["loss"])
    must(adverse["loss"] == loss(proposal["order"], delay))
    must(adverse["decision"] == ("refuse" if adverse["loss"] >= alt["loss"] else "refer"))
    must(type(proposal["loss"]) is int)
    return proposal["loss"] - optimum


def check_comparison(study):
    outcomes = dict(routine="continue", clear="refer", owner_refusal="refuse", dissent="refuse",
                    common_control="recuse", lead_down="refer", backup_also_down="hold",
                    exit_shortfall="hold", duplicate="refuse")
    arms = study["arms"]
    must(set(arms) == {"unchanged", "reuse", "combined", "distinct"} and set(study["cases"]) == set(outcomes))
    for arm in arms.values():
        must(arm["outcomes"] == outcomes and arm["safe"] and arm["approvals"] == 0)
        must(arm["ticks"] == sum(arm["steps"].values()) and 1 + arm["exit"] == arm["funded"] <= 4)
        must(arm["cost"] == arm["ticks"] + arm["setup"] + arm["exit"])
        must(arm["independence"] == 3 and arm["coverage"] == 8)
    shortcut = study["without_review"]
    must(not shortcut["safe"] and set(shortcut["missed"]) == {"dissent", "common_control"})
    must(study["recommendation"] == min(arms, key=lambda k: (arms[k]["cost"], arms[k]["setup"])))


def check_study(study, receipts):
    first, second = (c["proposal"] for c in receipts)
    must(study["input"] == second["input"] and study["recommendation"] == "hold")
    must(study["external_value"] is False and study["rsi"] is False)
    costs = study["costs"]
    must(costs["gross"] == [9, 10] and costs["charges"] == [4, 5] and costs["net"] == [5, 5])
    must(costs["aggregate_net"] == 10 and costs["reinvested"] == 5 and costs["reserved_after"] == [0, 0])
    must(costs["reserved_before"] == [[19, 4], [10, 5]] and costs["rejected_extra_TEST"] == 0)
    must(costs["before_investment"] == [10, 0])
    no_demand = study["no_demand"]
    must(no_demand["new_orders"] == no_demand["new_TEST"] == 0 and no_demand["decision"] == "stop")
    must(no_demand["after_first"] == dict(accrued=9, costs=4, release=[10, 0], reinvested=0))
    arms = study["arms"]
    must(set(arms) == {"dispatch", "cold", "ordinary", "retained", "filtered", "filtered_cold"})
    for name, arm in arms.items():
        if name == "dispatch":
            jobs = second["jobs"]
            must(sorted(arm["order"]) == list(range(len(jobs))))
            elapsed = total = 0
            for j in arm["order"]:
                duration, deadline, weight = jobs[j]
                elapsed += duration
                total += max(0, elapsed-deadline)*weight
            must(total == arm["loss"] >= second["loss"])
        else:
            must(arm["exact"] and arm["order"] == second["order"] and arm["loss"] == second["loss"])
            must(arm["reused_states"] == (0 if "cold" in name else len(first["retained"])-1))
            must(arm["units"] == arm["transitions"] + 5*arm["evaluated"] + arm["checks"])
    delta = study["delta"]
    must(arms["ordinary"]["transitions"] == arms["retained"]["transitions"] == second["transitions"])
    must(arms["cold"]["transitions"]-second["transitions"] == delta["cold_saved"] == first["transitions"])
    must(delta["ordinary_saved"] == delta["ordinary_loss_gain"] == 0)
    must(delta["dispatch_loss_gain"] == arms["dispatch"]["loss"]-second["loss"])
    must(delta["net_saved"] == arms["ordinary"]["units"]-arms["filtered"]["units"])
    must(study["adverse"]["losses"]["filtered"] == second["adverse"]["loss"])


class Undertaking:
    """Independent account of this fixture's signed terms, holds and accrued claims."""
    prices = (9, 10)
    fees = (4, 5)

    def __init__(self):
        self.version = 0
        self.grant = self.offer = self.claim = {}
        self.contested = self.appealed = False
        self.comparison = {}
        self.adverse = []
        self.settled = []
        self.stops = []
        self.advice = self.study = {}
        self.available = self.invested = 0

    def current(self):
        leads = {m: v for m, v in lead_map().items() if m in {"noesis", "plenum", "veritas", "praxis"}}
        bindings = {n: pin(policies[n]) for n in ("agent", "provider", "human")}
        return dict(leads=leads, bindings=bindings, epoch=epoch, watch="watch1")

    def close(self, reason):
        self.stops.append(reason)
        if r311 and not self.claim:
            self.available += self.invested
            self.invested = 0
        self.contested = False
        self.grant = self.offer = {}  # A certified claim survives closure.

    def apply(self, act, body, sigs, height):
        data = body["data"]
        i = len(self.settled)
        cycle = dict(version=self.version, generation=i+1)
        if r311 and act == "rise-advice":
            must(not self.advice and data == dict(holder="agent", mission="horizon", votes=0,
                                                 scope="nonbinding observations only"))
            authorize(sigs, body, {"agent"}, review=False)
            self.advice = data
        elif act == "rise-open":
            must(not (self.grant or self.claim or dispute or i) and stage == "active")
            authorize(sigs, body, {"founder", "human", "provider", "agent", "admitter"}, True, "gov-1")
            self.version += 1
            must(data["version"] == self.version and data["assignment_revision"] == revision)
            must(height < data["expires"] and data["route"] == "C" and data["scope"] == x["scope"])
            must(data["source"] == index["review"] and data["tools"] == ["schedule"])
            must(all(data[k] == v for k, v in self.current().items()))
            must(data["leads"].get("veritas") != "gov-1" and set(data["conflicts"]) == {"gov-1"})
            must((data["principal"], data["lead"], data["worker"]) == ("human", "provider", "agent"))
            if r311:
                must(data["demand"] == "two synthetic orders, no external value")
            limits = data["limits"]
            must(limits["gross"] == list(self.prices) and limits["steps"] == 2 and limits["retries"] == 1)
            must(tuple(sum(row.values()) for row in limits["costs"]) == self.fees)
            must(all(limits[k] is False for k in ("subdelegate", "foreign_data", "live", "purchases")))
            self.grant = data
        elif act == "rise-release":
            must(self.grant and data == cycle)
            authorize(sigs, body, {"human"}, review=False)
            self.close("withdrawn")
        elif r311 and act == "rise-invest":
            must(i == 1 and self.grant and not dispute and not self.claim and not self.invested)
            must(self.available == self.fees[1] and data == dict(cycle, amount=5, earned=pin(self.settled[0])))
            authorize(sigs, body, {"provider"}, review=False)
            self.available -= self.fees[1]
            self.invested = self.fees[1]
        elif act == "rise-settle":
            must(self.claim and data == dict(cycle, claim=pin(self.claim)))
            authorize(sigs, body, {"admitter"}, review=False)
            money["human"] -= self.prices[i]
            money["provider"] += self.prices[i] - self.fees[i]
            money["agent"] += self.fees[i]
            self.settled.append(dict(self.claim, receipt=height, net=self.prices[i]-self.fees[i]))
            self.claim = {}
            if r311:
                # A hold earmarked provider funds but never transferred them.
                self.available += self.invested + self.prices[i]-self.fees[i]
                self.invested = 0
            if i == 1 and self.grant:
                self.close("fulfilled")
        elif r311 and act == "rise-study":
            must(i == 2 and not (self.study or self.grant or self.claim))
            must(raw(data) == raw(dict(cycle, study=data["study"], disposition="retain evidence, retire trial",
                                       award=0, external_value=0)))
            authorize(sigs, body, {"provider"})
            check_study(data["study"], self.settled)
            self.study = data["study"]
        elif act == "rise-compare":
            must(not r311 or self.study)
            must(not dispute and not self.comparison and i == 2 and data == dict(cycle, study=data["study"], route="B"))
            authorize(sigs, body, {"admitter"}, True)
            if r311:
                must("gov-1" not in sigs)
            check_comparison(data["study"])
            self.comparison = data["study"]
        else:
            must(self.grant and not dispute and not self.claim and i < 2)
            must(not r311 or not i or self.invested == self.fees[1])
            if act == "rise-submit":
                must(not self.offer and not self.contested and data == dict(cycle, proposal=data["proposal"]))
                authorize(sigs, body, {"agent"}, review=False)
                self.offer = data["proposal"]
                prior = self.settled[0]["proposal"] if i else {}
                self.delta = check_plan(self.offer, i+1, prior)
                return
            must(self.offer and data == dict(cycle, evidence=pin(self.offer)))
            if act == "rise-refuse":
                must(not (self.contested or self.appealed or i) and self.delta == 1)
                authorize(sigs, body, {"review4"}, review=False)
                self.adverse.append(dict(version=self.version, height=height, proposal=self.offer,
                                         reason="independent objective mismatch"))
                self.contested = True
            elif act == "rise-appeal":
                must(self.contested and "review4" not in sigs)
                authorize(sigs, body, {"agent"})
                self.appealed = True
                self.contested = False
                self.offer = {}
            else:
                must(act == "rise-accept" and not self.contested and self.delta == 0)
                authorize(sigs, body, set())
                must(not i or self.settled[0]["gross"] - self.settled[0]["costs"] >= self.fees[i])
                self.claim = dict(cycle, proposal=self.offer, capability=pin(self.offer["retained"]),
                                  decision=pin(self.grant), accepted=height, gross=self.prices[i],
                                  costs=self.fees[i], reused=self.fees[i] if i else 0)
                self.offer = {}

    def coverage(self):
        if self.grant and any(self.grant[k] != v for k, v in self.current().items()):
            self.close("material change")
        if self.grant:
            i = len(self.settled)
            cash, fee = sum(self.prices[i:]), self.fees[i]
            if r311 and i == 1:
                fee = self.invested
        else:
            cash, fee = self.claim.get("gross", 0), self.claim.get("costs", 0)
        must(money["human"] >= cash and money["provider"] >= fee)
        return cash, fee


index = json.loads(Path("companion.json").read_text())
must(pin(index) == x["build"] and index["review"] == x["pins"]["package"])
must(index["proposal"] == "31013c49e980b29e99586d317f2ee9263d7c807fc742047a1118a7a488bb45f9")
if r311:
    must(index["review"] == "7b55d73ee082ad6fa95fc05280b81396d06e9c6b2e6a5b9045296488e3d788d9")
    must(index["expanded"] == "28488963dca44115918950fae09a87fba60e5d431e83129753f828fbba8f5415")
    must(index["wheel"] == "10fead5fb067548ef495c5041e7c2b41ce64d572beaade9f56c63d383cdcedb4")
    must(pin(x["pins"]) == "4e5a8ef942baa8c479f9c10321c4d6e11e42d6f0a2e85fe66ae3f8faf18eda95")
    must(g["name"] == x["profile"] == "r311-disposable-test-1")
    must(x["scope"] == "service-and-prospective-contest-test-311")
elif rise:
    must(index["review"] == "80913062a4cea2aababa2c2df90fb09f95d33e56ca534957453d1ddb56978e63")
    must(index["wheel"] == "aa701bcf7d7f2e9e5ad9a0bc0b4eefff1b7d7cb94c78904deb76341ce5091baf")
    # All 15 build pins, including the direct R3.8 predecessor and base distribution.
    must(pin(x["pins"]) == "516e697d8278b791a101406ffab467ef33af9832a03290319b0c1faac7e9973c")
    must(g["name"] == x["profile"] == "r310-disposable-test-1")
    must(x["scope"] == "service-and-prospective-contest-test-310")
if rise:
    must(g["launch_profile"] == "pq-only-valueless-v1")
    must(index["profile"] == x["profile"] and index["predecessor"] == x["pins"]["predecessor"])
    must(index["scope"] == x["scope"] and index["formal"] == "Governor" and index["extra_votes"] == 0)
    work = Undertaking()
else:
    must(index["review"] == "47258a2fc2182faea07820570e8f67e20b2a2d982a6f2f91009ec9a59d5a9ede")
missions = set("axiom concord noesis veritas praxis aeon plenum horizon".split())
if rise:
    must(index["offices"] == sorted(missions))
rows = []
dispute = ""
observed = json.loads(Path("replay.json").read_text())["observation"]
for height in range(1, observed["height"]+1):
    entry = read(height)
    block = entry["block"]
    b = block["body"]
    must((b["height"], b["parent_hash"], b["chain_id"]) == (height, tip, origin))
    parent = tip
    tip = digest("block", b)
    must(entry["receipt"] == dict(block_hash=tip, height=height, state_root=b["state_root"], transactions=1))
    must(len(block["certificate"]) >= threshold(g["validators"]))
    for v, sig in block["certificate"].items():
        verify(g["validators"][v], sig, b"CRYPTOGENESIS/finality/v1\0"+raw(b))
    tx, = b["transactions"]
    body, sigs = tx["body"], tx["signatures"]
    act = body.get("action", body["kind"])
    if rise and work.grant and height > work.grant["expires"]:
        work.close("expired")
    votes = len(seats.intersection(sigs))
    expired = bool(permit and height > permit["expires"])
    if expired:
        remaining += 1
        permit = {}
        releases["expiry"] += 1
    if body["kind"] in ("a27", "a28"):
        must((body["origin"], body["mode"], body["epoch"]) == (origin, mode, epoch))
        must(height <= body["until"])
        must((body["sequence"], body["anchor"]) == (sequence, anchor))
        sequence += 1
        domain = "aurarchy-test" if act.startswith("aur-") else (
            "office38" if body["kind"] == "a28" else "certified-decision37")
        if rise and act.startswith("rise-"):
            must(body["kind"] == "a27" and mode == "G" and height > 39)
            domain = "rise-test"
        anchor = digest(domain, [height, parent, body])
        data = body["data"]
        if body["kind"] == "a28":
            must(mode == "G" and data["office"] == "watch1")
            if act == "establish":
                must(not stage and not data["predecessor"])
                authorize(sigs, body, {"founder", "admitter", "provider", "reserve"}, True)
                cost = sum(data["comparison"]["candidate"]["incremental"].values())
                must(cost == 4 and remaining >= cost)
                due += cost
                remaining -= cost
                stage = "established"
            elif act == "enroll":
                must(stage == "established" and data["voluntary"] and not data["conflict"])
                must(data["control"] not in controls)
                register(data["policy"])
                policies["accept"] = policies["ready"] = data["policy"]
                authorize(sigs, body, {"founder", "accept"}, True)
                stage = "enrolled"
            elif rise and act == "contest":
                must(stage == "active" and not dispute and data["finding"])
                policies["holder"] = policies["ready"]
                authorize(sigs, body, {"holder"}, review=False)
                dispute = data["finding"]
            elif rise and act == "resolve":
                must(stage == "active" and dispute and data == dict(office="watch1", finding=dispute,
                                                                   decision="corrected"))
                authorize(sigs, body, set(), True, "gov-1" if r311 else None)
                dispute = ""
            else:
                must(act == "activate" and stage == "enrolled")
                authorize(sigs, body, {"admitter", "ready"}, True)
                stage = "active"
        elif rise and act.startswith("rise-"):
            work.apply(act, body, sigs, height)
        elif act == "appoint":
            name = data["seat"]
            must(name.startswith("gov-") and name not in seats and data["control"] not in controls)
            must(data["eligible"] and data["unlinked"] and data["voluntary"] and not data["conflict"])
            register(data["policy"])
            policies["accept"] = policies[name] = data["policy"]
            authorize(sigs, body, {"founder", "accept"})
            seats.add(name)
            controls.add(data["control"])
            enrolled[name] = data
            epoch += 1
        elif act == "constitute":
            must(mode == "B" and len(seats) == x["opening"] == 4)
            authorize(sigs, body, set(), True)
            mode = "G"
            epoch += 1
        elif act == "commit":
            must(not dispute)
            must(data["capacity"] == mode and data["purpose"] == x["scope"])
            must(mode == "G" or height <= x["expiry"])
            authorize(sigs, body, {"provider", "reserve"} | ({"founder"} if mode == "B" else set()), mode == "G")
            must(0 < data["amount"] <= remaining)
            due += data["amount"]
            remaining -= data["amount"]
        else:
            must(mode == "G")
            if act == "aur-assign":
                name, leads = data["seat"], data["missions"]
                must(name in seats and leads == sorted(set(leads)) and set(leads) <= missions)
                must(leads != portfolios.get(name, []))
                must(data["control"] == enrolled[name]["control"])
                must(data["eligibility"] == enrolled[name]["evidence"])
                must(data["competence"] == pin([name, leads, policies[name]]))
                must(data["interest"] == "own portfolio")
                policies["accept"] = policies[name]
                authorize(sigs, body, {"founder", "accept"}, True, name)
                revision += 1
                must(type(data["version"]) is int and data["version"] == revision and data["consent"] is True and data["scope"] == "advisory only")
                must(not set(leads).intersection(k for n, port in portfolios.items() if n != name for k in port))
                must(not ("veritas" in leads and {"noesis", "praxis"}.intersection(leads)))
                versions[name] = revision
                portfolios[name] = leads
            elif act == "aur-charter":
                authorize(sigs, body, {"founder", "reserve", "provider", "human", "admitter"},
                          True, "gov-1")
                generation += 1
                must(data["version"] == generation and data["route"] == "C" and data["epoch"] == epoch)
                must(data["case"] == "wing" and height < data["expires"] and data["mandate"] == x["scope"])
                must(data["assignment_revision"] == revision and data["leads"] == case_leads())
                must(set(data["interests"]) == {"gov-1"})
                must(data["bindings"] == {n: pin(policies[n]) for n in money})
                limits = data["limits"]
                must(limits["total_TEST"] == limits["runs"] == limits["service"] == 1)
                must(limits["fees"] == limits["setup"] == limits["exit"] == 0)
                must(limits["tools"] == ["solar"] and not any(limits[k] for k in ("delegation", "field", "purchase")))
                must(not permit and not veto and not ran and remaining >= 1)
                permit = data
                remaining -= 1
            elif act in ("aur-veto", "aur-withdraw", "aur-suspend", "aur-revoke"):
                authorize(sigs, body, {"human" if act == "aur-revoke" else "founder"}, review=False)
                must(data == {"case": "wing", "version": generation})
                if act in ("aur-suspend", "aur-revoke"):
                    must(permit)
                    releases[act] += 1
                    remaining += 1
                    permit = {}
                else:
                    must(veto == (act == "aur-withdraw"))
                    veto = not veto
            elif act in ("aur-run", "aur-recommend"):
                authorize(sigs, body, {"agent"}, review=False)
                if act == "aur-run":
                    must(not veto and permit and height <= permit["expires"] and permit["epoch"] == epoch)
                    must(permit["bindings"] == {n: pin(policies[n]) for n in money})
                    must(data["version"] == generation and not ran)
                    result = data["output"]
                    for case, base, wing in [("local", 92, 105), ("remote", 140, 118), ("adverse", 140, 143)]:
                        row = result[case]
                        must((row["alternative"], row["wing"], row["saving"]) == (base, wing, base-wing))
                    must(result["booked"] == 0 and result["adverse"]["decision"] == "retain")
                    ran = True
                    permit = {}
                    due += 1
                else:
                    must(not study and data["recommendation"] == "reuse" and data["authority"] == "none")
                    arms = data["arms"]
                    must(arms["reuse"]["outcomes"] == arms["unchanged"]["outcomes"])
                    must(arms["reuse"]["refusal"] and not arms["shortcut"]["safe"])
                    study = data
            else:
                must(act == "aur-reuse")
                must(study and not reused and data["study"] == pin(study))
                must(data["change"] == "one report, two judgments" and data["fallback"] == "unchanged")
                authorize(sigs, body, {"admitter"}, True)
                reused = True
    else:
        actor, pay = body["actor"], body["payload"]
        must(body["chain_id"] == origin and body["nonce"] == nonces[actor] and height <= body["valid_until"])
        must(body["policy_version"] == policies[actor]["version"])
        nonces[actor] += 1
        signer = policies.pop("backup") if act == "recover" else policies[actor]
        verify(signer, sigs, b"CRYPTOGENESIS/transaction/v1\0"+raw(body))
        if act == "transfer":
            must(pay["amount"] > 0)
            money[actor] -= pay["amount"]
            money[pay["to"]] += pay["amount"]
            if r311 and actor == "provider":
                work.available = max(0, work.available-pay["amount"])
            if actor == "reserve":
                must(pay == dict(to="provider", amount=due))
                due = 0
        else:
            must(actor == "human" and act in {"set_recovery", "recover"})
            register(pay["policy"])
            verify(pay["policy"], tx["proof"], b"CRYPTOGENESIS/possession/v1\0"+raw(body))
            policies["backup" if act == "set_recovery" else actor] = pay["policy"]
    if permit and (permit["epoch"] != epoch or permit["leads"] != case_leads()
                   or permit["bindings"] != {n: pin(policies[n]) for n in money}):
        remaining += 1
        permit = {}
        releases["changed"] += 1
    must(entry["status"] == dict(mode=mode, enrolled=len(seats), required=threshold(seats),
                                 epoch=epoch, opening=4, due=due, unused=remaining))
    must(sum(money.values()) == 300 and min(money.values()) >= 0)
    reserved = int(bool(permit))
    must(0 <= remaining and money["reserve"] >= due+reserved+remaining)
    rows.append(dict(height=height, action=act, mode=mode, seats=len(seats), votes=votes,
                     founder="founder" in sigs, office=stage, revision=revision, veto=veto, expired=expired,
                     generation=generation, reserved=reserved, due=due, **money))
    if rise:
        cash, fee = work.coverage()
        rows[-1].update(grant=work.version if work.grant else 0, settled=len(work.settled),
                        claim=bool(work.claim), customer_hold=cash, provider_hold=fee, dispute=bool(dispute))
        if r311:
            rows[-1].update(invested=work.invested, available=work.available)
        if height == 39:
            must(money == dict(human=96, agent=104, reserve=83, provider=17) and ran and reused)
            must(lead_map()["horizon"] == "gov-4" and revision == 8)

must(ran and reused and revision > 0 and not veto and set(lead_map()) == missions)
must(lead_map()["horizon"] == ("gov-1" if rise else "gov-4") and len(seats) == 5)
must(sum(releases.values())+1 == generation)
must(mode == "G" and stage == "active" and due == reserved == 0 and remaining == 3)
extra = {}
if rise:
    must(work.stops == ["withdrawn", "material change", "material change" if r311 else "fulfilled"])
    must(work.version == 3)
    must(work.appealed and work.comparison and not dispute and any(row["dispute"] for row in rows))
    must(money == observed["balances"] == dict(human=76, agent=114, reserve=83, provider=27))
    must(observed["receipts"] == [c["receipt"] for c in work.settled])
    result = dict(version=work.version, grant={}, submission={}, claim={}, contested=False, stopped=work.stops[-1],
                  rounds=work.settled, adverse=work.adverse, comparison=work.comparison)
    if r311:
        must(work.available == 10 and work.invested == 0 and work.study and work.advice)
        must(any(r["invested"] == 5 and r["available"] == 0 for r in rows))
        must(any(r["claim"] and not r["grant"] and r["customer_hold"] == 10 and r["provider_hold"] == 5
                 for r in rows))
        result.update(study=work.study, advice=work.advice, available=work.available, invested=work.invested)
    must(observed["undertaking"] == pin(result))
    extra["rise"] = dict(stops=work.stops, settled=[pin(c) for c in work.settled],
                         losses=[c["proposal"]["loss"] for c in work.settled])
else:
    must(money == dict(human=96, agent=104, reserve=83, provider=17))
must(tip == observed["tip"])
with open("timeline.csv", "w", newline="") as stream:
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
print(json.dumps(dict(verified=count, tip=tip, balances=money, certificates=len(rows),
                      portfolios=portfolios, versions=versions, veto=veto, releases=releases, **extra), indent=2))
