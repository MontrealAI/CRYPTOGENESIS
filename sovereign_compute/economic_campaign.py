"""Execute a public opportunity through native milestones and carry its verifier forward."""

from argparse import ArgumentParser
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from cryptogenesis import extensions, ledger, state_pages, wallet
from cryptogenesis.codec import canonical, digest, loads
from qualification.live_admission import submit
from qualification.live_admission_campaign import LiveNetwork
from qualification.native_history import NativeHistory, seal_reader
from qualification.unified_rules import StandardNativeLedger

from . import assets, native, native_jobs, native_sdk, proof_bundle
from .batch_campaign import material
from .frontier import OPPORTUNITY, accept_opportunity, capture_public
from .proof_bundle import load_history
from .workflow import Workbench


PLAN = Path(__file__).with_name("economic-genesis-plan.json")
USE = "verify-native-app-records"
NAMES = ("portable-job-audit", "successor-wallet-audit")
AMOUNTS = (13, 17)


def direct(current, wanted):
    return [{"section": section, "record": key,
             "value": native_sdk.verify_record_proof(
                 native_sdk.record_proof(current, section, key), current.state_commitment(), section, key)}
            for section, key in sorted(wanted)]


def measure(source, settings, count, stage):
    pins, wanted = settings["pins"], settings["selection"]
    cold, construction, packed, conventional, conventional_build = [], [], [], [], []
    artifact = None
    for _ in range(count):
        began = perf_counter_ns()
        current = load_history(source, pins)
        cold.append(perf_counter_ns() - began)

        began = perf_counter_ns()
        compact = proof_bundle.create(current, wanted)
        compact_wire = canonical(compact)
        construction.append(perf_counter_ns() - began)
        began = perf_counter_ns()
        compact_result = proof_bundle.verify(loads(compact_wire), pins["root"], wanted)
        packed.append(perf_counter_ns() - began)

        began = perf_counter_ns()
        singles = [canonical(native_sdk.record_proof(current, section, key)) for section, key in sorted(wanted)]
        conventional_build.append(perf_counter_ns() - began)
        began = perf_counter_ns()
        baseline = [{"section": section, "record": key, "value": native_sdk.verify_record_proof(
            loads(raw), pins["root"], section, key)} for raw, (section, key) in zip(singles, sorted(wanted), strict=True)]
        conventional.append(perf_counter_ns() - began)
        if compact_result != baseline:
            raise ValueError("proof strategies disagree")
        if artifact is None:
            artifact = compact
        elif compact != artifact:
            raise ValueError("proof generation is not deterministic")
    if stage == "jobs":
        if any(record["value"]["status"] != "settled" or record["value"]["amount"] != 15
                or record["value"]["escrow"] != 0 for record in baseline):
            raise ValueError("the audited settlements do not match the frozen terms")
    else:
        asset = assets.inspect(current, 1, 1, "recipient")
        if (asset["issued"], asset["balance"]) != ("9007199254740993", "3"):
            raise ValueError("the installed wallet supply differs from the frozen exact values")
    substituted = deepcopy(artifact)
    substituted["manifest"]["count"] += 1
    try:
        proof_bundle.verify(substituted, pins["root"], wanted)
    except ValueError:
        control = "substituted root refused"
    else:
        raise ValueError("corrupted artifact was accepted")
    source_bytes = (source / "genesis.json").stat().st_size
    source_bytes += sum(path.stat().st_size for path in (source / "seals").glob("*.json"))
    result = {"replay_ns": int(median(cold)), "bundle_build_ns": int(median(construction)),
              "bundle_verify_ns": int(median(packed)), "individual_build_ns": int(median(conventional_build)),
              "individual_verify_ns": int(median(conventional)), "full_source_bytes": source_bytes,
              "bundle_bytes": len(compact_wire), "individual_bytes": sum(map(len, singles)),
              "control": control, "result": digest("application-audit-records-v1", baseline)}
    return artifact, result


def run(output, frontier, jobs, wallet_source):
    output.mkdir(mode=0o700)
    seals = output / "seals"
    seals.mkdir()
    frozen = wallet.read_json(PLAN)
    wallet.write_json(output / "frozen-plan.json", frozen)
    signal = capture_public(frontier, output / "public-opportunity.json")
    crypto, validators, keys, genesis = material()
    genesis["native_compute"] = {
        "profile": native.ECONOMY_PROFILE, "base_fee": 3, "fuel_price": 1,
        "batch": {"actions": 4, "bytes": ledger.MAX_NATIVE_BATCH_BYTES, "fuel": native.MAX_FUEL, "collect_ms": 0},
        "storage": {"pages": state_pages.APP_PAGE_ENVELOPE, "reserved_bytes": state_pages.APP_BYTE_ENVELOPE},
    }
    initial = StandardNativeLedger(genesis, crypto)
    wallet.write_json(output / "genesis.json", genesis)
    extension_key = wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
    reg = {"schema": extensions.REGISTRY, "version": 2, "chain_id": initial.chain_id, "extensions": {
        "frontier": {"capabilities": ["opportunity-brief"], "policy": ledger.make_policy(extension_key.values())}}}
    reg_pin = extensions.registry_pin(reg)
    brief_path = output / "qualified-brief.json"
    wallet.write_json(brief_path, {"schema": OPPORTUNITY, "opportunity": signal["id"],
        "objective": "Carry exact native settlement guarantees through a change of application domain",
        "artifact": signal["upstream_sha256"],
        "acceptance": [frozen["jobs"]["acceptance"], frozen["assets"]["acceptance"]]})
    raw = brief_path.read_bytes()
    body = {"schema": extensions.RECORD, "chain_id": initial.chain_id, "height": 0, "tip": initial.tip,
            "registry": reg_pin, "principal": "frontier", "capability": "opportunity-brief", "sequence": 1,
            "issued_at": 100, "expires_at": 200,
            "artifact": {"sha256": sha256(raw).hexdigest(), "size": len(raw), "format": "application/json"}}
    attestation = {"body": body, "signatures": wallet.sign_message(crypto, extension_key, extensions.message(body))}
    brief = accept_opportunity(initial, reg, reg_pin, attestation, brief_path, at_unix=120)
    wallet.write_json(output / "opportunity-attestation.json", {"registry": reg, "pin": reg_pin, "record": attestation})
    terms = [{"schema": "sovereign.artifact-retention-terms.v1", "use": USE, "licence": "authorized-local-replay-v1",
              "references": [] if index == 0 else [NAMES[0]], "inputs": [brief["commitment"], frozen[label]["pins"]["root"]]}
             for index, label in enumerate(("jobs", "assets"))]
    steps = [{"job": job, "worker": f"worker-{index}", "reviewer": f"reviewer-{index}", "arbiter": "arbiter",
              "spec": digest("sovereign-capability-terms-v1", requirements), "amount": AMOUNTS[index],
              "expires": 60 + index * 10} for index, (job, requirements) in enumerate(zip(NAMES, terms, strict=True))]
    wallet.write_json(output / "terms.json", terms)
    implementation = sha256(Path(proof_bundle.__file__).read_bytes()).hexdigest()
    trace, reports, references = [], {}, []
    started = perf_counter_ns()
    with TemporaryDirectory() as scratch, LiveNetwork(Path(scratch) / "peers", initial,
            {name: keys[name] for name in validators}, tls=True, governed=True) as peers, Workbench(
                Path(scratch) / "graph", initial.chain_id) as graph:
        peers.start(validators)

        def send(actor, action, fields, *, valid=True):
            tx_start = perf_counter_ns()
            tx = peers.ledger.transaction("compute", actor, {"action": action, "input": fields})
            item = ledger.envelope(tx, wallet.sign_message(crypto, keys[actor], ledger.tx_message(tx)))
            observation = submit(peers.root / validators[0], item, standard=True)
            if observation["accepted"] != valid:
                raise AssertionError(observation)
            if valid:
                height = peers.ledger.height + 1
                seal = peers.collect(height, validators)
                wallet.write_json(seals / f"{height:08}.json", seal)
            trace.append({"action": action, "envelope_bytes": len(canonical(item)), "accepted": valid,
                          "elapsed_ns": perf_counter_ns() - tx_start})

        send("sponsor-0", native_jobs.BUNDLE_ACTION, {"steps": steps})
        send("worker-1", "job_submit", {"job": NAMES[1], "spec": steps[1]["spec"],
                                      "evidence": digest("advance-control", "premature")}, valid=False)
        for index, (label, source) in enumerate((("jobs", jobs), ("assets", wallet_source))):
            if index:
                matches = graph.discover(USE)
                if [item["id"] for item in matches] != [references[0]["id"]]:
                    raise AssertionError("successor could not discover the available qualified implementation")
                prior = graph.open_artifact(matches[0]["id"])
                if prior["implementation_sha256"] != implementation:
                    raise AssertionError("the retained implementation does not match the loaded verifier")
            proof, measurement = measure(source, frozen[label], frozen["repetitions"], label)
            record = {"schema": "sovereign.proof-campaign-artifact.v1", "scope": label,
                      "root": frozen[label]["pins"]["root"], "implementation_sha256": implementation,
                      "prior_capability": references[0]["id"] if index else None,
                      "proof": proof, "result": measurement["result"]}
            path = output / f"{label}-artifact.json"
            wallet.write_json(path, record)
            acceptance = {"job": NAMES[index], "spec": steps[index]["spec"],
                          "evidence": digest("sovereign-retained-artifact-v1", wallet.read_json(path))}
            send(f"worker-{index}", "job_submit", acceptance)
            # The review path uses the existing self-contained proof verifier on independently replayed seals.
            conventional = direct(load_history(source, frozen[label]["pins"]), frozen[label]["selection"])
            independently_computed = digest("application-audit-records-v1", conventional)
            if independently_computed != record["result"]:
                raise AssertionError("the separate conventional verifier rejected the submitted result")
            verdict = {"scope": "separate-verification-path-on-one-local-operator", "result": independently_computed,
                       "job": NAMES[index], "evidence": acceptance["evidence"]}
            wallet.write_json(output / f"{label}-verdict.json", verdict)
            reviewed = {**acceptance, "verdict": digest("sovereign-campaign-verdict-v1", verdict)}
            send(f"reviewer-{index}", "job_review", {**reviewed, "approve": True})
            send("sponsor-0", "job_accept", reviewed)
            send("sponsor-0", "job_settle", {"job": NAMES[index]})
            retained = graph.retain_artifact(peers.ledger, NAMES[index], terms[index], path)
            wallet.write_json(output / f"{label}-capability.json", retained)
            references.append(retained)
            reports[label] = measurement
        final = peers.ledger
        if not all(graph.eligible(item["id"]) for item in references):
            raise AssertionError("qualified graph reference became unavailable")
        if native.locked_supply(final.state) != 0 or references[1]["references"] != [references[0]["id"]]:
            raise AssertionError("native settlement and successor links do not agree")
    result = {"chain_id": final.chain_id, "tip": final.tip, "root": final.state_commitment(), "height": final.height,
              "opportunity": signal, "scope": "public FRONTIER and one local operator",
              "real_base_units": 0, "settled_test_units": sum(AMOUNTS), "measurements": reports, "trace": trace,
              "elapsed_ns": perf_counter_ns() - started}
    wallet.write_json(output / "report.json", result)
    replay(output)
    return result


def replay(output, *, pins=None):
    report = wallet.read_json(output / "report.json")
    if pins is not None and any(report[key] != pins[key] for key in ("chain_id", "height", "tip", "root")):
        raise ValueError("campaign differs from the independently retained pins")
    current = load_history(output, report)
    frozen = wallet.read_json(output / "frozen-plan.json")
    if frozen != wallet.read_json(PLAN):
        raise ValueError("campaign differs from the reviewed prospective plan")
    raw = (output / "public-opportunity.json").read_bytes()
    attestation = wallet.read_json(output / "opportunity-attestation.json")
    accepted = accept_opportunity(StandardNativeLedger(current.genesis, current.crypto),
        attestation["registry"], attestation["pin"], attestation["record"], output / "qualified-brief.json", at_unix=120)
    if (sha256(raw).hexdigest() != report["opportunity"]["upstream_sha256"]
            or sha256(raw).hexdigest()
            != wallet.read_json(output / "qualified-brief.json")["artifact"]):
        raise ValueError("qualified brief differs from the retained public source")
    terms = wallet.read_json(output / "terms.json")
    prior = None
    for job, label, requirements in zip(NAMES, ("jobs", "assets"), terms, strict=True):
        summary = wallet.read_json(output / f"{label}-artifact.json")
        observed = proof_bundle.verify(summary["proof"], frozen[label]["pins"]["root"], frozen[label]["selection"])
        record = current.state["compute"]["jobs"][job]
        if (requirements["inputs"] != [accepted["commitment"], frozen[label]["pins"]["root"]]
                or summary["prior_capability"] != prior or summary["root"] != frozen[label]["pins"]["root"]
                or record["status"] != "settled" or record["spec"] != digest("sovereign-capability-terms-v1", requirements)
                or record["evidence"] != digest("sovereign-retained-artifact-v1", summary)
                or record["verdict"] != digest("sovereign-campaign-verdict-v1", wallet.read_json(output / f"{label}-verdict.json"))
                or summary["result"] != digest("application-audit-records-v1", observed)):
            raise AssertionError("archive did not authenticate the economic and artifact outcomes")
        graph = wallet.read_json(output / f"{label}-capability.json")
        trusted_head = NativeHistory(wallet.read_json(output / "genesis.json"), report["chain_id"], seal_reader(output / "seals"))
        position = 5 if prior is None else 9
        block = trusted_head.read_seal(position)["native_block"]["body"]
        from cryptogenesis.ledger import block_id

        anchored, _ = trusted_head.advance(position, block_id(block))
        retained = proof_bundle.verify(graph["proof"], anchored.state_commitment(), [["jobs", job]])
        if (graph["references"] != ([] if prior is None else [prior]) or retained[0]["value"] != record
                or graph["node"]["state_root"] != anchored.state_commitment()
                or graph["node"]["tip"] != anchored.tip or graph["node"]["terms"] != requirements
                or graph["id"] != digest("sovereign-artifact-capability-v1", graph["node"])):
            raise AssertionError("retained dependency or certified proof changed")
        prior = graph["id"]
    return {"height": current.height, "root": current.state_commitment(), "settled_test_units": sum(AMOUNTS)}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "replay"))
    parser.add_argument("output", type=Path)
    for name in ("frontier", "jobs", "wallet"):
        parser.add_argument("--" + name, type=Path)
    parser.add_argument("--pins", type=Path, help="separately retained campaign trust pins")
    args = parser.parse_args()
    if args.action == "run":
        if not all((args.frontier, args.jobs, args.wallet)):
            parser.error("provide the frozen FRONTIER checkout and both source archives")
        result = run(args.output, args.frontier, args.jobs, args.wallet)
    else:
        result = replay(args.output, pins=wallet.read_json(args.pins) if args.pins else None)
    print(canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()
