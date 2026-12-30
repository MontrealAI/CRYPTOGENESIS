"""Build an offline decision aid. Private inputs and the resulting private HTML stay outside git."""
import argparse
import base64
import csv
import hashlib
import json
import re
from pathlib import Path
from collections import Counter

HERE = Path(__file__).resolve().parent
MANIFEST = "a891ba17d7ba22cedba70e0bee2f45843d6ab6f450140c1342d51eedd538b59e"
TRIALS = "8ca3b9d2a48dd4a99a460e122275fa8d5f2f45816aa394bf6cc533a62dc933db"
ALLOCATIONS = "9c579b14b9f1a37a1af88a50b3b92ab18b20f5fd0a4b690b895c8a1a94f30869"
PINS = {
    "source-commitments.json": "f49ddec3c31f5888aa684e6d428b4b68b2ba4113b505551c4667f09a46905b96",
    "case-index.csv": "33409a315bdaac931d2b627f9aa1f991fd5ca4ab8634591603234aab0fdcf185",
    "clause-case-links.csv": "513dda898686cd5cd0ec0e0479fd0d00ae15b0a97c917ac803d4250511350748",
    "consolidated-clause-register.csv": "218f1269603b9e84447ae2d3a3411f218987f4b972bab00ede3aa9d3340e7199",
    "schedule-case-links.csv": "cf5864c7a0477f8b7906741628fbb6fb49c7edfefc151fa8d1857ed78f06deb0",
    "unified-acceptance-register.csv": "dca002aa708f6b96be0f4da98a3ca841a23b2da34fa06e430fb83267ca7001dc",
}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, issue):
    if not condition:
        raise ValueError(issue)


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def history(folder):
    """Authenticate file identities and cross-check state. Native replay is a separate check."""
    manifest = (folder / "FILES.sha256").read_bytes()
    require(digest(manifest) == MANIFEST, "Wrong #433 manifest")
    pins = dict(line.split("  ", 1)[::-1] for line in manifest.decode().splitlines())

    def pinned(name):
        raw = (folder / name).read_bytes()
        require(digest(raw) == pins[name], "Changed #433 file " + name)
        return raw

    name = "Independent-pins.csv"
    pinned(name)
    pin, = [p for p in rows(folder / name)
            if p["case"] == "lifecycle" and p["profile"] == "constitutional-test"]
    origin = previous = pin["origin"]
    results, payments = {}, []
    last = {}
    for h in range(1, 55):
        raw = pinned(f"proofs/constitutional-test/{h}")
        record = json.loads(raw)
        body, receipt, state = record["block"]["body"], record["receipt"], record["state"]
        require(body["chain_id"] == origin and previous == body["parent_hash"]
                and body["height"] == receipt["height"] == h
                and body["state_root"] == receipt["state_root"], f"#433 discontinuity H{h}")
        previous = receipt["block_hash"]
        tx, = body["transactions"]
        data = tx["body"]["data"]
        pd = state["pd"]
        claim = pd["claims"].get("treasury-due", {})
        if 11 <= h:
            expected = "approved" if h == 11 else "due" if h < 49 else "paid"
            require(claim["status"] == expected and claim["order"]["amount"] == 100
                    and claim["order"]["fee"] == 9, "Wrong earned claim")
        if h >= 19:
            require(pd["mode"] == "G" and pd["claims"]["unused"]["status"] == "void",
                    "Retired permission still active")
        balances = {k: v["balance"] for k, v in state["accounts"].items()}
        require(sum(balances.values()) == 10**18, "Conservation mismatch")
        if tx["body"]["action"] == "pay" and data["claim"] == "treasury-due":
            payments.append(h)
            require(last["treasury"] - balances["treasury"] == 109
                    and balances["provider"] - last["provider"] == 100
                    and balances["fees"] - last["fees"] == 9, "Unmatched debit")
        last = balances
        if h in (11, 12, 18, 19, 40, 41, 42, 43, 44, 45, 46, 48, 49):
            results[h] = dict(height=h, action=tx["body"]["action"], payer=data.get("payer"),
                              claim=claim["status"], roles=sorted(tx["signatures"]),
                              validators=sorted(record["block"]["certificate"]),
                              seats=len(pd["seats"]), epoch=pd["epoch"], frozen=pd["recovery"]["frozen"],
                              active=pd["recovery"]["active"], mode=pd["mode"],
                              unpaid=sum(c["status"] == "due" for c in pd["claims"].values()),
                              root=receipt["state_root"], receipt=previous, sha256=digest(raw),
                              treasury=str(balances["treasury"]))
    require(previous == pin["tip"] and payments == [49], "Tip or settlement mismatch")
    return dict(manifest=MANIFEST, origin=origin, tip=previous, source=pin["amendment_sha256"],
                blocks=results)


def sources(folder):
    for name, pin in PINS.items():
        require(digest((folder/("R3.16-"+name)).read_bytes()) == pin, "Different review file "+name)
    index = {}
    by_case = {}
    for f in [folder/"01-Constitution-R3.16.md",folder/"02-Dynasty-Charter-R3.16.md"]:
        for m in re.finditer(r"^### (D?\d+\.\d+) +([^\n]+)\n(.+?)(?=^##|\Z)",
                             f.read_text(encoding="utf-8"), re.S | re.M):
            key, title, body = m.groups()
            require(key not in index, "Repeated clause " + key)
            index[key] = [title.strip(), body.strip(), [], f.name]
    path, = folder.glob("R3.*-source-commitments.json")
    commits = json.loads(path.read_bytes())
    for name, sha in commits["exact_source_sha256"].items():
        require(name == Path(name).name and digest((folder / name).read_bytes()) == sha,
                "Changed instrument")
    register, = folder.glob("R3.*-consolidated-clause-register.csv")
    clauses = rows(register)
    require(set(index) == {r["clause"] for r in clauses} and len(index) == len(clauses),
            "Source and register disagree")
    for r in clauses:
        key = r["clause"]
        for case in filter(None, map(str.strip, r["case_links"].split(";"))):
            index[key][2].append(case)
            by_case.setdefault(case, []).append(key)
    cases, = folder.glob("R3.*-unified-acceptance-register.csv")
    for r in rows(cases):
        key = r["case_id"]
        require(key not in index, "Repeated identifier " + key)
        index[key] = [r["subject"], r["minimum_demonstration"], by_case.get(key, []), cases.name]
    require(set(by_case) <= set(index), "Unknown case")
    for f in [folder/"03-Adoption-and-Assurance-R3.16.md"]:
        for m in re.finditer(r"^## (A\d+) +[^\w\n]*([^\n]+)\n(.+?)(?=^## |\Z)",
                             f.read_text(encoding="utf-8"), re.S | re.M):
            key, title, body = m.groups()
            index[key] = [title.strip(), body.strip(), [], f.name]
    for f in [folder/"04-TESTNET-Supplement-R3.16.md"]:
        for m in re.finditer(r"^## Q(\d+A?)(?:–Q(\d+))? +[^\w\n]*([^\n]+)\n(.+?)(?=^## |\Z)",
                             f.read_text(encoding="utf-8"), re.S | re.M):
            first, last, title, body = m.groups()
            keys = [first] if not last else [str(i) for i in range(int(first), int(last) + 1)]
            for number in keys:
                key = "Q" + number
                if key not in index:
                    index[key] = [title.strip(), m[0].strip(), [], f.name]
                else:
                    index[key][1] += "\n\n" + m[0].strip()
    case_index, = folder.glob("R3.*-case-index.csv")
    for row in rows(case_index):
        cid = row["case_id"]
        require(set(index[cid][2]) == set(filter(None, row["clause_links"].split(";"))),
                "Non-reciprocal case " + cid)
        for ref in filter(None, row["schedule_links"].split(";")):
            require(ref in index, "Unknown schedule " + ref)
            index[ref][2].append(cid)
            index[cid][2].append(ref)
    edges = {}
    for category, count in [("clause", 2962), ("schedule", 452)]:
        records = rows(folder / f"R3.16-{category}-case-links.csv")
        require(len(records) == count, "Incomplete link register")
        for row in records:
            a, b = row[category], row["case_id"]
            require(b in index[a][2] and a in index[b][2], "One-sided link")
            require(a not in edges.get(b, {}), "Duplicate edge")
            for x,y in [(a,b),(b,a)]:
                edges.setdefault(x,{})[y] = row["relationship"].split(";")
    require(len(clauses)==210 and len(rows(case_index))==162
            and sum(bool(re.fullmatch('A[0-9]+', k)) for k in index)==34
            and 'Q25' in index, 'Incorrect edition counts')
    for k, entry in index.items():
        require(set(entry[2]) == set(edges.get(k,{})), "Unindexed edge "+k)
    return dict(index=index, edges=edges, pages={r["clause"]:r["page"] for r in clauses},
                source=digest(path.read_bytes()), edition=commits["edition"],
                registers=[pin for name,pin in PINS.items() if name.endswith(".csv")])


def operating_runs(folder, pin_path, source, rules, install=None):
    """Extract only non-secret projections after checking retained digest pins."""
    pins = json.loads(pin_path.read_bytes())
    projections = {}
    seen = set()
    paths = {k: folder/k for k in ("constitutional-test", "inert-comparison-test", "expiry")}
    for extra in ("hold", "dispute", "dispute-inert"):
        if any(k.startswith(extra+"/") for k in pins):
            paths[extra]=folder/extra
    if install:
        paths.update({"installed-"+k:install/k for k in ("constitutional-test","inert-comparison-test")})
    for profile, directory in paths.items():
        require(any(k.startswith(profile+"/") for k in pins), "Missing profile "+profile)
        def read(name):
            key = profile + "/" + str(name)
            raw = (directory / str(name)).read_bytes()
            require(digest(raw) == pins[key], "Changed TEST evidence " + key)
            return json.loads(raw)

        summary, audit, opening = read("summary.json"), read("audit.json"), read("origin")
        instrument=opening["instrument"]
        prior=read("opening-prior")
        require(prior=={key:instrument["opening"][key] for key in ("prior","record","signatures")}
                and prior["record"]["edition"]==source and prior["record"]["mode"]=="zero"
                and prior["record"]["profile"]==summary["profile"]
                and set(prior["signatures"])=={"identity","witness"},
                "Mismatch in the independently sealed prior record")
        accounts=instrument["genesis"]["accounts"]
        allocations={k:str(accounts[k]["balance"]) for k in
                     ("frontier","security","ecosystem","treasury","personal")}
        require(digest(json.dumps(allocations,sort_keys=True,separators=(",",":")).encode())==ALLOCATIONS
                and sum(x["balance"] for x in accounts.values())==10**18,
                "Unexpected opening account amounts")
        roleCounts=Counter(opening["signatures"].keys())
        founderCounts=Counter({"open":1})
        require("founder" in roleCounts, "Missing founder at opening")
        require(all(summary[k] == audit[k] for k in ("origin", "profile", "tip", "height", "edition"))
                and audit["status"] == "TEST-RECEIPTS-VERIFIED"
                and summary["edition"] == source == instrument["edition"]
                and summary["profile"] == instrument["profile"] == (
                    "inert-comparison-test" if profile in ("dispute-inert","inert-comparison-test",
                                                         "installed-inert-comparison-test") else "constitutional-test")
                and summary["build"]["rules.js"] == digest(rules.read_bytes())
                and len(summary["events"]) == audit["height"], "Incompatible TEST summary")
        origin = previous = summary["origin"]
        require(origin not in seen, "Repeated TEST origin")
        seen.add(origin)
        blocks = []
        for height, event in enumerate(summary["events"], start=1):
            row = read(height)
            b, receipt = row["block"]["body"], row["receipt"]
            tx, = b["transactions"]
            act = tx["body"]
            d, admit = act["data"], act["admission"]
            pd = row["state"]["operating"]
            balances = {k: str(a["balance"]) for k, a in row["state"]["accounts"].items()}
            due = {key: c["principalDue"] + c["feeRoom"]
                   for key, c in pd["claims"].items() if c["status"] == "due"}
            require(origin == act["origin"] == b["chain_id"] and act["edition"] == source
                    and act["network"] == summary["profile"]
                    and act["height"] == height == receipt["height"] == b["height"] == event["height"]
                    and act["parent"] == previous == b["parent_hash"]
                    and receipt["state_root"] == b["state_root"] and event["action"] == act["action"]
                    and event["roles"] == sorted(tx["signatures"]) and admit["workflow"] == event["workflow"]
                    and all(pd[k] == event[k] for k in ("retired", "first", "frozen", "coverage", "revision"))
                    and sum(due.values()) == event["due"] and balances == event["balances"]
                    and sum(map(int, balances.values())) == 10**18, f"{profile} mismatch at H{height}")
            previous = receipt["block_hash"]
            claim = pd["claims"].get(d.get("claim"), {})
            terms = claim.get("order", d)
            grant = pd["grants"].get(terms.get("id"), {})
            base = pd["mandates"].get(grant.get("terms",{}).get("mandate", d.get("id")), {})
            grantTerms = grant.get("terms", {})
            # The original summary's standing flag designates only the lost-quorum execution.
            # Do not infer the instrument from a generic signer capacity or that flag.
            methods={instrument["terms"]["exact"]:"exact",instrument["terms"]["standing"]:"standing"}
            method=grantTerms.get("method")
            kind=methods.get(method)
            independent=admit["capacity"]=="prior-independent-execution"
            require(event["standing"] is independent and event["capacity"]==admit["capacity"],
                    "Inconsistent capacity projection")
            if act["action"] in ("authorize","reuse","reissue"):
                require(grantTerms==d and kind,"Unresolved issue terms")
            if act["action"] in ("earn","settle","discharge"):
                require(kind and claim and claim["order"]["id"]==grantTerms["id"],"Unresolved claim terms")
            if independent:
                require(act["action"]=="settle" and act["phase"]=="lost"
                        and grantTerms["independence"] is True,"Unresolved capacity exception")
            basis=("funding" if act["action"]=="mandate" else
                   "fresh" if act["action"]=="discharge" else kind)
            payer = grantTerms.get("payer",d.get("payer"))
            bridge = pd["claims"].get("bridge")
            bridgeView = None
            if bridge:
                order = bridge["order"]
                charged = [pd["effects"][key] for key in bridge["settled"]]
                paid = sum(x["terms"]["amount"] for x in charged)
                fees = sum(x["terms"]["fee"] for x in charged)
                require(bridge["principalDue"] == order["amount"] - paid
                        and bridge["feeRoom"] == order["fee"] - fees
                        and all(x["reservation"] == bridge["reservation"] for x in charged),
                        "Claim mismatch")
                bridgeView = dict(earned=bridge["earned"],reservation=bridge["reservation"],
                    principal=bridge["principalDue"],fees=bridge["feeRoom"],paid=paid,consumed=fees,
                    payer=bridge["payer"],recipient=order["recipient"],effects=[
                    dict(key=x["terms"]["effect"],height=x["height"],amount=x["terms"]["amount"],
                         fee=x["terms"]["fee"]) for x in charged])
            coverage=0
            if payer in balances:
                coverage=sum(v for k,v in due.items() if pd["claims"][k]["payer"]==payer)
                coverage+=sum(g["terms"]["cap"]-g["used"] for g in pd["grants"].values()
                              if g["terms"]["payer"]==payer and g["active"])
                require(coverage <= int(balances[payer]),"Coverage exceeds funded balance")
            for key,x in pd["effects"].items():
                require(x["terms"]["effect"] == key and x["height"] <= height,"Changed effect")
            effect=pd["effects"].get(d.get("effect"),{})
            if act["action"] in ("settle","discharge"):
                require(effect.get("terms")==d and effect["height"]==height and payer in tx["signatures"],
                        "Missing receipt, current custody or matching order")
            cases=[]
            for x in sorted(pd["distributionCases"].values(),key=lambda record:record["filed"]):
                item=x["terms"]
                c=pd["claims"][item["claim"]]
                paid=item["effect"] in pd["effects"]
                require(c["reservation"]==x["reservation"] and not (paid and any(
                    (x["held"],x["material"],x["withheld"],x["prior"]))),
                        "Held or unbacked distribution")
                require(isinstance(x["material"],list) and set(x["material"]) <=
                    {"amount","entitlement","priority","authority"} and
                    x["delivery"] in {"TEST_INBOX_ATTESTED","NOT_SENT"} and
                    bool(x["notice"])==(x["delivery"]=="TEST_INBOX_ATTESTED"),"Wrong dispute fields")
                cases.append(dict(filed=x["filed"],effect=item["effect"],held=x["held"],paid=paid,
                    material=x["material"],withheld=x["withheld"],prior=x["prior"],
                    reconciled=bool(x["reconciled"]),notice=bool(x["notice"]),
                    receivedDay=x["received"]//86400,assignmentDue=x["assignmentDue"],
                    reasonsDue=x["reasonsDue"],updateDue=x["updateDue"],
                    assigned=bool(x["assigned"]),review=(x["finding"] or {}).get("result"),
                    appeal=(x["appeal"] or {}).get("result"),missed=sorted(x["escalated"]),
                    principal=c["principalDue"],fees=c["feeRoom"]))
            metadata=dict(reviewedCases=cases,instrumentKind=kind,decisionBasis=basis,lossExceptionUsed=independent,
                includesAdvance=bool(d.get("advance")),bridge=bridgeView, dueClaims=due, target=d.get("target") or d.get("seat"),
                terminal=pd["terminal"], before=act["phase"], through=act["through"],
                ref=d.get("claim") or d.get("id") or d.get("ref"), effect=d.get("effect"),
                effectId=d.get("effect") if effect else None, previous=act["parent"], epoch=act["epoch"],
                roster=act["roster"], authority=effect.get("permission"), reused=admit.get("founderAssent"),
                grant=grantTerms.get("id"), mandate=base.get("terms",{}).get("id"),
                grantMethod=grantTerms.get("method"), purpose=grantTerms.get("purpose",d.get("purpose")),
                grantActive=grant.get("active"),grantCap=grantTerms.get("cap"),grantUsed=grant.get("used"),
                permitted=grantTerms.get("independence"),renewedFrom=grantTerms.get("previous"),
                ceiling=base.get("terms",{}).get("ceiling"), instruction=admit.get("code"),
                mandateUntil=base.get("terms",{}).get("until"), grantApproval=grant.get("approval"), funding=base.get("approval"),
                payer=payer, reserved=str(coverage) if payer in balances else None,
                available=str(int(balances[payer])-coverage) if payer in balances else None,
                custody=row["state"]["accounts"][payer]["policy"]["version"] if payer in balances else None,
                recipient=d.get("recipient"), amount=d.get("amount"), fee=d.get("fee"), absent=pd["absent"],
                until=grant.get("terms", {}).get("until", d.get("until")),
                seats=len(pd["seats"]), thresholds=admit["thresholds"], entered=sorted(pd["seats"]),
                excluded=admit.get("excluded", []), validators=sorted(row["block"]["certificate"]),
                receipt=previous, root=receipt["state_root"], sha256=pins[f"{profile}/{height}"])
            roleCounts.update(tx["signatures"].keys())
            if "founder" in tx["signatures"] or (act["action"]=="restore" and d["target"]=="founder"):
                founderCounts.update([act["action"]])
            blocks.append({**event,**metadata})
        require(roleCounts==summary["roleActions"]
                and founderCounts.total()==audit["founderRecordsIncludingOpening"],"Founder totals disagree")
        require(previous == audit["tip"] and audit["first"] == blocks[-1]["first"]
                and audit["retirement"] == blocks[-1]["retired"], "Wrong terminal TEST record")
        projections[profile] = dict(prior=prior["prior"],audit=audit, blocks=blocks, roleCounts=dict(roleCounts), founderCounts=dict(founderCounts), build=summary["build"], digest=pins[f"{profile}/audit.json"],
                                    foundingThrough=instrument["terms"]["foundingThrough"],
                                    continuityThrough=instrument["terms"]["continuityThrough"])
    require(set(paths)==set(projections),"Incomplete TEST history selection")
    return projections





def guides(review, payload):
    """Keep the protected bilingual support material out of source and public HTML."""
    def records(filename, pin):
        path=review/"operations"/filename
        require(digest(path.read_bytes())==pin, "Wrong private guide "+filename)
        return rows(path)

    tasks={}
    for r in records("R3.16-GENESIS-CONTROL-workflows.csv", "3d370ceebe8457e72494e47b96d5d4468c14c6feb6b7fc6cfd919ea480910caa"):
        wid=r["workflow"]
        require(wid not in tasks, "Repeated task")
        pair=lambda name: [r[name+"_en"],r[name+"_fr"]]
        links=list(dict.fromkeys([r["focus"],r["illustrative_case"],r["review_or_special_rule"],
                                  *r["links"].split()]))
        require(all(k in payload["index"] for k in links), "Unresolved task reference "+wid)
        require(all(x.strip() for name in ("role","task","action","evidence") for x in pair(name)),
                "Missing translation "+wid)
        tasks[wid]=dict(task=pair("task"),action=pair("action"),role=pair("role"),evidence=pair("evidence"),
                        kind=r["kind"],refs=links,terms=r["aliases"],trials=r["original_trials"].split())
    require(sorted(tasks)==[f"W{x:02}" for x in range(1,20)],"Incomplete guide")
    routes={}
    for r in records("R3.16-case-routes.csv", "84225481f156ffe2fee7d52134004e59834fafcff1904f03354b5ba315ed9df6"):
        key=r["case_id"]
        require(key in payload["index"] and key not in routes and r["source_status"]=="HOLD",
                "Wrong source disposition")
        tags=lambda field: re.findall(r"T[0-9]{2}", r[field])
        routes[key]=dict(stated=tags("stated_tasks"),suggested=tags("suggested_only"))
    require(len(routes)==162,"Incomplete routes")
    tids={x["trial_id"] for x in payload["trials"]}
    require(all(tag in tids for row in routes.values() for values in row.values() for tag in values)
            and all(tag in tids for row in tasks.values() for tag in row["trials"]), "Unknown trial")
    payload.update(tasks=tasks,routes=routes)


def opening_report(path, fingerprint, source):
    require(path and fingerprint and digest(path.read_bytes())==fingerprint,
            "Opening report requires an independently checked digest")
    data=json.loads(path.read_bytes())
    require(data["edition"]==source and data["status"]=="ISOLATED_TEST_ONLY"
            and data["authority"] is False,"Wrong opening report scope")
    modes={"zero":(0,0),"partial":(2,0),"ordinary":(4,3)}
    require(set(data["profiles"])==set(modes),"Missing opening path")
    out={}
    for k,(seats,votes) in modes.items():
        x=data["profiles"][k]
        require(x["mode"]==k and x["profile"]=="constitutional-test"
            and x["financialEffect"] is False and x["restart"]=="RECOGNIZED_NO_NEW_EFFECT"
            and x["height"]==1 and x["seats"]==seats and x["governorVotes"]==votes
            and x["reviewVotes"]==3 and x["validatorSeals"]==4 and x["priorWitnesses"]==2
            and all(x[key]==5 for key in ("ownerConsents","custodyConsents","recoveryConsents"))
            and str(x["supply"])==str(10**18) and set(x["allocations"])=={
                 "frontier","security","ecosystem","treasury","personal"}
            and sum(int(amount) for amount in x["allocations"].values())==10**18,
            "Incorrect opening projection "+k)
        require(all(type(amount) is str and amount.isascii() and amount.isdigit() and int(amount)>0
                for amount in x["allocations"].values()) and type(x["supply"]) is str,
                "Preserve all atoms as exact strings")
        out[k]={key:x[key] for key in ("origin","tip","prior","seats","governorVotes","reviewVotes",
                                       "priorWitnesses","ownerConsents","custodyConsents","recoveryConsents",
                                       "validatorSeals","allocations","supply")}
    require(len({x["origin"] for x in out.values()})==3 and
            all(x["allocations"]==out["zero"]["allocations"] for x in out.values()),
            "Repeated opening or different ownership")
    allocations=json.dumps(out["zero"]["allocations"],sort_keys=True,separators=(",",":")).encode()
    require(digest(allocations)==ALLOCATIONS,"Unexpected opening balances")
    return dict(profiles=out,refusals=len(data["refusals"]),pin=fingerprint)


def compose(rules, folder=None, binder=None, trials=None, trial_map=None, histories=None, pins=None, review_root=None, install=None, opening=None, opening_pin=None):
    if review_root:
        require(not any((folder, trials, trial_map)), "Choose one review directory")
        folder = review_root / "source"
        trials = review_root / "fieldwork" / "Operating-trials-preserved.csv"
    payload = sources(folder) if folder else {}
    if histories or pins or install:
        require(folder and histories and pins, "Source, histories and separate pins required")
        payload["runs"] = operating_runs(histories, pins, payload["source"], rules, install)
    if binder:
        payload["history"] = history(binder)
    if trials:
        require(digest(trials.read_bytes()) == TRIALS, "Changed trial protocol")
        payload["trials"] = rows(trials)
    if review_root:
        guides(review_root,payload)
        by_id = {r["trial_id"]: r for r in payload["trials"]}
        prompts = review_root/"fieldwork"/"Participant-prompts-EN-FR.csv"
        require(digest(prompts.read_bytes())=="6d54498ad714abb4a7a2b628f9e8d252d0813845b9bb398bf4dbf6927c68719a", "Wrong prompts")
        for row in rows(prompts):
            by_id[row["trial"]]["prompt"] = [row["english"],row["francais"]]
        for filename,pin in [
            ("historical-R3.14-Q23-trial-map.csv","fdc4914c6586223bad2218f0dbb452f63e50315e294af579dae036d53f10e856"),
            ("R3.16-Q25-trial-map.csv","5c633a207b0bf0016ae24ff044b88b191ef33adddde20c5903d9883189b663ca"),
            ("historical-R3.15-Q24-trial-map.csv","d635b265bab6b041ee2a33b65676c8d32d8898f280b353d96f47f36911778f89")]:
            path=review_root/"operations"/filename
            require(digest(path.read_bytes())==pin, "Wrong trial map")
            for row in rows(path):
                require(row["case_id"] in payload["index"], "Unknown case")
                for tid in row["existing_trials"].split(";"):
                    by_id[tid]["related_case_ids"] += ", " + row["case_id"]
        require(all(k.strip() in payload["index"] for r in payload["trials"]
                    for k in r["related_case_ids"].split(",")), "Unresolved trial case")
    elif trial_map or trials:
        raise ValueError("Use --review-root for the complete trial protocol")
    if opening or opening_pin:
        require(review_root, "Protected source required for opening")
        payload["opening"]=opening_report(opening,opening_pin,payload["source"])
        require(not {x["origin"] for x in payload["opening"]["profiles"].values()} &
                    {x["audit"]["origin"] for x in payload.get("runs",{}).values()},
                "Opening cannot reuse an operating origin")
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    scripts = [rules.read_text(), "const evidence = " + raw + ";", (HERE / "app.js").read_text()]
    css = (HERE / "style.css").read_text()

    def policy(script):
        return "'sha256-" + base64.b64encode(hashlib.sha256(script.encode()).digest()).decode() + "'"

    require(all("</script" not in s.lower() for s in scripts), "Unsafe inline terminator")
    return ((HERE / "shell.html").read_text().replace("@STYLE_HASH@", policy(css))
            .replace("@SCRIPT_HASHES@", " ".join(map(policy, scripts)))
            .replace("@STYLE@", css)
            .replace("@SCRIPTS@", "\n".join("<script>" + s + "</script>" for s in scripts)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--rules", type=Path, default=HERE.parent / "engine" / "rules.js")
    parser.add_argument("--review-root",type=Path)
    parser.add_argument("--sources", type=Path)
    parser.add_argument("--binder", type=Path)
    parser.add_argument("--trials", type=Path)
    parser.add_argument("--trial-map", type=Path)
    parser.add_argument("--installed", type=Path)
    parser.add_argument("--histories", type=Path)
    parser.add_argument("--pins", type=Path)
    parser.add_argument("--opening",type=Path)
    parser.add_argument("--opening-pin")
    args = parser.parse_args()
    if any([args.review_root, args.sources, args.binder, args.trials, args.histories]):
        require(not args.output.resolve().is_relative_to(HERE), "Keep private output outside control/")
    html = compose(args.rules, args.sources, args.binder, args.trials, args.trial_map, args.histories, args.pins, args.review_root, args.installed,args.opening,args.opening_pin)
    args.output.write_bytes(html.encode())
    print(digest(html.encode()), args.output.name)
