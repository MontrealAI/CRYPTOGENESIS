"""Exercise the actual sponsored Frontier Job reservation, retained identities and archived native receipts."""
from argparse import ArgumentParser
from contextlib import closing
from pathlib import Path
from time import perf_counter_ns, process_time_ns

from cryptogenesis import application_storage as storage, evolution_archive, evolution_constitution
from cryptogenesis import evolution_registry as registry, evolution_transitions, ledger, sdk, state_pages, wallet
from cryptogenesis.codec import canonical, digest
from cryptogenesis.submission import transaction_id
from qualification.checkpoint_sync import state_head
from qualification.native_account_expansion import _source
from qualification.native_history import NativeHistory, seal_reader
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import batch_campaign, frontier_capture as capture, native, native_jobs, native_sdk, omega_campaign


PROFILE = "sovereign.sponsor-bound-job-capacity.v1"
MAX_TRIAL = 257
FIRST_PAGE = state_pages.JOB_PAGE_SIZE
JOB_BYTES = state_pages.RECORD_RESERVES["jobs"]
REWARDS = (2, 3, 5, 7)
PAID = (0, FIRST_PAGE)
FILES = ("qualification/sponsor_bound_capacity.py", "qualification/native_history.py", "qualification/unified_rules.py",
         "qualification/unified_network.py", "qualification/wallet_journey.py", "cryptogenesis/state_pages.py",
         "cryptogenesis/application_storage.py", "cryptogenesis/evolution_registry.py", "sovereign_compute/native_jobs.py",
         "sovereign_compute/frontier_capture.py", "sovereign_compute/native.py", "sovereign_compute/native_sdk.py")


def require(condition, why):
    if not condition:
        raise ValueError(why)


def pin(topic, value):
    return digest("sponsor-bound-capacity-" + topic + "-v1", value)


def schedule(count):
    require(type(count) is int and 33 <= count <= MAX_TRIAL, "select between 33 and 257 actually funded Jobs")
    yield "direct", None
    for index in range(FIRST_PAGE):
        yield "commission", index
    yield "mark", "page_full"
    yield "control", "page_full"
    for phase in ("submit", "review", "accept", "settle"):
        yield phase, 0
    yield "cancel", 1
    yield "archive", None
    yield "control", "retained_page"
    yield "control", "revised_duplicate"
    yield "control", "paid_again"
    yield "control", "refunded_again"
    yield "grow", (2, FIRST_PAGE + 1)
    yield "commission", FIRST_PAGE
    yield "mark", "byte_full"
    yield "control", "byte_full"
    yield "grow", ((count + FIRST_PAGE - 1) // FIRST_PAGE, count)
    for index in range(FIRST_PAGE + 1, count):
        yield "commission", index
    yield "mark", "cohort_funded"
    yield "control", "cohort_full"
    for phase in ("submit", "review", "accept", "settle"):
        yield phase, FIRST_PAGE
    for index in range(2, count):
        if index != FIRST_PAGE:
            yield "cancel", index
    yield "mark", "all_resolved"
    yield "control", "retained_bytes"
    yield "control", "renewal_paid_again"


def charter(chain_id, source, count):
    require(type(count) is int and 33 <= count <= MAX_TRIAL, "select a qualified cohort size")
    mandate = {"source": source, "chain_id": chain_id, "cohort": count,
               "purpose": "Verify the first funded sponsor-bound record at the selected cohort checkpoint.",
               "initial": "Prove the original Job is still open and fully funded at the first full page.",
               "renewal": "Prove the same Job is settled at the final fully occupied reservation.",
               "comparison": "Verify its portable native record proof against the direct, quorum-certified native row.",
               "limits": "Controlled valueless technical work by separately keyed roles under one administrator."}
    opportunity = capture.opportunity_id("native-capacity", "certified-job-lookup", pin("mandate", mandate))
    revision = capture.revision_id(opportunity, None, pin("revision", mandate))
    policy = {"schema": capture.POLICY, "classes": ["A", "B"], "criterion": pin("criterion", mandate),
              "baseline": pin("baseline", mandate["comparison"]), "method": pin("method", source),
              "trust": pin("trust", mandate["limits"]), "disputes": pin("disputes", "existing native Job arbiter"),
              "limits": {"evidence_bytes": 256 * 1024, "verification_cpu_ms": 60_000}}
    rights = {"schema": capture.RIGHTS, "mode": "public", "asset": None,
              "attribution": pin("attribution", "named ordinary worker"), "licence": pin("licence", "public verification"),
              "operations": pin("operations", "verify certified Job record"), "ownership": pin("ownership", "public result"),
              "revenue": pin("revenue", "only the sponsor's signed valueless test principal")}
    common = {"schema": capture.AGREEMENT, "route": capture.BOUND_ROUTE, "chain_id": chain_id, "source": source,
              "opportunity": opportunity, "revision": revision, "reward_class": "FC-I", "arbiter": "arbiter",
              "policy": capture.policy_id(policy), "rights": capture.rights_id(rights), "expires": 4 * count + 90}
    agreements = []
    for index in range(count + 1):  # Last entry is an ordinary, unfunded over-capacity request.
        number = index % len(REWARDS)
        a = {**common, "milestone": f"round-{index // len(REWARDS):04}", "amount": REWARDS[number],
             **{role: f"{role}-{number}" for role in ("sponsor", "worker", "reviewer")},
             "dependencies": [capture.entitlement_id(agreements[0])] if index == FIRST_PAGE else []}
        agreements.append(a)
    return {"mandate": mandate, "policy": policy, "rights": rights, "agreements": agreements}


def reservation(pages, jobs):
    return {"profile": storage.PROFILE, "pages": pages, "reserved_bytes": jobs * JOB_BYTES}


def grant(chain, source, charter_pin, growth):
    if growth is not None:
        pages, jobs = growth
        return storage.prepare(chain, pages=pages, reserved_bytes=jobs * JOB_BYTES, source=source,
                               dependencies=charter_pin, evidence=charter_pin)
    component = "consensus"
    previous = registry.active(chain._state, component)
    successor = registry.descriptor(evolution_transitions.CONSENSUS_V2, source, charter_pin,
                                   evolution_transitions.specification(component), charter_pin)
    return chain.transaction(registry.KIND, "governance", {"component": component,
        "previous": digest("evolution-capability-v1", previous), "successor": successor,
        "constitution": evolution_constitution.pin(), "height": chain.height + 1, "parent": chain.tip,
        "state_root": chain.state_commitment()}, valid_for=1)


def genesis_material(backend, source):
    crypto, seats, keys, genesis = batch_campaign.material(backend)
    omega_campaign.policies(genesis)
    genesis["native_compute"][native_jobs.BOUND_FIELD] = native_jobs.BOUND_PROFILE
    genesis["native_compute"]["storage"] = {"pages": 1, "reserved_bytes": (FIRST_PAGE + 1) * JOB_BYTES}
    installed = {**registry.BASE, storage.COMPONENT: storage.GENESIS}
    reviewers = {role: wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS) for role in installed}
    basis = pin("source", source)
    genesis[registry.FIELD] = {"constitution": evolution_constitution.pin(), "history": evolution_archive.PROFILE,
        "active": {name: registry.descriptor(implementation, source, basis, basis, basis)
                   for name, implementation in installed.items()},
        "reviewers": {name: ledger.make_policy(pair.values()) for name, pair in reviewers.items()}}
    return SealingFixture(StandardNativeLedger(genesis, crypto), seats, keys), reviewers


def joint_approval(chain, keys, reviewers, body):
    approvals = {seat: wallet.sign_message(chain.crypto, keys[seat], ledger.tx_message(body))
                 for seat in sorted(chain.genesis["governors"])[:chain.quorum]}
    domain = registry.authority(body["payload"]["component"])
    proof = wallet.sign_message(chain.crypto, reviewers[domain], ledger.proof_message(body))
    return ledger.envelope(body, approvals=approvals, proof=proof)


def seal_action(chain, keys, offer):
    actor = offer["actor"]
    body = chain.transaction("compute", actor, native_sdk.read_proposal(chain, actor, offer), valid_for=1)
    return ledger.envelope(body, wallet.sign_message(chain.crypto, keys[actor], ledger.tx_message(body)))


def occupancy(chain):
    compute = chain._state["compute"]
    jobs = compute["jobs"]
    count = len(jobs)
    return {"head": state_head(chain), "reservation": compute["storage"], "records": count,
            "outstanding": sum(row["status"] not in ("settled", "refunded") for row in jobs.values()),
            "occupied_job_pages": (count + FIRST_PAGE - 1) // FIRST_PAGE,
            "reserved_job_bytes": count * JOB_BYTES, "canonical_job_map_bytes": len(canonical(jobs)),
            "live_receipt_rows": len(compute["receipts"]), "custody": sdk.native_supply(chain)}


def opening(chain, terms, index, saved=None):
    a = terms["agreements"][index]
    original = capture.job_id(terms["agreements"][0])
    proof = native_sdk.record_proof(chain, "jobs", original) if saved is None else saved["proof"]
    started = process_time_ns()
    record = native_sdk.verify_record_proof(proof, chain.state_commitment(), "jobs", original)
    elapsed = process_time_ns() - started
    expected = ("open", terms["agreements"][0]["amount"]) if index == 0 else ("settled", 0)
    require(record == chain._state["compute"]["jobs"][original] and (record["status"], record["escrow"]) == expected
            and len(canonical(proof)) <= terms["policy"]["limits"]["evidence_bytes"]
            and elapsed <= terms["policy"]["limits"]["verification_cpu_ms"] * 1_000_000,
            "portable lookup does not meet the prospectively funded criterion")
    salt = capture.new_salt() if saved is None else saved["salt"]
    observation = {"head": state_head(chain), "job": original, "status": record["status"], "escrow": record["escrow"],
                   "proof_bytes": len(canonical(proof)), "cohort_records": len(chain._state["compute"]["jobs"])}
    evidence = {"schema": capture.EVIDENCE, "agreement": capture.agreement_id(a), "artifact": pin("proof", proof),
                "inputs": pin("inputs", terms["mandate"]), "outputs": pin("output", observation),
                "measurements": pin("measurement", observation), "costs": pin("cost", observation["proof_bytes"]),
                "adverse": pin("adverse", "full capacity requires governed growth"), "attribution": pin("worker", a["worker"]),
                "availability": pin("access", "public archived native seals and checkpoint"), "retention": None}
    verdict = {"schema": capture.VERDICT, "agreement": capture.agreement_id(a),
               "evidence": capture.evidence_id(a, evidence, salt), "policy": a["policy"], "reviewer": a["reviewer"],
               "review": pin("verdict", observation), "approve": True}
    opened = {"proof": proof, "salt": salt, "evidence": evidence, "verdict": verdict, "observation": observation}
    if saved is not None:
        require(opened == saved, "exported award evidence differs from independently replayed work")
    return opened, elapsed


def options(disclosures, phase, index):
    if phase not in ("submit", "review", "accept"):
        return {}
    d = disclosures[str(index)]
    return {"evidence": d["evidence"], "salt": d["salt"], **({"verdict": d["verdict"]} if phase != "submit" else {})}


def refused(chain, packet):
    head, supply = state_head(chain), sdk.native_supply(chain)
    try:
        chain.prepare_block([packet])
    except ValueError as error:
        require(state_head(chain) == head and sdk.native_supply(chain) == supply, "refusal changed native custody")
        return str(error)
    raise ValueError("negative qualification control was admitted")


def control_request(chain, agreements, label):
    last = len(agreements) - 1
    target = {"page_full": FIRST_PAGE, "retained_page": FIRST_PAGE, "byte_full": FIRST_PAGE + 1,
              "cohort_full": last, "retained_bytes": last, "revised_duplicate": 0, "paid_again": 0,
              "refunded_again": 1, "renewal_paid_again": FIRST_PAGE}[label]
    a = agreements[target]
    if label in ("paid_again", "refunded_again", "renewal_paid_again"):
        return native_sdk.proposal(chain, a["sponsor"], "job_refund" if label == "refunded_again" else "job_settle",
                                   {"job": capture.job_id(a)})
    if label == "revised_duplicate":
        a = {**a, "revision": capture.revision_id(a["opportunity"], a["revision"], pin("retry", 1))}
    return native_sdk.proposal(chain, a["sponsor"], "job_commission", capture._commission(a))


def prepare_certificates(history, terms, portfolio, indexes):
    packets = {}
    for i in indexes:
        a, stages = terms["agreements"][i], portfolio["transactions"][str(i)]
        if i in PAID:
            d = portfolio["disclosures"][str(i)]
            packets[str(i)] = capture.certificate(history, a, d["evidence"], d["salt"], d["verdict"], stages)
        else:
            refs = {"commission": stages["commission"], "resolution": stages["cancel"]}
            packets[str(i)] = capture.refund_certificate(history, state_head(history.ledger), a["source"], a, refs)
    return packets


def certify(directory, count, backend):
    source, tracked = _source(FILES)
    events = list(schedule(count))
    started = perf_counter_ns()
    fixture, reviewers = genesis_material(backend, source)
    directory.mkdir(mode=0o700)
    genesis = fixture.ledger.genesis
    wallet.write_json(directory / "genesis.json", genesis)
    terms = charter(fixture.ledger.chain_id, source, count)
    policy = pin("charter", terms["mandate"])
    portfolio = {"schema": PROFILE, "charter": terms["mandate"], "transactions": {}, "disclosures": {}, "controls": {}}
    marks = {}
    charged = []
    for phase, index in events:
        chain = fixture.ledger
        if phase == "mark":
            marks[index] = occupancy(chain)
            continue
        if phase == "archive":
            archived = state_head(chain)
            wallet.write_json(directory / "archive-head.json", archived)
            continue
        if phase == "control":
            signed = seal_action(chain, fixture.keys, control_request(chain, terms["agreements"], index))
            portfolio["controls"][index] = {"at": state_head(chain), "envelope": signed, "reason": refused(chain, signed)}
            continue
        if phase in ("direct", "grow"):
            signed = joint_approval(chain, fixture.keys, reviewers, grant(chain, source, policy, index))
        else:
            if phase == "submit":
                portfolio["disclosures"][str(index)], _ = opening(chain, terms, index)
            a = terms["agreements"][index]
            offer = capture.prepare(chain, a, phase, **options(portfolio["disclosures"], phase, index))
            signed = seal_action(chain, fixture.keys, offer)
        before = perf_counter_ns()
        fixture.include(signed)
        after = fixture.ledger
        wallet.write_json(directory / "seals" / f"{after.height:08d}.json", fixture.seals.pop())
        if phase not in ("direct", "grow"):
            tx = transaction_id(signed)
            receipt = after._state["compute"]["receipts"][tx]
            require(receipt["status"] == "committed" and receipt["fee"] == 3, "unexpected native receipt")
            portfolio["transactions"].setdefault(str(index), {})[phase] = {"height": after.height, "transaction": tx}
            charged.append({"phase": phase, "duration_ns": perf_counter_ns() - before})
    head = state_head(fixture.ledger)
    wallet.write_json(directory / "head.json", head)
    with closing(NativeHistory(genesis, head["chain_id"], seal_reader(directory / "seals"),
                               retain_blocks=False, backend=backend)) as history:
        history.advance(archived["height"], archived["block_id"])
        require(state_head(history.ledger) == archived, "historical prefix failed")
        portfolio["archived_certificates"] = prepare_certificates(history, terms, portfolio, (0, 1))
        history.advance(head["height"], head["block_id"], checkpoint=archived)
        require(state_head(history.ledger) == head, "terminal prefix failed")
        portfolio["terminal_certificates"] = prepare_certificates(history, terms, portfolio, (0, 1, FIRST_PAGE))
    wallet.write_json(directory / "portfolio.json", portfolio)
    result = {"schema": PROFILE, "source": source, "reviewed_files": tracked, "cohort": count, "head": head,
              "archived": archived, "marks": marks, "native_action_times": charged,
              "elapsed_ns": perf_counter_ns() - started}
    wallet.write_json(directory / "producer.json", result)
    return result


def signed_control(chain, a, label, retained):
    require(state_head(chain) == retained["at"], "refusal selected another native checkpoint")
    expected = control_request(chain, a, label)
    signed = retained["envelope"]
    body = chain.transaction("compute", expected["actor"], expected["payload"], valid_for=1)
    require(signed["body"] == body and refused(chain, signed) == retained["reason"],
            "retained refusal differs from the signed ordinary request")
    if label in ("paid_again", "refunded_again", "renewal_paid_again"):
        require("already resolved" in retained["reason"], "refused a different resolution")
    elif label == "revised_duplicate":
        require(retained["reason"] == "Job requires a new ID and distinct existing principals", "failed to reject the original funded slot")
    else:
        require("storage" in retained["reason"] or "section size" in retained["reason"],
                "another cause prevented the requested ordinary commission")
    return {"height": chain.height, "transaction": transaction_id(signed), "reason": retained["reason"]}


def examined_packets(history, terms, packets, indexes):
    require(set(packets) == {str(i) for i in indexes}, "wrong portable certificate roster")
    results = {}
    for i in indexes:
        a = terms["agreements"][i]
        packet = packets[str(i)]
        require(packet["agreement"] == a, "portable certificate belongs to another funded milestone")
        result = capture.verify(history, state_head(history.ledger), a["source"], packet,
                                policy=terms["policy"], rights=terms["rights"])
        require(result["status"] == ("settled" if i in PAID else "refunded")
                and result["accounting"]["principal"] == a["amount"], "certified principal differs")
        results[str(i)] = result
    return results


def verify(directory, head, archived, source, count, backend, *, ids_output=None):
    started = perf_counter_ns()
    genesis = wallet.read_json(directory / "genesis.json")
    require("financial_authority" not in genesis and "contribution_pool" not in genesis
            and genesis["native_compute"][native_jobs.BOUND_FIELD] == native_jobs.BOUND_PROFILE
            and genesis["native_compute"]["storage"] == {"pages": 1, "reserved_bytes": (FIRST_PAGE + 1) * JOB_BYTES},
            "select the enrolled sponsor-account fixture")
    expected_seals = {f"{i:08d}.json" for i in range(1, head["height"] + 1)}
    require({f.name for f in (directory / "seals").iterdir()} == expected_seals, "wrong signed history inventory")
    portfolio = wallet.read_json(directory / "portfolio.json")
    terms = charter(head["chain_id"], source, count)
    require(portfolio["schema"] == PROFILE and portfolio["charter"] == terms["mandate"], "wrong trusted charter or source")
    a = terms["agreements"]
    marks, controls, fees, costs, movements, receipts = {}, {}, {}, {}, {}, {}
    paid = refunded = funded = 0
    overall = int(sdk.native_supply(StandardNativeLedger(genesis, backend))["total"])
    with closing(NativeHistory(genesis, head["chain_id"], seal_reader(directory / "seals"),
                               retain_blocks=False, backend=backend)) as history:
        for phase, index in schedule(count):
            chain = history.ledger
            if phase == "mark":
                marks[index] = occupancy(chain)
                continue
            if phase == "archive":
                require(state_head(chain) == archived, "archived checkpoint differs from independently held pin")
                archived_receipts = examined_packets(history, terms, portfolio["archived_certificates"], (0, 1))
                continue
            if phase == "control":
                controls[index] = signed_control(chain, a, index, portfolio["controls"][index])
                continue
            next_height = chain.height + 1
            seal = history.read_seal(next_height)
            signed, = seal["native_block"]["body"]["transactions"]
            if phase in ("direct", "grow"):
                expected = grant(chain, source, pin("charter", terms["mandate"]), index)
            else:
                if phase == "submit":
                    _, costs[str(index)] = opening(chain, terms, index, portfolio["disclosures"][str(index)])
                offer = capture.prepare(chain, a[index], phase, **options(portfolio["disclosures"], phase, index))
                expected = chain.transaction("compute", offer["actor"], offer["payload"], valid_for=1)
            require(signed["body"] == expected, "certified native intent differs from the referenced plan")
            history.advance(next_height, ledger.block_id(seal["native_block"]["body"]))
            after = history.ledger
            if phase in ("direct", "grow"):
                require(sdk.native_supply(after) == sdk.native_supply(chain), "governance changed funded native custody")
                continue
            tx = transaction_id(signed)
            row = after._state["compute"]["receipts"][tx]
            require(row["status"] == "committed" and row["fee"] == expected["payload"]["fee"] == 3
                    and portfolio["transactions"][str(index)][phase] == {"height": after.height, "transaction": tx},
                    "wrong native phase, fee or confirmation")
            receipts.setdefault(str(index), []).append(phase)
            actor, amount = expected["actor"], a[index]["amount"]
            credits = {actor: -row["fee"], "collector": row["fee"]}
            fees[actor] = fees.get(actor, 0) + row["fee"]
            sponsor = a[index]["sponsor"]
            per_sponsor = movements.setdefault(sponsor, {"funded": 0, "paid_worker": 0, "returned": 0})
            if phase == "commission":
                funded += amount
                per_sponsor["funded"] += amount
                credits[sponsor] = credits.get(sponsor, 0) - amount
            elif phase == "settle":
                paid += amount
                per_sponsor["paid_worker"] += amount
                who = a[index]["worker"]
                credits[who] = credits.get(who, 0) + amount
            elif phase == "cancel":
                refunded += amount
                per_sponsor["returned"] += amount
                credits[sponsor] = credits.get(sponsor, 0) + amount
            for who, prior in chain._state["accounts"].items():
                actual = after._state["accounts"][who]
                require(actual["balance"] == prior["balance"] + credits.get(who, 0)
                        and actual["nonce"] == prior["nonce"] + int(who == actor), "account nonce or principal diverged")
            supply = sdk.native_supply(after)
            require(int(supply["total"]) == overall and int(supply["job_escrow"]) == funded-paid-refunded
                    and supply["contracts"] == "0", "signed fee, principal or storage custody fails to reconcile")
        require(state_head(history.ledger) == head and len(history.blocks) == head["height"],
                "complete native history failed to reproduce the selected terminal checkpoint")
        final = examined_packets(history, terms, portfolio["terminal_certificates"], (0, 1, FIRST_PAGE))
        cache = history.ledger._state["compute"]["receipts"]
        older = {key: portfolio["transactions"][str(i)][phase]["transaction"] not in cache
                 for key, i, phase in (("early_commission", 0, "commission"), ("early_payment", 0, "settle"),
                                       ("early_refund", 1, "cancel"))}
        require(all(older.values()) and len(cache) == native.MAX_RECEIPTS, "early receipts did not leave the live window")
        require(set(portfolio["transactions"]) == set(receipts) and all(set(v) == set(portfolio["transactions"][k])
                for k, v in receipts.items()), "unexpected transaction references in the exported portfolio")
        require(set(controls) == set(portfolio["controls"]) and set(portfolio["disclosures"]) == {str(i) for i in PAID},
                "incorrect refusal or disclosure inventory")
    for name, rows, open_rows in (("page_full", FIRST_PAGE, FIRST_PAGE), ("byte_full", FIRST_PAGE + 1, FIRST_PAGE-1),
                                  ("cohort_funded", count, count-2), ("all_resolved", count, 0)):
        require((marks[name]["records"], marks[name]["outstanding"]) == (rows, open_rows), "wrong actual capacity boundary")
    require(funded == paid + refunded and paid == sum(a[i]["amount"] for i in PAID)
            and a[FIRST_PAGE]["dependencies"] == [capture.entitlement_id(a[0])]
            and capture.job_id(a[0]) != capture.job_id(a[FIRST_PAGE]), "renewal or terminal funding diverged")
    if ids_output is not None:
        ids = []
        for i, agreement in enumerate(a[:count]):
            stages = portfolio["transactions"][str(i)]
            ids.append({"position": i, "native_job": capture.job_id(agreement),
                        "entitlement": capture.entitlement_id(agreement), "specification": capture.agreement_id(agreement),
                        "sponsor": agreement["sponsor"], "worker": agreement["worker"], "milestone": agreement["milestone"],
                        "funded": agreement["amount"], "paid": agreement["amount"] if i in PAID else 0,
                        "returned": 0 if i in PAID else agreement["amount"], "dependencies": agreement["dependencies"],
                        "signed_transactions": stages})
        wallet.write_json(ids_output, {"schema": PROFILE, "source": source, "head": head, "jobs": ids})
    return {"schema": PROFILE, "source": source, "cohort": count, "head": head, "archived": archived, "marks": marks,
            "funded": funded, "paid": paid, "refunded": refunded, "native_fees": sum(fees.values()), "fees_by_payer": fees,
            "sponsors": movements, "archive_certificates": archived_receipts, "terminal_certificates": final,
            "old_receipts_absent_from_live_window": older, "proof_verification_cpu_ns": costs, "controls": controls,
            "canonical_record_reservation_bytes": JOB_BYTES, "protocol_receipt_window": native.MAX_RECEIPTS,
            "scope": "Fresh local valueless fixture with four ordinary sponsors and one administrator.",
            "elapsed_ns": perf_counter_ns()-started}


def main():
    ap = ArgumentParser(description=__doc__)
    ap.add_argument("action", choices=("certify", "verify"))
    ap.add_argument("directory", type=Path)
    ap.add_argument("--jobs", type=int, default=MAX_TRIAL)
    ap.add_argument("--head", type=Path)
    ap.add_argument("--archive-head", type=Path)
    ap.add_argument("--source")
    ap.add_argument("--ids-output", type=Path, help="write all verified sponsor, entitlement, Job and transaction identifiers")
    ap.add_argument("--libcrypto", type=Path, required=True)
    args = ap.parse_args()
    backend = StandardCrypto(memory_library=str(args.libcrypto))
    if args.action == "certify":
        if args.ids_output is not None:
            ap.error("--ids-output belongs to the cold verifier")
        result = certify(args.directory, args.jobs, backend)
        print(canonical({key: result[key] for key in ("source", "cohort", "head", "archived", "elapsed_ns")}).decode())
    else:
        if not (args.head and args.archive_head and args.source):
            ap.error("verification requires independently selected --head, --archive-head and --source")
        result = verify(args.directory, wallet.read_json(args.head), wallet.read_json(args.archive_head),
                        args.source, args.jobs, backend, ids_output=args.ids_output)
        print(canonical(result).decode())


if __name__ == "__main__":
    main()
