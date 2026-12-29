"""Derive local coverage without changing a single formal register disposition."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

# A source link alone is never evidence of execution.
BINDER = "bind311.qualify / bind34.inspect_review / bind35.link"
R37 = "founding37.TrialLedger / q17.run"
R38 = "evolution38.Evolution / aur_run.extend"
MISS = "aurarchy.Companion / aur_run.extend"
RISE = "rise.Ascent / q20.continue_trial"
MONEY = "rise.reserved / rise.covered / rise.Ascent / aur_audit.Undertaking"
WORK = "rise_work.propose / rise_work.verify / aur_audit.check_plan"
REUSE = "rise_work.comparison / rise_causal.study"
AUDIT = "aur_audit / q20.main"
PREVIOUS = "899ed33dbc0051067355eb2830265609b64751fae9b5d76b7847ee398cb0b5cb"


def trace(root, previous=None):
    def get(name):
        return json.loads((root/name).read_text())

    matrix, v, audit = map(get,("matrix.json","viewer.json","audit.json"))
    if audit["tip"]!=v["tip"] or audit["certificates"]!=len(v["history"]):
        raise ValueError("unmatched replay")
    by_action = {}
    for row in v["history"]:
        by_action.setdefault(row["action"],[]).append(str(row["height"]))

    def blocks(*names):
        return " · ".join(n+" @ "+",".join(by_action[n]) for n in names)

    def record(code,evidence,reason,status="PARTIAL"):
        return dict(code=code,evidence=evidence,reason=reason,status=status)

    cases, clauses, schedules = {}, {}, {}
    historic = {}
    if previous:
        if sha256(previous.read_bytes()).hexdigest()!=PREVIOUS:
            raise ValueError("unrecognized historical evidence")
        with previous.open(encoding="utf-8-sig", newline="") as stream:
            historic = {x["case_id"]:x for x in csv.DictReader(stream)}
        if list(historic)!=[x["case_id"] for x in matrix["cases"][:104]]:
            raise ValueError("prior record order")
    for item in matrix["cases"]:
        key = item["case_id"]
        old = historic.get(key)
        evidence = "matrix.json · "+key
        if old:
            evidence += " · R3.8 historical only · "+old["record"]+" · "+old["observation"]
        cases[key] = record(BINDER,evidence,"Source identity only. Independent qualification on this profile outstanding.","HOLD")
    for i,heights in enumerate(["3, 5–7, 9","1–7","1–15","9","7–11","8–9","10–15"],1):
        cases[f"R37-{i:02}"] = record(R37,"history/"+heights+" · run.json",
            "A27 exercised locally. Fixture controls cannot establish real independence or readiness.")
    for i,heights in enumerate(["origin","22–24","22–24","22","22–24","22–39"],1):
        cases[f"R38-{i:02}"] = record(R38,"history/"+heights+" · timeline.csv",
            "A28 bounded watch role. External service, real control and open-ended growth remain unverified.")
    opening = blocks("appoint","constitute")
    missions = blocks("aur-assign","rise-advice")
    dispute = blocks("rise-refuse","contest","resolve","rise-appeal")
    jobs = blocks("rise-submit","rise-accept","rise-settle")
    capital = blocks("rise-open","rise-release","rise-invest","rise-settle")
    decision = blocks("rise-study","rise-compare")
    profile = "companion.json · pins · history/origin · replay.json · audit.json"
    authority = "Separate TEST keys, single operator. No field eligibility, custody or actual independent acceptance."
    cases.update({
        "R310-01":record(MISS,missions,"One vote per seat. No rights conferred by title.","PASS"),
        "R310-02":record(R37,opening,authority),
        "R310-03":record(RISE,dispute+" · run.json","Narrow correction path only. Full due process and actual disinterest remain open."),
        "R310-04":record(WORK,jobs+" · "+dispute,"Deterministic agent and independent implementation on one host."),
        "R310-05":record("aur_cases.solar / "+MISS,blocks("aur-charter","aur-run")+" · 39",
                          "Illustrative reversal and local recovery. No physical service or field resilience."),
        "R310-06":record(REUSE,decision+" · timing.json","Serial work units and local timing only. External cost and staffing unknown."),
        "R310-07":record(R38,blocks("establish","enroll","activate")+" · "+missions,
                          "Prospective assignment and handoff. Involuntary vacancy and Founder succession outside this exercise."),
        "R310-08":record(BINDER+" / "+AUDIT,profile,"Nested R3.10 verified. Independent institutional assurance outstanding."),
        "R311-01":record("rise_design.extract / "+MISS,missions+" · design.json · run.json",authority),
        "R311-02":record(REUSE,decision+" · timing.json","Matched synthetic comparisons. No universal office or duty requirement.","PASS"),
        "R311-03":record(RISE,capital+" · "+dispute,"Claims survive material change. Approval independence remains synthetic."),
        "R311-04":record(MONEY,jobs+" · "+decision,"Once-only conditional TEST clearing. Costs are fixed contracts. No external earnings.","PASS"),
        "R311-05":record(WORK+" / "+REUSE,decision+" · causal-timing.json",
                          "Matched ablation on one follow-on batch. No general causal superiority or recursive gain established.","PASS"),
        "R311-06":record(MONEY,capital+" · "+decision,"Prior net funds the second order by choice. Further investment held.","PASS"),
        "R311-07":record(R38+" / "+RISE,missions+" · "+dispute,"Real operators, authority succession and independent custody unverified."),
        "R311-08":record(BINDER+" / "+AUDIT,profile,"Exact unsigned source. All formal decisions await competent independent review.")})

    if (root/"no-demand/events.json").is_file():
        other = get("no-demand/events.json")
        if (other["origin"] == v["origin"] or get("no-demand/history/trust")["build"] != v["build"]
                or other["released"] != 10 or other["reinvestment"] != "refused" or other["reserved"] != [0,0]):
            raise ValueError("invalid separate control")
        for name in ("R311-04", "R311-06"):
            cases[name]["evidence"] += " · no-demand/history/16–20 and declined"

    def join(keys, source):
        covered = [k for k in keys if k in cases and cases[k]["status"]!="HOLD"]
        code = " | ".join(dict.fromkeys(cases[k]["code"] for k in covered)) or BINDER
        refs = " · ".join(keys) or "No direct case link in this source"
        evidence = source+" · "+refs
        if covered:
            return record(code,evidence,"Only the linked TEST slices have observations. See the case entries for precise limits.")
        return record(code,evidence,"Exact source only. No current execution result attributed.","HOLD")

    for x in matrix["clauses"]:
        clauses[x["clause"]] = join(x["resolved_cases"],x["source"]+" p."+str(x["page"]))
    for x in matrix["schedules"]:
        schedules[x["id"]] = join(x["references"],x["id"]+" · "+x["title"])
    docs = dict(cases=cases,clauses=clauses,schedules=schedules)
    for key,n in (("cases",120),("clauses",205),("schedules",30)):
        if len(docs[key])!=n or len(matrix[key])!=n or any(x["disposition"]!="HOLD" for x in matrix[key]):
            raise ValueError("unexpected register")
    (root/"mapping.json").write_text(json.dumps(docs,indent=2))
    with (root/"trace.csv").open("w",newline="",encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(["kind","id","formal","local","code","evidence","limits"])
        for kind,records in docs.items():
            for key,row in records.items():
                writer.writerow([kind,key,"HOLD",row["status"],row["code"],row["evidence"],row["reason"]])


if __name__=="__main__":
    trace(*map(Path,sys.argv[1:]))
