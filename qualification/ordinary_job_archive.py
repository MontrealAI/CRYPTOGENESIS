"""Certify and cold-replay an opt-in, finite reservation for terminal ordinary Jobs."""
from argparse import ArgumentParser
from contextlib import closing
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from subprocess import check_call, check_output
import sqlite3
from time import time

from cryptogenesis import history, history_renewal, ledger, public_explorer, sdk, state_pages, wallet
from cryptogenesis.codec import canonical, digest, loads
from cryptogenesis.submission import transaction_id
from qualification.checkpoint_sync import page_name, publish, restore_ledger, state_head
from qualification.native_history import seal_reader
from qualification.sponsor_bound_capacity import refused, seal_action
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import batch_campaign, native_jobs, native_sdk, omega_assets, omega_campaign, omega_commerce, proof_bundle
from sovereign_compute import ordinary_job_archive as archive

SCHEMA = "sovereign.ordinary-job-archive-qualification.v1"
STORAGE = {"pages": 3, "reserved_bytes": 6096}
ORDER = ("fund_paid", "fund_returned", "submit", "review", "accept", "pay", "cancel",
         "retire_paid", "retire_returned", "fund_reused", "fund_equal_slot", "cancel_reused", "cancel_equal_slot")
BEFORE = 7
AT_ARCHIVE = 9
RECOVERY = 11
CONTROLS = {2: ("no_third_open", "cannot_retire_live"),
            BEFORE: ("no_third_terminal", "wrong_sponsor", "wrong_commitment"),
            8: ("same_retirement", "already_paid", "protected_duplicate", "legacy_duplicate"),
            AT_ARCHIVE: ("repeat_return", "second_retirement", "missing_job", "cross_job_commitment"),
            RECOVERY: ("third_live_would_exceed", "equal_slot_other_owner_occupied")}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def negative(operation):
    try:
        operation()
    except (ValueError, FileNotFoundError) as err:
        return str(err)
    raise ValueError("adverse control unexpectedly passed")


def job(sponsor, slot, index, amount):
    slot = sha256(canonical(["ordinary-job-archive-opportunity-v1", slot])).hexdigest()
    return {"job": native_jobs.bound_id(sponsor, slot), "capture_slot": slot, "worker": f"worker-{index}",
            "reviewer": f"reviewer-{index}", "arbiter": "arbiter", "amount": amount, "expires": 80,
            "spec": digest("ordinary-job-archive-spec-v1", [slot, amount])}


def terms():
    return (job("sponsor-0", 0, 0, 17), job("sponsor-1", 1, 1, 5),
            job("sponsor-0", 2, 2, 7), job("sponsor-1", 0, 3, 11))


def request(chain, name):
    paid, returned, new, equal = terms()
    identities = [x["job"] for x in terms()]
    sponsors = ["sponsor-0", "sponsor-1", "sponsor-0", "sponsor-1"]
    def retirement(index, actor=None, claimed=None):
        identity = identities[index]
        record = archive.lookup(chain._state["compute"], identity)
        commitment = digest("ordinary-terminal-job-v1", [identity, record])
        return actor or sponsors[index], archive.ACTION, {"job": identity, "terminal_commitment": claimed or commitment}
    fund = {"fund_paid": 0, "fund_returned": 1, "fund_reused": 2, "fund_equal_slot": 3,
            "no_third_open": 2, "no_third_terminal": 2, "protected_duplicate": 0, "equal_slot_other_owner_occupied": 3}
    if name in fund:
        index = fund[name]
        return sponsors[index], "job_commission", terms()[index]
    if name == "third_live_would_exceed":
        return sponsors[0], "job_commission", job(sponsors[0], 4, 2, 2)
    if name == "legacy_duplicate":
        inputs = dict(paid)
        inputs["job"] = inputs.pop("capture_slot")
        return sponsors[0], "job_commission", inputs
    if name in ("retire_paid", "cannot_retire_live", "same_retirement"):
        return retirement(0)
    if name in ("retire_returned", "second_retirement"):
        return retirement(1)
    if name == "wrong_sponsor":
        return retirement(0, actor=sponsors[1])
    if name == "wrong_commitment":
        return retirement(0, claimed=digest("wrong-terminal", 0))
    if name == "cross_job_commitment":
        return retirement(0, claimed=retirement(1)[2]["terminal_commitment"])
    if name == "missing_job":
        actor, action, data = retirement(0)
        return actor, action, {**data, "job": new["job"]}
    evidence = digest("ordinary-job-archive-delivery-v1", paid["spec"])
    verdict = digest("ordinary-job-archive-judgment-v1", evidence)
    work = {"job": paid["job"], "spec": paid["spec"], "evidence": evidence}
    return {"submit": (paid["worker"], "job_submit", work),
            "review": (paid["reviewer"], "job_review", {**work, "verdict": verdict, "approve": True}),
            "accept": (sponsors[0], "job_accept", {**work, "verdict": verdict}),
            "pay": (paid["worker"], "job_settle", {"job": paid["job"]}),
            "already_paid": (paid["worker"], "job_settle", {"job": paid["job"]}),
            "cancel": (returned["worker"], "job_cancel", {"job": returned["job"]}),
            "repeat_return": (sponsors[1], "job_refund", {"job": returned["job"]}),
            "cancel_reused": (new["worker"], "job_cancel", {"job": new["job"]}),
            "cancel_equal_slot": (equal["worker"], "job_cancel", {"job": equal["job"]})}[name]


def proposal(chain, name):
    actor, action, data = request(chain, name)
    return native_sdk.proposal(chain, actor, action, data)


def occupancy(chain):
    compute = chain._state["compute"]
    rows = compute.get(archive.SECTION, {})
    active = len(compute["jobs"])
    pages = [list(chunk) for chunk in state_pages.batches(rows)]
    terminal_bytes = sum(len(canonical(page)) for page in pages)
    reserved = active * state_pages.RECORD_RESERVES["jobs"] + terminal_bytes
    require(terminal_bytes == compute.get(archive.BYTES, 0) + len(pages), "terminal byte meter differs from pages")
    return {"active": active, "retired": len(rows), "occupied_pages": (active + 15) // 16 + len(pages),
            "reserved_bytes": reserved, "terminal_page_bytes": terminal_bytes,
            "escrow": int(sdk.native_supply(chain)["job_escrow"])}


def require_producer_source(source):
    root = Path(__file__).resolve().parents[1]
    actual = check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    require(source == actual, "the declared producer revision differs from its checkout")
    check_call(["git", "-C", str(root), "diff", "--quiet", "HEAD", "--", "cryptogenesis", "sovereign_compute", "qualification"])


def certify(directory, pinfile, source, backend):
    require_producer_source(source)
    directory.mkdir(mode=0o700)
    crypto, seats, keys, genesis = batch_campaign.material(backend)
    omega_campaign.policies(genesis)
    genesis["native_compute"].update({native_jobs.BOUND_FIELD: native_jobs.BOUND_PROFILE, "storage": STORAGE.copy()})
    pins = {"schema": SCHEMA, "source": source, "profiles": {}}
    for profile in ("retained", "terminal"):
        folder = directory / profile
        folder.mkdir()
        if profile == "terminal":
            genesis = deepcopy(genesis)
            genesis["native_compute"][archive.FIELD] = archive.PROFILE
        wallet.write_json(folder / "genesis.json", genesis)
        fixture = SealingFixture(StandardNativeLedger(genesis, crypto), seats, keys)
        marks, denials = {}, {}
        steps = ORDER if profile == "terminal" else ORDER[:BEFORE]
        for height, action in enumerate(steps, 1):
            chain = fixture.ledger
            packet = seal_action(chain, keys, proposal(chain, action))
            fixture.include(packet)
            chain = fixture.ledger
            receipt = chain._state["compute"]["receipts"][transaction_id(packet)]
            require(receipt["status"] == "committed" and receipt["fee"] == 3, "native action did not commit for three units")
            wallet.write_json(folder / "seals" / f"{height:08d}.json", fixture.seals.pop())
            if height in (2, BEFORE, 8, AT_ARCHIVE, RECOVERY, len(ORDER)):
                marks[str(height)] = state_head(chain)
            for label in CONTROLS.get(height, ()):
                if profile == "retained" and label not in ("no_third_open", "no_third_terminal"):
                    continue
                packet = seal_action(chain, keys, proposal(chain, label))
                denials[label] = {"height": height, "envelope": packet, "reason": refused(chain, packet)}
            if profile == "terminal" and height == RECOVERY:
                policy, signers = history_renewal._fixture_policy(chain.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, crypto)
                pin = history.policy_digest(policy)
                issued = int(time())
                statement = {**state_head(chain), "schema": history.STATEMENT, "policy_digest": pin,
                             "policy_version": 1, "issued_at": issued, "valid_until": issued + 600}
                bundle = history.assemble([history._sign(name, material, statement, policy, crypto)
                                           for name, material in list(signers.items())[:policy["witness_threshold"]]])
                publish(chain, folder / "checkpoint")
                wallet.write_json(folder / "witness-policy.json", policy)
                wallet.write_json(folder / "witness-checkpoint.json", bundle)
                pins["witness"] = {"policy": pin, "at_unix": issued, "height": height}
        pins["profiles"][profile] = marks
        wallet.write_json(folder / "controls.json", denials)
    pins["asset"] = {}
    asset_lane(directory / "asset", genesis, backend, pins["asset"], keys, seats)
    wallet.write_json(pinfile, pins)
    return pins


def check_controls(chain, profile, saved):
    names = CONTROLS.get(chain.height, ())
    if profile == "retained":
        names = [n for n in names if n in ("no_third_open", "no_third_terminal")]
    reasons = {}
    for name in names:
        record = saved[name]
        packet = record["envelope"]
        expected = proposal(chain, name)
        actor = expected["actor"]
        body = chain.transaction("compute", actor, native_sdk.read_proposal(chain, actor, expected), valid_for=1)
        require(record["height"] == chain.height and packet["body"] == body, "stored refusal substituted the signed request")
        reasons[name] = refused(chain, packet)
        require(reasons[name] == record["reason"], "adverse result differs from original")
    return reasons


def proofs(chain, old_records):
    result = {}
    for claim in terms()[:2]:
        key = claim["job"]
        packet = native_sdk.record_proof(chain, "jobs", key)
        checked = native_sdk.verify_record_proof(packet, chain.state_commitment(), "jobs", key)
        require(old_records[key] == checked == native_sdk.inspect_application(chain, "jobs", key)["record"],
                "the logical Job or SDK changed after retirement")
        result[key] = packet
    selection = [["jobs", key] for key in sorted(old_records)]
    packet = proof_bundle.create(chain, selection)
    combined = proof_bundle.verify(packet, chain.state_commitment(), selection)
    require({entry["record"]: entry["value"] for entry in combined} == old_records,
            "compact multi-record proof differs from current or archived Job memberships")
    return result


def check_snapshot(chain, directory, pin, proofs_at_recovery, old_root, backend):
    policy = wallet.read_json(directory / "witness-policy.json")
    bundle = wallet.read_json(directory / "witness-checkpoint.json")
    package = wallet.read_json(directory / "checkpoint/manifest.json")
    def get_page(key):
        return wallet.read_json(directory / "checkpoint/pages" / page_name(key))
    def recover(evidence=bundle, manifest=package, fetch=get_page):
        recovered, _ = restore_ledger(chain.genesis, chain.chain_id, policy, pin["policy"], evidence, manifest, fetch,
                                      at_unix=pin["at_unix"], minimum_height=pin["height"], backend=backend)
        return recovered
    recovered = recover()
    require(state_head(recovered) == state_head(chain) and sdk.native_supply(recovered) == sdk.native_supply(chain),
            "independently pinned witness restore changed the head or custody")
    selected, other = [x["job"] for x in terms()[:2]]
    proof = proofs_at_recovery[selected]
    page_hash = proof["manifest"]["pages"][proof["position"]]
    def absent(key):
        if key == page_hash:
            raise FileNotFoundError("required authenticated terminal page missing")
        return get_page(key)
    def changed(key):
        return [] if key == page_hash else get_page(key)
    altered = deepcopy(proof)
    altered["page"][0][1]["amount"] += 1
    claimed = deepcopy(package)
    claimed["index"][archive.BYTES] += 1
    invalid = deepcopy(bundle)
    invalid["approvals"] = {}
    root = chain.state_commitment()
    denials = {"missing_page": negative(lambda: recover(fetch=absent)),
        "changed_page": negative(lambda: recover(fetch=changed)),
        "wrong_meter": negative(lambda: recover(manifest=claimed)),
        "unwitnessed_checkpoint": negative(lambda: recover(evidence=invalid)),
        "relabelled_identity": negative(lambda: native_sdk.verify_record_proof(proof, root, "jobs", other)),
        "stale_trusted_root": negative(lambda: native_sdk.verify_record_proof(proof, old_root, "jobs", selected)),
        "modified_job": negative(lambda: native_sdk.verify_record_proof(altered, root, "jobs", selected))}
    require(all(denials.values()), "missing adverse result")
    return recovered, denials


def conventional(records, packets, root):
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE jobs (id TEXT PRIMARY KEY, body BLOB NOT NULL) WITHOUT ROWID")
        db.executemany("INSERT INTO jobs VALUES (?,?)", [(k, canonical(v)) for k, v in records.items()])
        plan = [r[-1] for r in db.execute("EXPLAIN QUERY PLAN SELECT body FROM jobs WHERE id=?", (next(iter(records)),))]
        for key, body in db.execute("SELECT id,body FROM jobs"):
            require(loads(body) == native_sdk.verify_record_proof(packets[key], root, "jobs", key),
                    "conventional operator index disagrees with independent native membership")
        key = next(iter(records))
        changed = {**records[key], "amount": records[key]["amount"] + 1}
        db.execute("UPDATE jobs SET body=? WHERE id=?", (canonical(changed), key))
        candidate = loads(db.execute("SELECT body FROM jobs WHERE id=?", (key,)).fetchone()[0])
        require(candidate != native_sdk.verify_record_proof(packets[key], root, "jobs", key),
                "substituted SQLite value agreed with the certified Job")
        return {"rows": len(records), "query_plan": plan, "original_rows_matched": True, "substitution_detected": True}


def asset_lane(folder, genesis, backend, pins, keys=None, seats=None):
    from sovereign_compute import job_workspace

    writing = keys is not None
    if writing:
        folder.mkdir()
        genesis = deepcopy(genesis)
        genesis["native_compute"].update({"storage": {"pages": 4, "reserved_bytes": 170000},
                                         "omega_commerce": omega_commerce.PROFILE})
        wallet.write_json(folder / "genesis.json", genesis)
    else:
        genesis = wallet.read_json(folder / "genesis.json")
    chain = StandardNativeLedger(genesis, backend)
    if writing:
        fixture = SealingFixture(chain, seats, keys)
    paid = terms()[0]
    description = {"schema": omega_assets.SCHEMA, "type": "instrument", "version": "v1",
        "implementation": digest("terminal-rights-code-v1", 1), "rights": digest("terminal-rights-terms-v1", 1),
        "qualification": {"job": paid["job"], "spec": paid["spec"],
                          "evidence": digest("ordinary-job-archive-delivery-v1", paid["spec"])}}
    accepted = []
    for height, phase in enumerate(("fund_paid", "submit", "review", "accept", "pay", "register",
                                    "retire_paid", "invalidate"), 1):
        if phase == "register":
            offer = omega_assets.prepare(chain, "sponsor-0", "register", 1, {"description": description})["proposal"]
        elif phase == "invalidate":
            values = {"description": description, "reason": digest("terminal-rights-reviewed-v1", 1)}
            offer = omega_assets.prepare(chain, "reviewer-0", "invalidate-qualification", 1, values)["proposal"]
        else:
            offer = proposal(chain, phase)
        body = chain.transaction("compute", offer["actor"], offer["payload"], valid_for=1)
        if writing:
            packet = seal_action(chain, keys, offer)
            fixture.include(packet)
            chain = fixture.ledger
            seal = fixture.seals.pop()
            wallet.write_json(folder / "seals" / f"{height:08d}.json", seal)
        else:
            seal = seal_reader(folder / "seals")(height)
            chain = verify_certified(chain, seal)
        event = seal["native_block"]["body"]["transactions"]
        require(len(event) == 1 and event[0]["body"] == body and
                chain._state["compute"]["receipts"][transaction_id(event[0])]["status"] == "committed",
                "Asset dependency regression mixed a different signed transition")
        if phase in ("register", "retire_paid", "invalidate"):
            target = state_head(chain)
            if writing:
                pins[phase] = target
            require(pins[phase] == target, "Asset history differs from the separately held state")
            evidence = omega_assets.prove(chain, 1, description)
            asset_pin = {"chain_id": chain.chain_id, "height": height, "tip": chain.tip, "root": chain.state_commitment()}
            verified = omega_assets.verify(evidence, genesis=genesis, pins=asset_pin)
            accepted.append(verified["qualification"])
            workspace = job_workspace._jobs(chain, paid["worker"])
            require(workspace[paid["job"]]["status"] == "settled" and
                    not job_workspace.available(workspace, paid["job"], paid["worker"], height + 1),
                    "wallet lost the participant's archived, resolved Job")
            require(["jobs", paid["job"]] in evidence["selection"], "Asset dropped its original qualification")
    require(accepted[:2] == ["exact-settled-job"] * 2 and "invalidat" in accepted[-1],
            "terminal compaction disconnected outstanding Asset qualification authority")
    return {"head": state_head(chain), "asset_qualification": accepted, "certified_reviewer": paid["reviewer"],
            "original_qualified_job": paid["job"], "supply": sdk.native_supply(chain)}



def verify(directory, pins, source, backend):
    require(pins["schema"] == SCHEMA and pins["source"] == source, "different source or qualification")
    report = {"schema": SCHEMA, "source": source, "reservation": STORAGE, "profiles": {}}
    base_genesis = None
    for profile in ("retained", "terminal"):
        folder = directory / profile
        genesis = wallet.read_json(folder / "genesis.json")
        if profile == "retained":
            base_genesis = deepcopy(genesis)
        else:
            expected = deepcopy(base_genesis)
            expected["native_compute"][archive.FIELD] = archive.PROFILE
            require(genesis == expected, "genesis comparison changed more than the selected protocol option")
        marks = pins["profiles"][profile]
        saved = wallet.read_json(folder / "controls.json")
        reader = seal_reader(folder / "seals")
        chain = StandardNativeLedger(genesis, backend)
        expected_balances = {who: acct["balance"] for who, acct in genesis["accounts"].items()}
        states, controls, historical, restored = {}, {}, {}, None
        totals = {"funded": 0, "paid": 0, "refunded": 0, "fees": 0}
        plan = ORDER if profile == "terminal" else ORDER[:BEFORE]
        for height, label in enumerate(plan, 1):
            claim = proposal(chain, label)
            actor, action, data = request(chain, label)
            body = chain.transaction("compute", actor, claim["payload"], valid_for=1)
            seal = reader(height)
            entries = seal["native_block"]["body"]["transactions"]
            require(len(entries) == 1 and entries[0]["body"] == body, "wrong certified actor, input or action")
            if action == "job_commission":
                expected_balances[actor] -= data["amount"]
                totals["funded"] += data["amount"]
            if action in ("job_settle", "job_cancel"):
                row = archive.lookup(chain._state["compute"], data["job"])
                disposition = "paid" if action == "job_settle" else "refunded"
                payee = row["worker"] if disposition == "paid" else row["sponsor"]
                expected_balances[payee] += row["amount"]
                totals[disposition] += row["amount"]
            expected_balances[actor] -= 3
            expected_balances["collector"] += 3
            totals["fees"] += 3
            chain = verify_certified(chain, seal)
            if restored is not None:
                restored = verify_certified(restored, seal)
                require(state_head(restored) == state_head(chain), "restored and genesis readers differ")
            actual = chain._state["compute"]["receipts"][transaction_id(entries[0])]
            require(actual["status"] == "committed" and actual["fee"] == 3, "unexpected native fee or execution")
            require(all(chain._state["accounts"][who]["balance"] == value for who, value in expected_balances.items()),
                    "native account balance differs from the independent cash-flow ledger")
            snapshot = occupancy(chain)
            require(chain._state["compute"]["storage"] == STORAGE and
                    totals["funded"] == totals["paid"] + totals["refunded"] + snapshot["escrow"],
                    "storage or custody differs from the independently counted principal")
            if str(height) in marks:
                require(state_head(chain) == marks[str(height)], "certified head differs from the held checkpoint")
                states[str(height)] = snapshot
            controls.update(check_controls(chain, profile, saved))
            if height == BEFORE:
                historical = {p["job"]: deepcopy(chain._state["compute"]["jobs"][p["job"]]) for p in terms()[:2]}
                expected_status = [("settled", "accepted", 17), ("refunded", "worker-cancelled", 5)]
                require([(r["status"], r["reason"], r["amount"]) for r in historical.values()] == expected_status,
                        "historical opening differs from signed disposition")
                historic = proofs(chain, historical)
                require(all(p["section"] == "jobs" for p in historic.values()), "wrong historical section")
            if profile == "terminal" and height in (AT_ARCHIVE, RECOVERY, len(plan)):
                packets = proofs(chain, historical)
                require(all(p["section"] == archive.SECTION for p in packets.values()), "wrong current terminal section")
                require(not (historical.keys() & chain._state["compute"]["jobs"].keys()), "retired Job remains active")
                public = public_explorer._application(chain._state, height, chain.compute_config())
                require(historical.keys() <= {j["id"] for j in public["jobs"]}, "the public reader lost historical Jobs")
            if profile == "terminal" and height == RECOVERY:
                restored, negatives = check_snapshot(chain, folder, pins["witness"], packets,
                                                     marks[str(BEFORE)]["state_root"], backend)
                report["checkpoint_controls"] = negatives
                report["conventional_sqlite"] = conventional(historical, packets, chain.state_commitment())
        require(set(saved) == set(controls) and states[str(len(plan))]["escrow"] == 0, "unverified controls or terminal liability")
        for label in ("no_third_open", "no_third_terminal"):
            require("storage reservation" in controls[label], "a cause other than the signed budget refused funding")
        if profile == "retained":
            controls["unenrolled_retirement"] = negative(lambda: proposal(chain, "retire_paid"))
        else:
            require(totals == {"funded": 40, "paid": 17, "refunded": 23, "fees": 39}, "wrong terminal economics")
            require(states["7"]["reserved_bytes"] > states["8"]["reserved_bytes"] > states["9"]["reserved_bytes"]
                    and states["11"]["active"] == states["11"]["retired"] == 2 and states["11"]["escrow"] == 18,
                    "both retired rows did not fund real reuse under the fixed limit")
            require(restored is not None and state_head(restored) == state_head(chain), "terminal keyless replay failed")
            require("already resolved" in controls["already_paid"] and "already resolved" in controls["repeat_return"]
                    and "protected entitlement" in controls["legacy_duplicate"], "wrong cause for an exclusivity check")
        report["profiles"][profile] = {"certified_blocks": len(plan), "genesis": chain.chain_id, "head": state_head(chain),
            "states": states, "controls": controls, "accounting": totals, "supply": sdk.native_supply(chain),
            "terminal_records": {k: {"record": v, "commitment": digest("ordinary-terminal-job-v1", [k, v])}
                                 for k, v in historical.items()}}
    report["dependent_asset"] = asset_lane(directory / "asset", None, backend, pins["asset"])
    report["scope"] = "Two common-admin valueless chains; no external custody, commercial demand or production activation."
    return report


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("certify", "verify"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--pins", required=True, type=Path)
    parser.add_argument("--source", required=True)
    parser.add_argument("--libcrypto", required=True)
    args = parser.parse_args()
    backend = StandardCrypto(memory_library=args.libcrypto)
    if args.action == "certify":
        result = certify(args.directory, args.pins, args.source, backend)
    else:
        result = verify(args.directory, wallet.read_json(args.pins), args.source, backend)
    print(canonical(result).decode())


if __name__ == "__main__":
    main()
