"""Exercise a fresh productive Ω Asset and recover its metered settlement."""

from argparse import ArgumentParser
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from shutil import copyfile
from statistics import median
from subprocess import check_output
from time import perf_counter_ns

from cryptogenesis import ledger, state_pages, wallet
from cryptogenesis.codec import canonical, digest
from qualification.omega_commerce_gate import committee
from sovereign_compute import (continuity_schedule, frontier, native_sdk, omega_arrangements, omega_assets,
                               omega_campaign, omega_commerce, omega_meter, proof_bundle)
from sovereign_compute.batch_campaign import material

OWNER, OPERATOR, SPONSOR = "sponsor-0", "worker-0", "sponsor-1"
OPPORTUNITY = "construction:economy-transferable-software"
ACCEPTANCE = ["cover each eligible handover exactly once and preserve declared thresholds",
              "minimize completion and agree with exhaustive assignment",
              "recover exact partial payment and reject duplicate cross-agreement usage"]
PLAN = {"acceptance": ACCEPTANCE, "comparator": "complete direct assignment search and ordinary software reuse",
        "scope": "public opportunity, local valueless roles, authored maintenance and review handoff scenarios"}


def public_opportunity(source, destination):
    source = source.resolve(strict=True)
    commit = check_output(("git", "-C", str(source), "rev-parse", "HEAD"), timeout=10).decode().strip()
    if commit != frontier.PUBLIC_SOURCE or check_output(("git", "-C", str(source), "status", "--porcelain"), timeout=10):
        raise ValueError("use the clean pinned public FRONTIER catalogue")
    script = """
import {pathToFileURL} from 'node:url';
const m = await import(pathToFileURL(process.argv[1]));
console.log(JSON.stringify(m.getOpportunity({id:process.argv[2],lang:'en'})));
"""
    raw = check_output(("node", "--input-type=module", "-e", script,
                        str(source / "products/frontier-mcp/core.mjs"), OPPORTUNITY), timeout=20)
    if not 0 < len(raw) <= 64 * 1024:
        raise ValueError("public opportunity exceeds its source bound")
    result = json.loads(raw)
    if result["id"] != OPPORTUNITY or not result["strongestAlternative"]:
        raise ValueError("the published opportunity or observed comparator differs")
    destination.write_bytes(raw)
    return {"source": commit, "id": OPPORTUNITY, "sha256": sha256(raw).hexdigest()}


def direct(document):
    groups, windows, tasks = continuity_schedule.inputs(document)
    best = None
    for assignment in product(*(task["eligible"] for task in tasks)):
        plan = tuple(tuple(task["id"] for task, assigned in zip(tasks, assignment, strict=True) if assigned == window)
                     for window in range(max(assignment) + 1))
        if best is not None and (len(best), best) <= (len(plan), plan):
            continue
        for batch, absent in zip(plan, windows):
            unavailable = set(batch) | set(absent)
            if set(batch) & set(absent) or any(len(set(group["members"]) - unavailable) < group["minimum"] for group in groups):
                break
        else:
            best = plan
    return None if best is None else [list(batch) for batch in best]


def compare(workload):
    timings = {"retained": [], "direct": []}
    for iteration in range(7):
        for name in (timings if iteration % 2 == 0 else reversed(timings)):
            start = perf_counter_ns()
            result = (continuity_schedule.solve if name == "retained" else direct)(workload)
            timings[name].append(perf_counter_ns() - start)
            if name == "retained":
                retained = result
            else:
                conventional = result
        assert retained == conventional, "schedule differs from complete conventional search"
    return {"plan": retained, "median_ns": {key:int(median(values)) for key, values in timings.items()},
            "samples_ns": timings}


def work_inputs(seats):
    primary = {"groups": [{"members": list(seats), "minimum": 3}],
               "windows": [[seats[2]], [], [], [], [], []],
               "tasks": [{"id": seat, "eligible": [0,1,2,3,4,5] if seat != seats[3] else [1,3,5]} for seat in seats]}
    reviewers = ["reviewer-0","reviewer-1","reviewer-2","arbiter"]
    successor = {"groups": [{"members": reviewers[:3], "minimum": 2}, {"members": reviewers[1:], "minimum": 2}],
                 "windows": [[],["reviewer-2"],[],[],[],[]],
                 "tasks": [{"id": name, "eligible":[0,1,2,3,4,5] if name != "arbiter" else [1,3,4,5]} for name in reviewers]}
    return primary, successor


def certify(path, *, live=False, source=None):
    started = perf_counter_ns()
    (path / "seals").mkdir(mode=0o700, parents=True)
    crypto, seats, keys, genesis = material()
    omega_campaign.policies(genesis)["native_compute"].update(omega_commerce=omega_commerce.PROFILE,
                                                               omega_usage=omega_meter.PROFILE)
    opportunity = public_opportunity(source, path / "public-opportunity.json") if source else None
    primary, successor = work_inputs(seats)
    wallet.write_json(path / "plan.json", {**PLAN, "opportunity": opportunity, "primary": primary, "successor": successor})
    artifact = path / "continuity-instrument.py"
    copyfile(continuity_schedule.__file__, artifact)
    implementation = omega_assets.artifact_commitment(artifact)
    terms = digest("continuity-operating-rights", "nonexclusive scoped maintenance and review scheduling")
    wallet.write_json(path / "genesis.json", genesis)
    original = compare(primary)
    if original["plan"] is None:
        raise ValueError("primary maintenance plan is infeasible")
    wallet.write_json(path / "maintenance-plan.json", original)
    spec = digest("continuity-frozen-mandate", wallet.read_json(path / "plan.json"))
    evidence = digest("continuity-review-output", original["plan"])

    with committee(crypto, seats, keys, genesis, live) as (chain, include):
        def submit(value):
            actor = value["actor"]
            body = chain().transaction("compute", actor, value["payload"], valid_for=1)
            packet = ledger.envelope(body, wallet.sign_message(crypto, keys[actor], ledger.tx_message(body)))
            seal = include(packet)
            wallet.write_json(path / "seals" / f"{chain().height:08d}.json", seal)
            return packet

        def post(actor, action, packet):
            submit(native_sdk.proposal(chain(), actor, action, packet))

        def asset_call(actor, action, **params):
            return submit(omega_assets.prepare(chain(), actor, action, 1, params)["proposal"])

        def use(actor, action, job, **params):
            submit(omega_arrangements.prepare_usage(chain(), actor, action, job, **params)["proposal"])

        def close(job):
            use(OPERATOR, "submit", job)
            use("reviewer-1", "review", job, decision={"approve":True,"verdict":digest("continuity-local-review", job)})
            use(SPONSOR, "accept", job)
            use(SPONSOR, "settle", job)

        job = "qualify-continuity"
        post(OWNER, "job_commission", {"job":job,"spec":spec,"worker":OPERATOR,"reviewer":"reviewer-0",
                                      "arbiter":"arbiter","expires":40,"amount":3})
        common = {"job":job,"spec":spec,"evidence":evidence}
        post(OPERATOR, "job_submit", common)
        verdict = {**common, "verdict":digest("direct-reference-checked", original["plan"])}
        post("reviewer-0", "job_review", {**verdict,"approve":True})
        post(OWNER, "job_accept", verdict)
        post(OPERATOR, "job_settle", {"job":job})
        description = {"schema":omega_assets.SCHEMA,"type":"continuity-instrument","version":"first",
                       "implementation":implementation,"rights":terms,"capabilities":["safe-handover"],
                       "qualification": common}
        asset_call(OWNER, "register", description=description)
        asset_call(OWNER, "quote-licence", recipient=OPERATOR, rights=["operate"], until=90, exclusive=False,
                   revocable=True, price=5, deadline=70)
        view = omega_assets.inspect(chain(), 1, description, account=OPERATOR)
        purchase = asset_call(OPERATOR, "buy-licence", quote=view["principal"]["paid_quote"])
        asset = {"contract":1, "description":description}

        def fund(identifier, start):
            windows = [{"start":start,"end":start+1,"expires":start+14,"units":3,"acceptance":spec},
                       {"start":start+17,"end":start+18,"expires":start+29,"units":3,"acceptance":spec}]
            mandate = {"schema":omega_arrangements.SCHEDULE,"id":identifier,"kind":"metered-operation",
                       "asset":view["id"],"description":view["commitment"],"sponsor":SPONSOR,"worker":OPERATOR,
                       "reviewer":"reviewer-1","arbiter":"arbiter","price":11,"cap":66,"periods":windows}
            draft = omega_arrangements.fund_schedule(chain(), mandate, asset)["proposal"]
            submit(draft)
            return draft["payload"]["input"]["steps"][0]

        first = fund("maintenance-delivery", 11)
        duplicate = fund("overlapping-control", 11)
        use(OPERATOR, "operate", first["job"], capability=1)
        if continuity_schedule.solve(primary) != original["plan"]:
            raise ValueError("licensed maintenance planning differed from the qualified outcome")
        post(OPERATOR, omega_meter.OPERATE, {"job":duplicate["job"],"spec":duplicate["spec"],"sequence":1,"capability":1})
        assert chain().state["compute"]["jobs"][duplicate["job"]]["meter"]["used"] == 0
        close(first["job"])
        followup = fund("review-staffing-delivery", 19)
        use(OPERATOR, "cancel", duplicate["job"])
        use(OPERATOR, "operate", followup["job"], capability=1)
        assert omega_assets.inspect(chain(),1,description,account=OPERATOR)["principal"]["can_operate"]
        if omega_assets.artifact_commitment(artifact) != omega_assets.artifact_commitment(Path(continuity_schedule.__file__)):
            raise ValueError("the licensed implementation differs from the installed scheduler")
        inherited = compare(successor)
        if inherited["plan"] is None:
            raise ValueError("successor review handover is infeasible")
        wallet.write_json(path / "successor-plan.json", inherited)
        asset_call(OWNER, "offer-transfer", recipient=None)
        close(followup["job"])
        retained = chain()
        pins = {"chain_id":retained.chain_id,"height":retained.height,"tip":retained.tip,"root":retained.state_commitment()}
        wallet.write_json(path / "pins.json", pins)
        for label, ref in (("primary",first),("overlap",duplicate),("successor",followup)):
            wallet.write_json(path / f"{label}-receipt.json", omega_arrangements.usage_receipt(retained,ref["job"]))
        wallet.write_json(path / "asset-proof.json", omega_assets.prove(retained,1,description))
        wallet.write_json(path / "licence-receipt.json", omega_commerce.purchase_receipt(retained, purchase))
        checkpoint = state_pages.index(retained.state)
        wallet.write_json(path / "manifest.json", checkpoint)
        for key, page in zip(checkpoint["pages"], state_pages.contents(retained.state),strict=True):
            wallet.write_json(path / "pages" / (key.replace(":","-")+".json"), page)
    result = verify(path)
    wallet.write_json(path / "execution-costs.json", {"wall_ns":perf_counter_ns()-started,
        "signed_archive_bytes":sum(item.stat().st_size for item in (path / "seals").glob("*.json")),
        "transport":"four local mTLS processes" if live else "local certification fixture"})
    return result


def verify(path):
    pins = wallet.read_json(path / "pins.json")
    chain = proof_bundle.load_history(path,pins)
    expected = {"primary": (11,22), "overlap": (0,33), "successor": (11,22)}
    for label, outcome in expected.items():
        source = wallet.read_json(path / f"{label}-receipt.json")
        verified = omega_arrangements.verify_usage_receipt(source["proof"], pins["root"], source["identity"])
        if (verified["reviewed_test_units"], verified["refunded_test_units"]) != outcome:
            raise ValueError("certified proceeds and refunds differ from the frozen qualification")
    asset = omega_assets.verify(wallet.read_json(path / "asset-proof.json"), genesis=chain.genesis, pins=pins)
    if asset["description"]["implementation"] != omega_assets.artifact_commitment(path / "continuity-instrument.py"):
        raise ValueError("the sealed implementation differs from the retained instrument")
    licence = omega_commerce.verify_purchase(wallet.read_json(path / "licence-receipt.json")["proof"], pins["root"])
    if licence["paid_test_units"] != 5:
        raise ValueError("certified operating licence payment differs from its exact terms")
    manifest = wallet.read_json(path / "manifest.json")
    restored = state_pages.restore(manifest, lambda key: wallet.read_json(path / "pages" / (key.replace(":","-")+".json")))
    if state_pages.root(manifest) != pins["root"] or restored != chain.state:
        raise ValueError("certified archive and recovered checkpoint differ")
    for filename, input_name in (("maintenance-plan.json","primary"),("successor-plan.json","successor")):
        saved = wallet.read_json(path / filename)["plan"]
        workload = wallet.read_json(path / "plan.json")[input_name]
        if continuity_schedule.solve(workload) != saved or direct(workload) != saved:
            raise ValueError("retained productive output did not reproduce")
    return {"height":chain.height,"root":pins["root"],"payments":{k:list(v) for k,v in expected.items()},
            "licence_test_units":licence["paid_test_units"],"real_base_units":0,"checkpoint_restored":True}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("certify","live","verify"))
    parser.add_argument("directory",type=Path)
    parser.add_argument("--public-source",type=Path)
    args = parser.parse_args()
    result = verify(args.directory) if args.action == "verify" else certify(args.directory, live=args.action == "live", source=args.public_source)
    print(canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()
