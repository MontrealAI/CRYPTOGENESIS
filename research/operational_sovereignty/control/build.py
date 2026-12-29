"""Build an offline decision aid. Private inputs and the resulting private HTML stay outside git."""
import argparse
import base64
import csv
import hashlib
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
MANIFEST = "a891ba17d7ba22cedba70e0bee2f45843d6ab6f450140c1342d51eedd538b59e"
TRIALS = "7eed52929077b5e46d10a85633ff6b47979315787313f5a708d4d9c4fafef0bf"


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
    index = {}
    by_case = {}
    for f in sorted(folder.glob("0[1-2]-*.md")):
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
    for f in sorted(folder.glob("03-*.md")):
        for m in re.finditer(r"^## (A\d+) +[^\w\n]*([^\n]+)\n(.+?)(?=^## |\Z)",
                             f.read_text(encoding="utf-8"), re.S | re.M):
            key, title, body = m.groups()
            index[key] = [title.strip(), body.strip(), [], f.name]
    for f in sorted(folder.glob("04-*.md")):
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
    return dict(index=index, source=digest(path.read_bytes()), edition=commits["edition"],
                registers=[digest(f.read_bytes()) for f in (register, cases, case_index)])


def operating_runs(folder, pin_path, source, rules):
    """Extract only non-secret projections after checking retained digest pins."""
    pins = json.loads(pin_path.read_bytes())
    projections = {}
    seen = set()
    for profile in ("constitutional-test", "inert-comparison-test", "expiry"):
        def read(name):
            key = profile + "/" + str(name)
            raw = (folder / key).read_bytes()
            require(digest(raw) == pins[key], "Changed TEST evidence " + key)
            return json.loads(raw)

        summary, audit, instrument = read("summary.json"), read("audit.json"), read("origin")["instrument"]
        require(all(summary[k] == audit[k] for k in ("origin", "profile", "tip", "height", "edition"))
                and audit["status"] == "TEST-RECEIPTS-VERIFIED"
                and summary["edition"] == source == instrument["edition"]
                and summary["profile"] == instrument["profile"]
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
            due = {key: c["order"]["amount"] + c["order"]["fee"]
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
            blocks.append(dict(**event, dueClaims=due, target=d.get("target") or d.get("seat"),
                               terminal=pd["terminal"], before=act["phase"], through=act["through"],
                               effect=d.get("effect"), ref=d.get("claim") or d.get("id") or d.get("ref"),
                               amount=terms.get("amount"), fee=terms.get("fee"), absent=pd["absent"],
                               until=grant.get("terms", {}).get("until", d.get("until")),
                               seats=len(pd["seats"]), thresholds=admit["thresholds"],
                               excluded=admit.get("excluded", []), validators=sorted(row["block"]["certificate"]),
                               receipt=previous, root=receipt["state_root"], sha256=pins[f"{profile}/{height}"]))
        require(previous == audit["tip"] and audit["first"] == blocks[-1]["first"]
                and audit["retirement"] == blocks[-1]["retired"], "Wrong terminal TEST record")
        projections[profile] = dict(audit=audit, blocks=blocks, digest=pins[f"{profile}/audit.json"],
                                    foundingThrough=instrument["terms"]["foundingThrough"],
                                    continuityThrough=instrument["terms"]["continuityThrough"])
    return projections




def compose(rules, folder=None, binder=None, trials=None, trial_map=None, histories=None, pins=None):
    payload = sources(folder) if folder else {}
    if histories or pins:
        require(folder and histories and pins, "Source, histories and separate pins required")
        payload["runs"] = operating_runs(histories, pins, payload["source"], rules)
    if binder:
        payload["history"] = history(binder)
    if trials:
        require(digest(trials.read_bytes()) == TRIALS, "Changed trial protocol")
        payload["trials"] = rows(trials)
    if trial_map:
        require(digest(trial_map.read_bytes()) ==
                "6c84d8afba6e74493ad2563c0684036196e74e044f9cdeeb4429985e7aef8361", "Wrong Q22 trial map")
        require(trials and folder, "Supply the trial protocol and source register")
        by_id = {r["trial_id"]: r for r in payload["trials"]}
        for row in rows(trial_map):
            require(row["case_id"] in payload["index"], "Unknown case")
            for tid in map(str.strip, row["trials"].split(",")):
                by_id[tid]["related_case_ids"] += ", " + row["case_id"]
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
    parser.add_argument("--sources", type=Path)
    parser.add_argument("--binder", type=Path)
    parser.add_argument("--trials", type=Path)
    parser.add_argument("--trial-map", type=Path)
    parser.add_argument("--histories", type=Path)
    parser.add_argument("--pins", type=Path)
    args = parser.parse_args()
    if any([args.sources, args.binder, args.trials, args.histories]):
        require(not args.output.resolve().is_relative_to(HERE), "Keep private output outside control/")
    html = compose(args.rules, args.sources, args.binder, args.trials, args.trial_map, args.histories, args.pins)
    args.output.write_bytes(html.encode())
    print(digest(html.encode()), args.output.name)
