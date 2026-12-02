"""Exercise native Ω Asset rights on actual valueless validators and retained histories."""

from argparse import ArgumentParser
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from cryptogenesis import ledger, state_pages, wallet
from cryptogenesis.codec import canonical, digest
from cryptogenesis.submission import transaction_id
from qualification.live_admission import submit
from qualification.live_admission_campaign import LiveNetwork
from qualification.unified_rules import StandardNativeLedger

from . import frontier, native, omega_arrangements, omega_assets, omega_graph, omega_instrument, omega_protocol, proof_bundle
from .batch_campaign import material


PLAN = {
    "schema": "sovereign.omega-genesis-campaign.v1",
    "opportunity": "signal:proof-preserving-software",
    "acceptance": ["reconstruct every terminal native Job from signed history", "match exact sponsored amounts and escrow",
                   "refuse wrong proof inputs and operation without the current operating right"],
    "workloads": ["strict execution archive with settlement and refund", "agent interruption archive with restored settlement"],
    "comparators": ["direct verified replay and full escrow reconciliation", "same installed instrument under an authenticated right"],
    "limits": "public FRONTIER catalogue, locally administered reviewers, valueless assets and no commercial evidence",
}


def policies(genesis):
    genesis["native_compute"] = {"profile": native.STRICT_PROFILE, "base_fee": 3, "fuel_price": 1,
        "compile_byte_fee": 1, "omega_assets": omega_protocol.PROFILE,
        "batch": {"actions": 4, "bytes": ledger.MAX_NATIVE_BATCH_BYTES, "fuel": native.MAX_FUEL, "collect_ms": 0},
        "storage": {"pages": state_pages.APP_PAGE_ENVELOPE, "reserved_bytes": state_pages.APP_BYTE_ENVELOPE}}
    return genesis


def pins(document):
    return {"chain_id": document["chain_id"], "height": document["height"], "tip": document["tip"],
            "root": document.get("root") or document["state_root"]}


def ordinary(history):
    """A direct independently assembled comparison over the same verified history."""
    records = history.ledger.state["compute"]["jobs"]
    return {name: (value["status"], value["amount"], value["escrow"]) for name, value in records.items()}


def run(output, catalogue, first, first_pin, successor, successor_pin):
    output.mkdir(mode=0o700)
    (output / "seals").mkdir()
    (output / "artifacts").mkdir()
    challenge, followup = pins(wallet.read_json(first_pin)), pins(wallet.read_json(successor_pin))
    if challenge == followup:
        raise ValueError("qualify on a distinct certified successor archive")
    wallet.write_json(output / "plan.json", {**PLAN, "first": challenge, "successor": followup})
    opportunity = frontier.capture_public(catalogue, output / "public-opportunity.json")
    scope = digest("omega-campaign-frozen-acceptance-v1", wallet.read_json(output / "plan.json"))
    crypto, seats, keys, genesis = material()
    initial = StandardNativeLedger(policies(genesis), crypto)
    wallet.write_json(output / "genesis.json", genesis)
    instrument = omega_assets.artifact_commitment(Path(omega_instrument.__file__))
    material_file = output / "artifacts" / (instrument.replace(":", "-") + ".artifact")
    copyfile(omega_instrument.__file__, material_file)
    rights = {"schema": "sovereign.omega-test-operating-terms.v1", "scope": "operate the enrolled public verifier",
              "license": "voluntary valueless commissioning", "entitlement": "digital operation and explicit service escrow"}
    wallet.write_json(output / "rights.json", rights)
    authority, operator = "sponsor-0", "worker-1"
    measurements, adverse = {}, []

    with TemporaryDirectory() as directory:
        with LiveNetwork(Path(directory) / "nodes", initial, {seat: keys[seat] for seat in seats}, tls=True) as net:
            net.start(seats)

            def certify(proposal):
                who = proposal["actor"]
                body = net.ledger.transaction("compute", who, proposal["payload"], valid_for=1)
                item = ledger.envelope(body, wallet.sign_message(crypto, keys[who], ledger.tx_message(body)))
                reply = submit(net.root / seats[0], item, standard=True)
                if not reply["accepted"]:
                    raise ValueError(reply)
                height = net.ledger.height + 1
                seal = net.collect(height, seats)
                wallet.write_json(output / "seals" / f"{height:08d}.json", seal)
                return transaction_id(item)

            def work(actor, action, fields):
                return certify({"actor": actor, "payload": {"action": action, "input": fields}})

            def asset(actor, action, contract=1, **fields):
                return certify(omega_assets.prepare(net.ledger, actor, action, contract, fields)["proposal"])

            def finish(commission, spec, result):
                proof = digest("omega-campaign-audit-output-v1", result)
                base = {"job": commission["job"], "spec": spec, "evidence": proof}
                work(commission["worker"], "job_submit", base)
                verdict = digest("omega-local-review-v1", {"proof": proof, "scope": scope, "ordinary-match": True})
                work(commission["reviewer"], "job_review", {**base, "verdict": verdict, "approve": True})
                work(commission["sponsor"], "job_accept", {**base, "verdict": verdict})
                work(commission["worker"], "job_settle", {"job": commission["job"]})
                return {"job": commission["job"], "spec": spec, "evidence": proof}

            def compare(source, pin, *, first_stage, receipt=None, description=None):
                start = perf_counter_ns()
                history = proof_bundle.verified_history(source, pin)
                replay = perf_counter_ns() - start
                start = perf_counter_ns()
                baseline = ordinary(history)
                direct = perf_counter_ns() - start
                start = perf_counter_ns()
                result = (omega_instrument.audit(history) if first_stage else omega_instrument.run_authorized(
                    net.ledger, 1, description, operator, receipt, material_file, history))
                elapsed = perf_counter_ns() - start
                fields = {row["job"]: (row["status"], row["amount"], row["escrow"]) for row in result["records"]}
                if fields != baseline or result["settled_test_units"] <= 0:
                    raise ValueError("auditor disagrees on exact native economic records")
                metrics = {"full_replay_ns": replay, "direct_state_read_ns": direct, "instrument_and_verification_ns": elapsed,
                           "records": len(fields), "signed_archive_bytes": sum(p.stat().st_size for p in (source / "seals").glob("*.json"))}
                return result, metrics

            seed = {"job": "omega-01-qualify", "sponsor": authority, "worker": "worker-0", "reviewer": "reviewer-0",
                    "arbiter": "arbiter", "amount": 13, "expires": 90}
            work(authority, "job_commission", {**{k: v for k, v in seed.items() if k != "sponsor"}, "spec": scope})
            report, measurements["first"] = compare(first, challenge, first_stage=True)
            wallet.write_json(output / "qualification-result.json", report)
            link = finish(seed, scope, report)
            description = {"schema": omega_assets.SCHEMA, "type": "software-instrument", "version": "v1",
                           "implementation": instrument, "rights": digest("omega-test-license-v1", rights),
                           "capabilities": ["reconcile-native-escrow"], "qualification": link,
                           "provenance": [digest("omega-public-signal-v1", opportunity)]}
            wallet.write_json(output / "asset-v1.json", description)
            asset(authority, "register", description=description)
            entry = {"contract": 1, "description": description}
            try:
                omega_assets.prepare(net.ledger, operator, "operate", 1, {"capability": 1})
            except ValueError:
                adverse.append("uncertified operator refused")
            else:
                raise AssertionError("operation was available before the licence")
            asset(authority, "offer-licence", recipient=operator, rights=["operate"], until=100, exclusive=False, revocable=True)
            offer = omega_assets.inspect(net.ledger, 1, description, account=operator)
            asset(operator, "accept-licence", exact_terms=offer["principal"]["offer_terms"])
            goal = omega_graph.discover(net.ledger, [entry], "reconcile-native-escrow", operator, artifact_root=output / "artifacts")
            assert goal["candidate_assets"] == [offer["id"]]
            agreement = {"schema": omega_arrangements.SCHEMA, "asset": offer["id"], "description": offer["commitment"],
                         "input": followup["root"], "acceptance": scope, "sponsor": "sponsor-1", "worker": operator,
                         "reviewer": "reviewer-1", "arbiter": "arbiter", "job": "omega-02-successor", "amount": 19, "expires": 95}
            wallet.write_json(output / "agreement.json", agreement)
            out = omega_arrangements.commission(net.ledger, agreement, entry)
            certify(out["proposal"])
            permit = asset(operator, "operate", capability=1)
            result, measurements["successor"] = compare(successor, followup, first_stage=False, receipt=permit, description=description)
            wallet.write_json(output / "successor-result.json", result)
            link2 = finish(agreement, out["proposal"]["payload"]["input"]["spec"], result)
            receipt = omega_arrangements.receipt(net.ledger, agreement, entry)
            assert receipt["settled_test_units"] == agreement["amount"]
            wallet.write_json(output / "service-receipt.json", receipt)
            asset(authority, "revoke-licence", recipient=operator)
            try:
                omega_instrument.run_authorized(net.ledger, 1, description, operator, permit, material_file,
                                                proof_bundle.verified_history(successor, followup))
            except ValueError:
                adverse.append("revoked prior receipt refused")
            else:
                raise AssertionError("the old receipt regained operating permission")
            asset(authority, "offer-transfer", recipient="sponsor-2")
            asset("sponsor-2", "acquire")
            new = {**description, "version": "v2", "predecessor": offer["id"], "qualification": link2,
                   "dependencies": [offer["id"]], "capabilities": ["reconcile-agent-escrow"]}
            asset("sponsor-2", "register", contract=2, description=new)
            wallet.write_json(output / "asset-v2.json", new)
            owned = omega_graph.discover(net.ledger, [entry, {"contract": 2, "description": new}], "reconcile-agent-escrow",
                                         "sponsor-2", artifact_root=output / "artifacts")
            assert len(owned["operating_dependencies"]) == 2
            wallet.write_json(output / "owner-graph.json", owned)
            for name, contract, doc in (("first", 1, description), ("successor", 2, new)):
                wallet.write_json(output / (name + "-proof.json"), omega_assets.prove(net.ledger, contract, doc))
            final = {"chain_id": net.ledger.chain_id, "height": net.ledger.height, "tip": net.ledger.tip,
                     "root": net.ledger.state_commitment(), "operation": permit, "scope": PLAN["limits"],
                     "settled_test_units": seed["amount"] + receipt["settled_test_units"], "real_base_units": 0,
                     "measurements": measurements, "adverse": adverse}
    wallet.write_json(output / "report.json", final)
    replay(output, final)
    return final


def replay(output, final):
    ledger = proof_bundle.load_history(output, pins(final))
    for name in ("first", "successor"):
        proof = wallet.read_json(output / (name + "-proof.json"))
        decoded = omega_assets.verify(proof, genesis=ledger.genesis, pins=pins(final))
        if decoded["qualification"] != "exact-settled-job":
            raise ValueError("certified source did not recover the asset qualification")
    if sum(record["amount"] for record in ledger.state["compute"]["jobs"].values() if record["status"] == "settled") != final["settled_test_units"]:
        raise ValueError("exact native settlement did not reproduce")
    return {"height": ledger.height, "root": ledger.state_commitment(), "settled_test_units": final["settled_test_units"]}


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "replay"))
    parser.add_argument("output", type=Path)
    parser.add_argument("--frontier", type=Path)
    parser.add_argument("--first", type=Path)
    parser.add_argument("--first-pin", type=Path)
    parser.add_argument("--successor", type=Path)
    parser.add_argument("--successor-pin", type=Path)
    parser.add_argument("--pins", type=Path)
    args = parser.parse_args(argv)
    if args.action == "run":
        result = run(args.output, args.frontier, args.first, args.first_pin, args.successor, args.successor_pin)
    else:
        result = replay(args.output, wallet.read_json(args.pins))
    print(canonical(result).decode("ascii"))


if __name__ == "__main__":
    main()
