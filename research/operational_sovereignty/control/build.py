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
PINS = {
    "source-commitments.json": "70842a8718622477632c3e568c1e4b475fe795910242d1fc3d928b29089a206b",
    "case-index.csv": "4b187979e4364ddd283ac4fe1824a512e9f62614015f05d647fd43e10624c916",
    "clause-case-links.csv": "080847c8e43d5e25ce99f5b5f76341cab08650d91dc57608d427a597ea6f47e5",
    "consolidated-clause-register.csv": "1de6ed84c78ccb968517a9f943e209bd74f78951db657fefde076d015e3d46be",
    "schedule-case-links.csv": "527837ffa6fd9dffa2c881ba5172c22a8fe78be9fc04851d37214925c8e704f5",
    "unified-acceptance-register.csv": "2ae89cdd567ccadb3d2662a0b6ad534f7b3c628e7de7dead7818203c1ee18292",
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
        require(digest((folder/("R3.15-"+name)).read_bytes()) == pin, "Different review file "+name)
    index = {}
    by_case = {}
    for f in [folder/"01-Constitution-R3.15.md",folder/"02-Dynasty-Charter-R3.15.md"]:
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
    for f in [folder/"03-Adoption-and-Assurance-R3.15.md"]:
        for m in re.finditer(r"^## (A\d+) +[^\w\n]*([^\n]+)\n(.+?)(?=^## |\Z)",
                             f.read_text(encoding="utf-8"), re.S | re.M):
            key, title, body = m.groups()
            index[key] = [title.strip(), body.strip(), [], f.name]
    for f in [folder/"04-TESTNET-Supplement-R3.15.md"]:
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
    for category, count in [("clause", 2921), ("schedule", 433)]:
        records = rows(folder / f"R3.15-{category}-case-links.csv")
        require(len(records) == count, "Incomplete link register")
        for row in records:
            a, b = row[category], row["case_id"]
            require(b in index[a][2] and a in index[b][2], "One-sided link")
            require(a not in edges.get(b, {}), "Duplicate edge")
            for x,y in [(a,b),(b,a)]:
                edges.setdefault(x,{})[y] = row["relationship"].split(";")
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
    if any(k.startswith("hold/") for k in pins):
        paths["hold"]=folder/"hold"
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
        roleCounts=Counter(opening["signatures"].keys())
        founderCounts=Counter({"open":1})
        require("founder" in roleCounts, "Missing founder at opening")
        require(all(summary[k] == audit[k] for k in ("origin", "profile", "tip", "height", "edition"))
                and audit["status"] == "TEST-RECEIPTS-VERIFIED"
                and summary["edition"] == source == instrument["edition"]
                and summary["profile"] == instrument["profile"] == profile.replace("installed-","").replace("expiry","constitutional-test").replace("hold","constitutional-test")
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
            for x in pd["distributionCases"].values():
                item=x["terms"]
                c=pd["claims"][item["claim"]]
                paid=item["effect"] in pd["effects"]
                require(c["reservation"]==x["reservation"] and not (x["held"] and paid),
                        "Held or unbacked distribution")
                cases.append(dict(effect=item["effect"],held=x["held"],paid=paid,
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
        projections[profile] = dict(audit=audit, blocks=blocks, roleCounts=dict(roleCounts), founderCounts=dict(founderCounts), build=summary["build"], digest=pins[f"{profile}/audit.json"],
                                    foundingThrough=instrument["terms"]["foundingThrough"],
                                    continuityThrough=instrument["terms"]["continuityThrough"])
    require(set(paths)==set(projections),"Incomplete TEST history selection")
    return projections




def compose(rules, folder=None, binder=None, trials=None, trial_map=None, histories=None, pins=None, review_root=None, install=None):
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
        by_id = {r["trial_id"]: r for r in payload["trials"]}
        prompts = review_root/"fieldwork"/"Participant-prompts-EN-FR.csv"
        require(digest(prompts.read_bytes())=="6d54498ad714abb4a7a2b628f9e8d252d0813845b9bb398bf4dbf6927c68719a", "Wrong prompts")
        for row in rows(prompts):
            by_id[row["trial"]]["prompt"] = [row["english"],row["francais"]]
        for filename,pin in [
            ("historical-R3.14-Q23-trial-map.csv","fdc4914c6586223bad2218f0dbb452f63e50315e294af579dae036d53f10e856"),
            ("R3.15-Q24-trial-map.csv","d635b265bab6b041ee2a33b65676c8d32d8898f280b353d96f47f36911778f89")]:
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
    args = parser.parse_args()
    if any([args.review_root, args.sources, args.binder, args.trials, args.histories]):
        require(not args.output.resolve().is_relative_to(HERE), "Keep private output outside control/")
    html = compose(args.rules, args.sources, args.binder, args.trials, args.trial_map, args.histories, args.pins, args.review_root, args.installed)
    args.output.write_bytes(html.encode())
    print(digest(html.encode()), args.output.name)
