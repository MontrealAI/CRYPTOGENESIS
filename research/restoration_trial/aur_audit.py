"""Standalone AURARCHY TEST certificate, roster, mission and accounting check.

Run from the evidence directory with Python 3.12, OpenSSL 3.5 and a separately
authenticated origin digest as the sole argument. Native replay checks state
roots and execution semantics. This second reader never imports the ledger.
"""
import base64
from collections import Counter
import csv
import hashlib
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
    must(len(reviewers) >= threshold(panel) if review else not reviewers)
    for role, sig in sigs.items():
        verify(policies[role], sig, b"R37/TEST/1\0"+raw([role, body]))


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


index = json.loads(Path("companion.json").read_text())
must(pin(index) == x["build"] and index["review"] == x["pins"]["package"])
must(index["proposal"] == "31013c49e980b29e99586d317f2ee9263d7c807fc742047a1118a7a488bb45f9")
must(index["review"] == "47258a2fc2182faea07820570e8f67e20b2a2d982a6f2f91009ec9a59d5a9ede")
missions = set("axiom concord noesis veritas praxis aeon plenum horizon".split())
rows = []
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
            else:
                must(act == "activate" and stage == "enrolled")
                authorize(sigs, body, {"admitter", "ready"}, True)
                stage = "active"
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

must(ran and reused and revision > 0 and not veto and set(lead_map()) == missions)
must(lead_map()["horizon"] == "gov-4" and len(seats) == 5)
must(sum(releases.values())+1 == generation)
must(mode == "G" and stage == "active" and due == reserved == 0 and remaining == 3)
must(money == dict(human=96, agent=104, reserve=83, provider=17))
must(tip == observed["tip"])
with open("timeline.csv", "w", newline="") as stream:
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
print(json.dumps(dict(verified=count, tip=tip, balances=money, certificates=len(rows),
                      portfolios=portfolios, versions=versions, veto=veto, releases=releases), indent=2))
