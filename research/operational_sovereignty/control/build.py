"""Build an offline decision aid. Private inputs and the resulting private HTML stay outside git."""
import argparse
import base64
import csv
import hashlib
import html
import json
import re
from pathlib import Path
from collections import Counter

HERE = Path(__file__).resolve().parent
MANIFEST = "a891ba17d7ba22cedba70e0bee2f45843d6ab6f450140c1342d51eedd538b59e"
TRIALS = "8ca3b9d2a48dd4a99a460e122275fa8d5f2f45816aa394bf6cc533a62dc933db"
ALLOCATIONS = "9c579b14b9f1a37a1af88a50b3b92ab18b20f5fd0a4b690b895c8a1a94f30869"
PINS = {
    "source-commitments.json": "ec014c285cc6d027032bebac26a2057db791bb56eba25cd7014383c3a7e3b843",
    "case-index.csv": "6a7e8a5852116754ab6d92f930c505513c92a6a200cda95661072c0201d75030",
    "clause-case-links.csv": "5318444ec347948a7f4c40c17f56643980dee00a83fd91af948b40297d4a0461",
    "consolidated-clause-register.csv": "8e9da6e3f35fc18b0f5edba6ee440075094c482369eb4aa2be4a3eba154f5239",
    "schedule-case-links.csv": "db0e8cd3340d9c5e7addc5b953c332be3909331873003447b0fe53b63452e424",
    "unified-acceptance-register.csv": "e7f93ddaa816f31302f7ecd4871be8ddc48769e3f1126dc000e2d5404893a4f1",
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
        require(digest((folder/("R3.18-"+name)).read_bytes()) == pin, "Different review file "+name)
    index = {}
    by_case = {}
    for f in [folder/"01-Constitution-R3.18.md",folder/"02-Dynasty-Charter-R3.18.md"]:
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
    for f in [folder/"03-Adoption-and-Assurance-R3.18.md"]:
        for m in re.finditer(r"^## (A\d+) +[^\w\n]*([^\n]+)\n(.+?)(?=^## |\Z)",
                             f.read_text(encoding="utf-8"), re.S | re.M):
            key, title, body = m.groups()
            index[key] = [title.strip(), body.strip(), [], f.name]
    for f in [folder/"04-TESTNET-Supplement-R3.18.md"]:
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
    for category, count in [("clause", 2994), ("schedule", 464)]:
        records = rows(folder / f"R3.18-{category}-case-links.csv")
        require(len(records) == count, "Incomplete link register")
        for row in records:
            a, b = row[category], row["case_id"]
            require(b in index[a][2] and a in index[b][2], "One-sided link")
            require(a not in edges.get(b, {}), "Duplicate edge")
            for x,y in [(a,b),(b,a)]:
                edges.setdefault(x,{})[y] = row["relationship"].split(";")
    require(len(clauses)==210 and len(rows(case_index))==163
            and sum(bool(re.fullmatch('A[0-9]+', k)) for k in index)==34
            and 'Q26' in index, 'Incorrect edition counts')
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
    for r in records("R3.18-GENESIS-CONTROL-workflows.csv", "0485fa29138cd3ebbfa7d6beb5ced5527efe690003949d8045b4c928d180b1e6"):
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
    for r in records("R3.18-case-routes.csv", "f8ec68ed7658fbf85cb1bcf368678419a7db3a4c3550843db0fe75af9ec3ee87"):
        key=r["case_id"]
        require(key in payload["index"] and key not in routes and r["source_status"]=="HOLD",
                "Wrong source disposition")
        tags=lambda field: re.findall(r"T[0-9]{2}", r[field])
        routes[key]=dict(stated=tags("stated_tasks"),suggested=tags("suggested_only"))
    require(len(routes)==163,"Incomplete routes")
    tids={x["trial_id"] for x in payload["trials"]}
    require(all(tag in tids for row in routes.values() for values in row.values() for tag in values)
            and all(tag in tids for row in tasks.values() for tag in row["trials"]), "Unknown trial")
    starts={}
    for r in records("R3.18-evidence-starts.csv","4fd35edf30d59a82bf261e0d771fcd10b36002a94d1447d18776f33cd3aa523c"):
        key=r["case_id"]
        require(key in routes and not routes[key]["stated"] and key not in starts and
                r["source_status"]=="HOLD" and r["actual_minimum_demonstration"]==payload["index"][key][1],
                "Different starting point "+key)
        starts[key]=[r["suggested_start"],r["review_lens_only"]]
    require(set(starts)=={k for k,v in routes.items() if not v["stated"]},"Missing evidence routes")
    # Only import inert text from the authenticated practice material.
    guide=review/"Genesis-Control-Omega-R3.18.html"
    practice=review/"fieldwork"/"Rehearse-EN-FR.html"
    require(digest(guide.read_bytes())=="cae25a333ff54cf9f1d9eccb4bbd28e291021d81db737b543ec95b3ecfb7f976"
            and digest(practice.read_bytes())=="0d5cc021c6cbccaf51ff04c8b51d19fdcac2359cf4ca92023984feefdb39b3d3",
            "Different practice package")
    catalogue,_=json.JSONDecoder().raw_decode(guide.read_text(encoding="utf8").split("const catalogue=",1)[1])
    require(set(catalogue["terms"])==set(tasks) and len(catalogue["exact"])==57 and len(catalogue["phrase"])==51
            and all(k in tasks for k in catalogue["exact"].values()) and
            all(k in tasks for group in catalogue["phrase"].values() for k in group),"Unexpected task search data")
    payload["searchTerms"]=catalogue
    exercises={}
    for n,block in re.findall(r'<article id="(r[0-9]+)"(.*?)</article>',practice.read_text(encoding="utf8"),re.S):
        refs=re.findall(r'<a href=.*?>(.*?)</a>',block)
        require(all(k in payload["index"] for k in refs) and n not in exercises,"Exercise references")
        texts=[]
        for lang in ("en","fr"):
            part=[html.unescape(v) for v in re.findall(r'<span class="'+lang+r'"[^>]*>(.*?)</span>',block,re.S)]
            require(len(part) in (7,9) and all("<" not in v for v in part),"Unexpected exercise")
            # title, question, options A/B, reveal label, answer
            if len(part)==9:
                part=part[1:]
            texts.append(part[:5]+[" ".join(part[5:-1])])
        exercises[n]=dict(texts=texts,refs=refs)
    mapping=dict(re.findall(r'fieldwork/Rehearse-EN-FR\.html\?from=(W[0-9]+)#(r[0-9]+)',guide.read_text(encoding="utf8")))
    require(set(mapping)==set(tasks) and len(exercises)==14 and set(mapping.values())<=set(exercises),
            "Incomplete practice links")
    for wid,n in mapping.items():
        tasks[wid]["practice"]=n
    variants={}
    for r in records("R3.18-restoration-vectors.csv","f8a304c5ae411bea17fdf9b66e7a64c146489a9d5911b7badf2db340d47b5a52"):
        key=r["variant"]
        require(key not in variants,"Duplicate illustration")
        facts={k:int(r[k]) for k in ("full","stricter","permanent","alternates","excluded","requested")}
        facts.update(returned=int(r["return_after"]),yes=int(r["fresh_yes"]),condition=r["condition"])
        expected=[int(r[k]) for k in ("threshold","structural_before","shortfall","filled","available_now")]
        variants[key]=dict(facts=facts,expected=expected+[r["disposition"],r["vote_test"]])
    require(len(variants)==29,"Incomplete example register")
    payload.update(tasks=tasks,routes=routes,starts=starts,exercises=exercises,variants=variants)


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


def evidence_record(path, domain, expected):
    """Check exact v1 canonical bytes and their protocol commitment. No signature or decision checks."""
    data=path.read_bytes()
    value=json.loads(data)
    require(data==json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,
                             allow_nan=False).encode("ascii"),"Noncanonical record")
    message=b"CRYPTOGENESIS/digest/v1\0"+domain.encode("ascii")+b"\0"+data
    require(expected==hashlib.sha384(message).hexdigest()+":"+hashlib.sha3_384(message).hexdigest(),
            "Different refusal inventory")
    return value


def refusal_report(folder,anchor,item):
    # The verifier consumes the observation commitment in the checkpoint.
    # The returned report carries only the replayed refusals and issuer count.
    records=evidence_record(folder/"refusals.json","shortfall-observations",anchor["observations"])
    rows=[]
    for i,expected in enumerate(records["probes"]):
        probe=evidence_record(folder/f"probe-{i}","shortfall-denial",expected)
        require(type(probe["height"]) is int and 0<=probe["height"]<=item["height"],"Invalid refusal height")
        rows.append({k:probe[k] for k in ("height","action","label","reason")})
    require(rows and sorted(rows,key=lambda row: row["height"])==item["denials"]
            and len(records["issuer"])==item["issuerRecords"],"Wrong refusal register")


def reviewer_histories(root, pin_path, payload):
    """Project selected signed facts only. Native signatures require the separate reader."""
    pins=json.loads(pin_path.read_bytes())
    require(set(pins)=={"reviewers","reviewers-inert","shortfall","shortfall-inert"},"All reviewer reports required")
    origins={v["audit"]["origin"] for v in payload.get("runs",{}).values()}
    origins.update(v["origin"] for v in payload.get("opening",{}).get("profiles",{}).values())
    out={}
    for folder in ("shortfall","shortfall-inert","reviewers","reviewers-inert"):
        profile="inert-comparison-test" if folder.endswith("-inert") else "constitutional-test"
        names=(("partial","strict","both","expiry","alternate","permanent") if folder.startswith("shortfall")
               else ("target","crossing","drift","dependency"))
        where=root/folder
        raw=(where/"report.json").read_bytes()
        require(digest(raw)==pins[folder],"Wrong reviewer report")
        report=json.loads(raw)
        checkpoints=json.loads((where/"checkpoints.json").read_bytes())
        require(report["edition"]==payload["source"] and report["profile"]==profile
                and report["status"]=="ISOLATED_TEST_ONLY" and report["authority"] is False
                and set(report["profiles"])==set(checkpoints)==set(names),
                "Wrong reviewer study")
        for name in names:
            item=report["profiles"][name]
            anchor=checkpoints[name]
            origin=previous=item["origin"]
            require(origin not in origins and anchor["profile"]==profile and anchor["edition"]==payload["source"]
                    and all(item[k]==anchor[k] for k in ("origin","height","tip"))
                    and len(item["events"])==item["height"],"Reviewer history mismatch")
            origins.add(origin)
            instrument=json.loads((where/name/"origin").read_bytes())["instrument"]
            require(instrument["edition"]==report["edition"] and instrument["profile"]==profile,
                    "Wrong reviewer instrument")
            methods={instrument["terms"]["exact"]:"exact",instrument["terms"]["standing"]:"standing"}
            if folder.startswith("shortfall"):
                refusal_report(where/name,anchor,item)
            frames=[]
            last=None
            for h,event in enumerate(item["events"],1):
                data=(where/name/str(h)).read_bytes()
                row=json.loads(data)
                block,rcpt=row["block"]["body"],row["receipt"]
                tx,=block["transactions"]
                act=tx["body"]
                roles=sorted(tx["signatures"])
                state=row["state"]["operating"]
                repair=state["reviewRepair"]
                roster=repair["roster"]
                absent=sorted(repair["vacant"])
                panel=[sum(key.startswith(prefix) for key in roles) for prefix in ("restorecert","restoreconfirm")]
                # Read each signed role in its actual capacity. Acceptance,
                # return, recusals, queues and dissent are never review votes.
                action=act["action"]
                adm=act["admission"]
                full=len(roster)
                threshold=repair["threshold"]
                stricter=threshold if threshold>2*full//3+1 else 0
                alt=int(bool(set(repair["alternates"]) & (set(roster)-set(absent))))
                unavailable=set(repair["absent"])
                # The post-state clears a completed report. The vote itself
                # remains subject to all recusals at its certified predecessor.
                recusals=set(frames[-1]["recused"] if action=="reviewrestart" else repair["recused"])
                blocked=recusals if action.startswith("review") else set(adm.get("excluded",[]))
                electorate=set(roster)-set(absent)-unavailable-blocked
                votes=len(electorate.intersection(roles)) if "review" in adm["thresholds"] else 0
                structural=full-len(absent)
                available=len(electorate)
                shortfall=max(0,threshold-structural)
                requested=filled=0
                if action in ("reviewnotice","reviewinstall"):
                    candidates=act["data"]["candidate"]
                    requested=len(candidates) if isinstance(candidates,list) else 1
                    filled=requested if action=="reviewinstall" else 0
                    before=structural-filled
                    require(requested==threshold-before==adm["requested"] and requested>0
                            and adm["calculation"]==dict(structural=before,shortfall=requested,
                                available=before-len(unavailable)),
                            "Changed restoration count")
                governor=dict(full=len(state["seats"]),absent=sorted(state["absent"]),first=state["first"],
                              permanent=sorted(state.get("governorVacancies",{})))
                counts=dict(full=full,stricter=stricter,threshold=threshold,structural=structural,
                    permanent=len(absent)+alt,alternates=alt,excluded=structural-available,
                    shortfall=shortfall,available=available,requested=requested,filled=filled,
                    validVotes=votes,absent=sorted(unavailable),recused=sorted(recusals),
                    governors=governor,body="reviewers")
                require(all(event[k]==v for k,v in counts.items()) and
                        (votes==0 or votes>=threshold) and threshold in (3,4),
                        f"Capacity mismatch at {folder}/{name}/{h}")
                due=sum(x["principalDue"]+x["feeRoom"] for x in state["claims"].values() if x["status"]=="due")
                require(h==event["height"]==act["height"]==block["height"]==rcpt["height"]
                        and previous==act["parent"]==block["parent_hash"]
                        and origin==act["origin"]==block["chain_id"] and act["edition"]==payload["source"]
                        and act["network"]==profile and rcpt["state_root"]==block["state_root"]
                        and event["receipt"]==rcpt["block_hash"] and event["action"]==act["action"]
                        and sorted(event["roles"])==roles and event["required"]==threshold and len(set(roster))==4
                        and event["reviewVotes"]==votes and event["repairApprovals"]==dict(zip(("certification","confirmation"),panel))
                        and event["eligible"]==available and event["generation"]==repair["generation"]
                        and event["roster"]==roster and sorted(event["vacant"])==absent
                        and repair["plan"]==item["plan"] and state["retired"]==event["retired"]
                        and state["first"]==event["first"] and event["owed"]==due
                        and sum(a["balance"] for a in row["state"]["accounts"].values())==10**18,
                        f"Restoration record mismatch at {folder}/{name}/{h}")
                previous=rcpt["block_hash"]
                case=repair["case"]
                data_fields=act["data"]
                kind=methods.get(data_fields.get("method"))
                if action=="authorize":
                    require(kind and state["grants"][data_fields["id"]]["terms"]==data_fields,
                            "Wrong reviewer grant")
                inactive=sum(not x["active"] for x in state["grants"].values())
                if action=="reviewnotice":
                    require(case["earliest"]==(act["utc"]//86400+15)*86400
                            and inactive==len(state["grants"]),"Invalid notice or surviving dependent grant")
                if action=="reviewinstall":
                    case=repair["history"][-1]
                    require(panel==[3,3] and votes==0 and not any(s.startswith("gov") for s in roles)
                            and act["utc"]>=case["earliest"] and structural==threshold
                            and row["state"]["accounts"]==last and (state["first"] is None or name in ("both","permanent")),
                            "Wrong restoration effect")
                if action=="reviewrestart":
                    require(votes==threshold and row["state"]["accounts"]==last,"Missing fresh votes")
                require((case or {}).get("basis")==event["basis"] and (case or {}).get("id")==event["case"],
                        "Reviewer case mismatch")
                last=row["state"]["accounts"]
                frames.append(dict(height=h,action=action,sha256=digest(data),roles=roles,validators=sorted(row["block"]["certificate"]),
                   retired=state["retired"],first=state["first"],generation=repair["generation"],roster=roster,
                   **counts,vacant=absent,eligible=available,votes=votes,panel=panel,receipt=previous,due=due,
                   current=act["utc"]//86400,stage=data_fields.get("stage"),
                   instrumentKind=kind,effect=data_fields.get("effect"),
                   inactive=inactive,grants=len(state["grants"]),
                   earliest=case["earliest"]//86400 if case else None,basis=(case or {}).get("basis"),
                   pending=(repair["pending"] or {}).get("state"),case=(case or {}).get("id")))
            require(previous==item["tip"],"Reviewer tip mismatch")
            out[folder+"/"+name]=dict(origin=origin,profile=profile,plan=item["plan"],pin=pins[folder],
                                       tip=previous,frames=frames,denials=item.get('denials',[]))
    return out


def compose(rules, folder=None, binder=None, trials=None, trial_map=None, histories=None, pins=None, review_root=None, install=None, opening=None, opening_pin=None, reviewers=None, reviewer_pins=None):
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
            ("R3.18-Q26-trial-map.csv","2c215fb41fe4af83b15362e6f30385d576e55059aafe17ce0b8c3d5bd6811e56"),
            ("historical-R3.16-Q25-trial-map.csv","5c633a207b0bf0016ae24ff044b88b191ef33adddde20c5903d9883189b663ca"),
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
    if reviewers or reviewer_pins:
        require(review_root and reviewers and reviewer_pins,"Both reviewer inputs required")
        payload["reviewers"]=reviewer_histories(reviewers,reviewer_pins,payload)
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
    parser.add_argument("--reviewers",type=Path)
    parser.add_argument("--reviewer-pins",type=Path)
    args = parser.parse_args()
    if any([args.review_root, args.sources, args.binder, args.trials, args.histories]):
        require(not args.output.resolve().is_relative_to(HERE), "Keep private output outside control/")
    html = compose(args.rules, args.sources, args.binder, args.trials, args.trial_map, args.histories, args.pins, args.review_root, args.installed,args.opening,args.opening_pin,args.reviewers,args.reviewer_pins)
    args.output.write_bytes(html.encode())
    print(digest(html.encode()), args.output.name)
