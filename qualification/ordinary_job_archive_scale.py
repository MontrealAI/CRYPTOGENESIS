"""Replay the measured 257/258 ordinary Job boundary using the initial signed reservation."""
from argparse import ArgumentParser
from copy import deepcopy
from pathlib import Path

from cryptogenesis import sdk, wallet
from cryptogenesis.codec import canonical, digest
from cryptogenesis.submission import transaction_id
from qualification.checkpoint_sync import state_head
from qualification.native_history import seal_reader
from qualification.ordinary_job_archive import job, occupancy, require, require_producer_source
from qualification.sponsor_bound_capacity import genesis_material, grant, joint_approval, refused, seal_action
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import native_sdk, ordinary_job_archive as archive

STORAGE = {"pages": 17, "reserved_bytes": 526336}
PROFILE = "sovereign.ordinary-job-retirement-scale.v1"


def sponsor(i):
    return f"sponsor-{i % 4}"


def claim(i):
    amount = 17 if i == 0 else 5 if i == 1 else 7 if i == 257 else 1
    return {**job(sponsor(i), i, i % 4, amount), "expires": 2000}


def actions():
    yield "direct", 0
    for i in range(257):
        yield "fund", i
    for step in ("submit", "review", "accept", "pay"):
        yield step, 0
    yield "cancel", 1
    yield "retire", 0
    yield "retire", 1
    yield "fund", 257
    for i in range(2, 258):
        yield "cancel", i


def transaction(chain, phase, index):
    terms = claim(index)
    identity = terms["job"]
    if phase == "fund":
        return sponsor(index), "job_commission", terms
    actor, action, fields = terms["worker"], "job_cancel", {"job": identity}
    if phase in ("submit", "review", "accept"):
        evidence = digest("ordinary-job-archive-scale-delivery", terms["spec"])
        verdict = digest("ordinary-job-archive-scale-verdict", evidence)
        fields.update(spec=terms["spec"], evidence=evidence)
        if phase == "submit":
            action = "job_submit"
        elif phase == "review":
            actor, action = terms["reviewer"], "job_review"
            fields.update(verdict=verdict, approve=True)
        else:
            actor, action = sponsor(index), "job_accept"
            fields.update(verdict=verdict)
    elif phase == "pay":
        action = "job_settle"
    elif phase == "retire":
        actor, action = sponsor(index), archive.ACTION
        row = archive.lookup(chain._state["compute"], identity)
        fields.update(terminal_commitment=digest("ordinary-terminal-job-v1", [identity, row]))
    return actor, action, fields


def run(directory, pinfile, source, backend, certify=False):
    # One real writer produces the historical packet. A fresh process supplies only public trust pins to replay it.
    if certify:
        require_producer_source(source)
        directory.mkdir(mode=0o700)
        initial, reviewers = genesis_material(backend, source)
        genesis = deepcopy(initial.ledger.genesis)
        genesis["native_compute"].update({"storage": STORAGE.copy(), archive.FIELD: archive.PROFILE})
        fixture = SealingFixture(StandardNativeLedger(genesis, backend), initial.roles, initial.keys)
        chain = fixture.ledger
        wallet.write_json(directory / "genesis.json", genesis)
        controls, pins = {}, {"source": source, "profile": PROFILE, "marks": {}}
    else:
        pins = wallet.read_json(pinfile)
        require(pins["profile"] == PROFILE and pins["source"] == source, "different scale source or profile")
        genesis = wallet.read_json(directory / "genesis.json")
        chain = StandardNativeLedger(genesis, backend)
        controls = wallet.read_json(directory / "controls.json")
    reader = seal_reader(directory / "seals")
    marks, results = {}, {}
    funded = paid = refunded = fees = 0
    held_records = {}
    totals_by_sponsor = {}
    balances = {name: account["balance"] for name, account in genesis["accounts"].items()}
    require(chain.compute_config()["storage"] == STORAGE and archive.enabled(chain.compute_config()), "wrong signed storage")
    for height, (phase, index) in enumerate(actions(), 1):
        if phase == "direct":
            body = grant(chain, source, digest("retirement-scale-frozen-criterion-v1", source), None)
            if certify:
                packet = joint_approval(chain, fixture.keys, reviewers, body)
        else:
            actor, action, fields = transaction(chain, phase, index)
            offer = native_sdk.proposal(chain, actor, action, fields)
            body = chain.transaction("compute", actor, offer["payload"], valid_for=1)
            if certify:
                packet = seal_action(chain, fixture.keys, offer)
            if phase == "fund":
                funded += fields["amount"]
                balances[actor] -= fields["amount"]
                totals_by_sponsor[actor] = totals_by_sponsor.get(actor, 0) + fields["amount"]
            elif phase == "pay":
                paid += claim(index)["amount"]
                balances[claim(index)["worker"]] += claim(index)["amount"]
            elif phase == "cancel":
                refunded += claim(index)["amount"]
                balances[sponsor(index)] += claim(index)["amount"]
            fees += 3
            balances[actor] -= 3
            balances["collector"] += 3
        if certify:
            fixture.include(packet)
            chain = fixture.ledger
            seal = fixture.seals.pop()
            wallet.write_json(directory / "seals" / f"{height:08d}.json", seal)
        else:
            seal = reader(height)
            chain = verify_certified(chain, seal)
        transactions = seal["native_block"]["body"]["transactions"]
        require(len(transactions) == 1 and transactions[0]["body"] == body, "substituted certified transaction")
        if phase != "direct":
            receipt = chain._state["compute"]["receipts"][transaction_id(transactions[0])]
            require(receipt["status"] == "committed" and receipt["fee"] == 3, "native action or fee differs")
        require(all(chain._state["accounts"][name]["balance"] == balance for name, balance in balances.items()),
                "an account differs from the independent per-principal ledger")
        require(int(sdk.native_supply(chain)["job_escrow"]) == funded - paid - refunded, "wrong native custody")
        stage = {("fund", 256): "full", ("cancel", 1):"both_terminal", ("retire", 0):"archived_paid",
                 ("retire", 1):"archived_both", ("fund", 257):"crossed", ("cancel", 257):"closed"}.get((phase, index))
        if stage:
            head = state_head(chain)
            if certify:
                pins["marks"][stage] = head
            require(pins["marks"][stage] == head, "observed head differs from separately held scale pin")
            marks[stage] = {**occupancy(chain), "height": height}
            if stage == "both_terminal":
                held_records = {claim(i)["job"]: deepcopy(chain._state["compute"]["jobs"][claim(i)["job"]]) for i in (0,1)}
            if stage in ("archived_both", "crossed", "closed"):
                for key, row in held_records.items():
                    proof = native_sdk.record_proof(chain, "jobs", key)
                    require(proof["section"] == archive.SECTION and
                            native_sdk.verify_record_proof(proof, head["state_root"], "jobs", key) == row,
                            "lost or changed a certified historical disposition")
            if stage in ("full", "both_terminal", "crossed", "closed"):
                target = 257 if stage in ("full", "both_terminal") else 258
                who, what, data = transaction(chain, "fund", target)
                offer = native_sdk.proposal(chain, who, what, data)
                if certify:
                    signed = seal_action(chain, fixture.keys, offer)
                    controls[stage] = {"request": signed, "reason": refused(chain, signed)}
                signed = controls[stage]["request"]
                require(signed["body"] == chain.transaction("compute", who, offer["payload"], valid_for=1),
                        "stored negative control mismatched its declared funding")
                reason = refused(chain, signed)
                require(reason == controls[stage]["reason"] and "storage reservation" in reason,
                        "fresh funding was refused by something other than the signed storage")
                results[stage] = {"index": target + 1, "reason": reason}
    if certify:
        wallet.write_json(pinfile, pins)
        wallet.write_json(directory / "controls.json", controls)
    require(set(controls) == set(results) and len(marks) == 6 and len(archive.records(chain._state["compute"])) == 258
            and marks["closed"]["escrow"] == 0 and funded == paid + refunded, "incomplete measured scale trial")
    return {"schema": PROFILE, "source": source, "head": state_head(chain), "reservation": STORAGE, "marks": marks,
            "distinct_funded": 258, "funded": funded, "paid": paid, "refunded": refunded, "fees": fees,
            "fees_per_action": 3, "funding_by_sponsor": totals_by_sponsor, "historical_before": 257,
            "tested_next": 259, "controls": results, "native_supply": sdk.native_supply(chain),
            "scope": "Fresh signed-genesis common-admin valueless lineage. No change to the original 257-Job history."}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("certify", "verify"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--pins", required=True, type=Path)
    parser.add_argument("--source", required=True)
    parser.add_argument("--libcrypto", required=True)
    args = parser.parse_args()
    print(canonical(run(args.directory, args.pins, args.source, StandardCrypto(memory_library=args.libcrypto),
                        args.action == "certify")).decode())


if __name__ == "__main__":
    main()
