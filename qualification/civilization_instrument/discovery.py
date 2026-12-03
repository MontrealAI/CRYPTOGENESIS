"""Register an actual AI-authored opportunity catalogue through the official pinned FRONTIER/HARNESS implementation."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
from cryptogenesis import frontier_adapter


BASE = Path(__file__).resolve().parent
UP = frontier_adapter.UPSTREAM_COMMIT
FRONTIER = "docs/research/frontier-omega-alpha/"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def js_dependencies(repo, destination):
    todo = ["opportunity-portfolio-core.mjs"]
    observed = {}
    while todo:
        name = todo.pop()
        if name in observed:
            continue
        if not re.fullmatch(r"[a-zA-Z0-9_.-]+\.m?js", name):
            raise ValueError("unexpected FRONTIER import")
        raw = subprocess.check_output(["git", "-C", str(repo), "show", UP + ":" + FRONTIER + name])
        observed[name] = sha(raw)
        (destination / name).write_bytes(raw)
        todo.extend(m.decode() for m in re.findall(rb"(?:from\s+|import\s*)['\"]\./([^'\"]+)['\"]", raw))
    return observed


def run(upstream, harness, out):
    out.mkdir(parents=True, exist_ok=True)
    raw=(BASE/"opportunities.json").read_bytes()
    source=json.loads(raw)
    training=json.loads((BASE/"training-sources.json").read_bytes())
    with tempfile.TemporaryDirectory() as d:
        stage=Path(d)
        sources=js_dependencies(upstream,stage)
        subprocess.run(["node",str(BASE/"register.mjs"),str(stage/"opportunity-portfolio-core.mjs"),
                        str(BASE/"opportunities.json"),str(out/"frontier-portfolio.json")],check=True)
    portfolio=json.loads((out/"frontier-portfolio.json").read_bytes())
    prior={item["id"]:item for item in source["opportunities"]}
    connected=frontier_adapter.connect(harness)
    specimens=[{"id":row["id"],"priority":3-i,"dependencies":{"raw_register":sha(raw),
                "training_manifest":sha((BASE/"training-sources.json").read_bytes())},
                "spec":{"id":row["id"],"status":row["status"],"source_count":len(row["sources"])}}
               for i,row in enumerate(source["opportunities"])]
    def check(spec):
        s=prior[spec["id"]]
        returned=next(x for x in portfolio["opportunities"] if x["id"]==s["id"])
        valid=(returned["status"]==spec["status"] and len(returned["sources"])==spec["source_count"]
               and returned["origin"]["returnSha256"]==sha(raw) and bool(s["beneficiary"]) and bool(s["strongestAlternative"]))
        return {"accepted":valid,"outcome_sha256":sha(json.dumps(spec,sort_keys=True).encode())}
    index=connected.evidence_index("frontier-opportunity-source-integrity.v1",clock=lambda:0)
    actual=connected.successor_select(index,specimens,len(specimens),check)
    repeated=connected.successor_select(index,specimens,len(specimens),check)
    if actual["verification_calls"]!=3 or repeated["verification_calls"] or actual["unresolved"] or not all(x["accepted"] for x in actual["outcomes"]):
        raise ValueError("actual HARNESS failed catalogue or exact-cache control")
    report={"schema":"civilization.frontier.discovery.v1","canonical_source":"c28c8b96ee8aed4569fa3cecbda7c47ef7e6b997",
            "source_revision":UP,"catalogue_module_hashes":sources,"harness_provenance":connected.provenance(),
            "native_portfolio_schema":portfolio["schema"],"focused":portfolio["focusOpportunityId"],
            "register_sha256":sha(raw),"portfolio_sha256":sha((out/"frontier-portfolio.json").read_bytes()),
            "training_sha256":sha((BASE/"training-sources.json").read_bytes()),"source_families":len(training["sources"]),
            "catalogue_verification":actual,"unchanged_memo_control":repeated,
            "scope":"A real AI engineer selected the research opportunity. The actual upstream FRONTIER portfolio normalized and committed the entries; HARNESS independently rechecked their dependency binding. No technical outcome or payment is inferred."}
    (out/"discovery-receipt.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("upstream","harness","out"):
        p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args(); doc=run(a.upstream.resolve(),a.harness.resolve(),a.out.resolve());print(doc["focused"],doc["portfolio_sha256"])
