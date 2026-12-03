"""Qualify a fresh, populated valueless lineage with open work through a Prague upgrade and recovery."""

from argparse import ArgumentParser
from pathlib import Path
from time import time

from cryptogenesis import application_storage as storage, evolution_constitution, evolution_registry as registry
from cryptogenesis import history, history_renewal, ledger, native_accounts, sdk, state_pages, wallet
from cryptogenesis.codec import canonical, digest
from cryptogenesis.submission import transaction_id
from qualification import native_account_expansion as accounts
from qualification.checkpoint_sync import page_name, publish, restore_ledger, state_head
from qualification.prague_scale import FUNDS, escrow_abi
from qualification.unified_network import StandardCrypto
from qualification.universal_compute import AUTHOR, BENEFICIARY, GAS, alias, encode
from qualification.wallet_journey import SealingFixture
from sovereign_compute import batch_campaign as jobs, evm, frontier_capture, native_sdk, omega_assets, omega_campaign, prague


REVIEWED = ("qualification/populated_continuity.py", "qualification/prague_scale.py", "qualification/prague/contracts.json",
            "sovereign_compute/prague.py", "sovereign_compute/prague-requirements.txt", "sovereign_compute/omega_assets.py",
            "sovereign_compute/frontier_capture.py", "sovereign_compute/native_jobs.py", "cryptogenesis/application_storage.py")
STORAGE_SLOT = {storage.COMPONENT: storage.GENESIS}
OPERATOR = "worker-3"


def require(condition, description):
    if not condition:
        raise ValueError(description)


def capture_receipt(directory, head, source):
    with_history = frontier_capture._load_history(directory, head)
    try:
        certificate = wallet.read_json(directory / "claims.json")["FC-C"]["certificate"]
        charter = wallet.read_json(directory / "charter.json")
        return frontier_capture.verify(with_history, head, source, certificate,
                                      policy=charter["policies"]["FC-C"], rights=charter["rights"])
    finally:
        with_history.close()


def enroll(genesis):
    omega_campaign.policies(genesis)
    genesis["accounts"][AUTHOR]["balance"] = 80_000_000


def protected(chain):
    application = dict(chain._state["compute"])
    del application["storage"]  # Only the named storage reservation can change at its own transition.
    return {"accounts": native_accounts.indexed(chain._state["accounts"]).commitment,
            "application": digest("populated-application-v1", application), "supply": sdk.native_supply(chain),
            "validators": chain._state["validators"], "governors": chain._state["governors"]}


def extend(initial, seats, keys, reviewers, revision, directory, record, capture, *, prospective_frontier=False):
    from qualification import populated_frontier_capture as awards
    witness_policy, signers = history_renewal._fixture_policy(initial.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, initial.crypto)
    policy_pin = history.policy_digest(witness_policy)
    fixture = SealingFixture(initial, seats, keys)
    abi = escrow_abi()
    supply = sdk.native_supply(initial)["total"]
    retained = digest("populated-retained-capture-v1", capture)
    marks = {}
    actions = {}

    def include(packet):
        fixture.include(packet)
        chain = fixture.ledger
        record(chain, fixture.seals.pop())
        require(sdk.native_supply(chain)["total"] == supply, "native supply changed during productive continuation")
        return chain

    def govern(component, implementation, specification, reservation=None, qualification=None):
        chain = fixture.ledger
        prior = registry.predecessor(chain._state[registry.FIELD]["active"], component)
        dependencies = prague.dependencies() if component == "evm" else retained
        successor = registry.descriptor(implementation, revision, dependencies, specification, qualification or retained, reservation=reservation)
        body = chain.transaction(registry.KIND, "governance", {"component": component,
            "previous": digest("evolution-capability-v1", prior), "successor": successor, "constitution": evolution_constitution.pin(),
            "parent": chain.tip, "state_root": chain.state_commitment(), "height": chain.height + 1}, valid_for=1)
        approvals = {name: wallet.sign_message(chain.crypto, keys[name], ledger.tx_message(body))
                     for name in sorted(chain.genesis["governors"])[:chain.quorum]}
        proof = wallet.sign_message(chain.crypto, reviewers[registry.authority(component)], ledger.proof_message(body))
        return include(ledger.envelope(body, approvals=approvals, proof=proof))

    def packet(actor, payload):
        chain = fixture.ledger
        body = chain.transaction("compute", actor, payload, valid_for=1)
        return ledger.envelope(body, wallet.sign_message(chain.crypto, keys[actor], ledger.tx_message(body)))

    def execute(actor, action, inputs, *, label=None, reverted=False):
        chain = fixture.ledger
        payload = native_sdk.proposal(chain, actor, action, inputs)["payload"]
        signed = packet(actor, payload)
        after = include(signed)
        tx = transaction_id(signed)
        row = after._state["compute"]["receipts"][tx]
        require(row["status"] == ("reverted" if reverted else "committed"), f"unexpected {action} receipt")
        if label:
            actions[label] = {"height": after.height, "transaction": tx}
        return row

    def award(agreement, phase, **options):
        chain = fixture.ledger
        proposal = frontier_capture.prepare(chain, agreement, phase, **options)
        actor = proposal["actor"]
        signed = packet(actor, native_sdk.read_proposal(chain, actor, proposal))
        after = include(signed)
        tx = transaction_id(signed)
        require(after._state["compute"]["receipts"][tx]["status"] == "committed", "Frontier Capture phase failed")
        return {"height": after.height, "transaction": tx}

    def job(phase, index):
        actor, fields = jobs.commands(phase, index, initial.genesis)
        if phase == "job_commission":
            fields["expires"] = fixture.ledger.height + 40
        if index == 2 and "evidence" in fields:
            fields["evidence"] = retained
        return execute(actor, phase, fields)

    def asset(actor, action, fields):
        proposal = omega_assets.prepare(fixture.ledger, actor, action, 1, fields)["proposal"]
        include(packet(actor, proposal["payload"]))

    def call(function, *values, amount=0, **options):
        code = evm.code_commitment(abi["runtime"])
        return execute(AUTHOR, "evm_call", {"to": vault, "code": code, "data": encode(abi, function, *values),
                                            "gas": GAS, "value": amount}, **options)

    def refuse_resolution(actor, action, identity):
        chain = fixture.ledger
        signed = packet(actor, {"action": action, "input": {"job": identity}})
        before = state_head(chain)
        try:
            chain.prepare_block([signed])
        except ledger.LedgerError as error:
            require(str(error) == "Job escrow already resolved", f"unexpected duplicate refusal: {error}")
        else:
            raise ValueError(f"{action} admitted a second resolution")
        require(state_head(chain) == before, "refused Job changed the certified head")

    govern("evm", evm.PROFILE, evm.specification())
    for phase in jobs.PHASES:
        job(phase, 2)
    document = {"schema": omega_assets.SCHEMA, "type": "software-instrument", "version": "v1",
                "implementation": omega_assets.artifact_commitment(Path(frontier_capture.__file__)),
                "rights": digest("populated-licence-v1", "replay a public valueless capture certificate"),
                "capabilities": ["verify-public-capture"], "provenance": [retained],
                "qualification": {"job": "verification-2", "spec": jobs.SPEC, "evidence": retained}}
    asset("worker-2", "register", {"description": document})
    asset("worker-2", "offer-licence", {"recipient": OPERATOR, "rights": ["operate"], "until": fixture.ledger.height + 40,
                                        "exclusive": False, "revocable": False})
    view = omega_assets.inspect(fixture.ledger, 1, document, account=OPERATOR)
    asset(OPERATOR, "accept-licence", {"exact_terms": view["principal"]["offer_terms"]})
    job("job_commission", 1)
    for phase in jobs.PHASES[1:-1]:
        job(phase, 0)
    vault = execute(AUTHOR, "evm_create", {"data": abi["create"], "gas": GAS, "value": 0})["evm"]["address"]
    call("fund()", amount=FUNDS)
    qualification = None
    if prospective_frontier:
        study = awards.new_case(fixture.ledger, revision, retained)
        awards.commission(study, award)
        qualification = awards.governance_evidence(study["charter"])
    marks["before"] = state_head(fixture.ledger)
    outgoing = protected(fixture.ledger)
    active = govern("evm", prague.PROFILE, prague.specification(), qualification=qualification)
    marks["active"] = state_head(active)
    reservation = {**active.compute_config()["storage"], "profile": storage.PROFILE}
    reservation["pages"] += 1
    expanded = govern(storage.COMPONENT, storage.GOVERNED, storage.specification(reservation), reservation, qualification)
    marks["recovery"] = state_head(expanded)
    require(protected(active) == protected(expanded) == outgoing, "ownership, rights, escrow or authority changed at activation")

    snap = publish(expanded, directory / "recovery-snapshot")
    issued = int(time())
    statement = {**marks["recovery"], "schema": history.STATEMENT, "policy_digest": policy_pin, "policy_version": 1,
                 "issued_at": issued, "valid_until": issued + 600}
    bundle = history.assemble([history._sign(name, material, statement, witness_policy, expanded.crypto)
                               for name, material in list(signers.items())[:witness_policy["witness_threshold"]]])
    wallet.write_json(directory / "recovery-policy.json", witness_policy)
    wallet.write_json(directory / "recovery-checkpoint.json", bundle)
    wallet.write_json(directory / "recovery-pin.json", policy_pin)
    get_page = lambda pin: wallet.read_json(directory / "recovery-snapshot/pages" / page_name(pin))
    resumed, _ = restore_ledger(initial.genesis, initial.chain_id, witness_policy, policy_pin, bundle, snap, get_page,
                               at_unix=issued, minimum_height=expanded.height, backend=initial.crypto)
    require(state_head(resumed) == marks["recovery"], "recovered writer differs from certified transition head")
    fixture.ledger = resumed
    if prospective_frontier:
        awards.recover_proof(resumed, study)
    recipient = int(alias(resumed, BENEFICIARY), 16)
    call("withdraw(address,uint256)", recipient, FUNDS, label="withdrawal")
    call("withdraw(address,uint256)", recipient, FUNDS, label="duplicate_withdrawal", reverted=True)
    execute("worker-0", "job_settle", {"job": "verification-0"}, label="settlement")
    execute("worker-1", "job_cancel", {"job": "verification-1"}, label="refund")
    refuse_resolution("worker-0", "job_settle", "verification-0")
    refuse_resolution("worker-1", "job_cancel", "verification-1")
    asset(OPERATOR, "operate", {"capability": 1})
    metadata = {}
    if prospective_frontier:
        awards.resolve(study, award, refuse_resolution)
        wallet.write_json(directory / awards.ARTIFACT, study)
        metadata["schema"] = awards.PROFILE
    wallet.write_json(directory / "continuity.json", {**metadata, "marks": marks, "actions": actions, "vault": vault,
                      "asset": document, "capture": capture, "population": len(initial._state["accounts"])})
    return fixture.ledger


def verify(directory, terminal, policy_pin, capture, expected_population, backend, *, candidate_source=None):
    from qualification import populated_frontier_capture as awards
    plan = wallet.read_json(directory / "continuity.json")
    require(plan["capture"] == capture and plan["population"] == expected_population,
            "the original Frontier Capture certificate or requested population differs")
    marks, actions = plan["marks"], plan["actions"]
    start = marks["before"]["height"]
    require(plan.get("schema") == (awards.PROFILE if candidate_source else None),
            "select the matching populated campaign version and trusted candidate source")
    audit = None
    if candidate_source:
        study = wallet.read_json(directory / awards.ARTIFACT)
        audit = awards.Audit(study, candidate_source, start, digest("populated-retained-capture-v1", capture))
    require([marks[key]["height"] for key in ("before", "active", "recovery")] == list(range(start, start + 3))
            and [actions[key]["height"] for key in ("withdrawal", "duplicate_withdrawal", "settlement", "refund")] == list(range(start + 3, start + 7))
            and terminal["height"] == start + (14 if audit else 7), "productive history omits or reorders a required checkpoint")
    underlying = digest("populated-retained-capture-v1", capture)
    require(plan["asset"]["provenance"] == [underlying], "registered asset differs from the retained certificate")
    original = {}
    cursor = {}
    charges = {}
    genesis = wallet.read_json(directory / "genesis.json")
    policy = wallet.read_json(directory / "recovery-policy.json")
    bundle = wallet.read_json(directory / "recovery-checkpoint.json")
    snapshot = wallet.read_json(directory / "recovery-snapshot/manifest.json")
    issued = bundle["statement"]["issued_at"]
    floor = marks["recovery"]["height"]
    page = lambda pin: wallet.read_json(directory / "recovery-snapshot/pages" / page_name(pin))
    recovered, witness_keys = restore_ledger(genesis, terminal["chain_id"], policy, policy_pin, bundle, snapshot, page,
                                              at_unix=issued, minimum_height=floor, backend=backend)
    require(state_head(recovered) == marks["recovery"], "authenticated restoration differs from the required ancestor")
    # Both controls are authenticated against the same retained witness authority.
    for candidate, minimum in ((snapshot, floor + 1), ({**snapshot, "head": marks["before"]}, floor)):
        try:
            restore_ledger(genesis, terminal["chain_id"], policy, policy_pin, bundle, candidate, page,
                           at_unix=issued, minimum_height=minimum, backend=backend)
        except (ledger.LedgerError, history.HistoryError):
            pass
        else:
            raise ValueError("stale or substituted recovery material was accepted")

    def observed(chain, seal):
        nonlocal recovered
        if audit:
            audit.observe(chain, seal)
        if chain.height < start:
            return
        if chain.height > floor:
            from qualification.unified_network import verify_certified
            recovered = verify_certified(recovered, seal, witness_keys=witness_keys)
            require(state_head(recovered) == state_head(chain), "checkpoint replay differs from genesis replay")
        application = chain._state["compute"]
        evm_state = application["evm"][plan["vault"]]
        if chain.height == start:
            require(state_head(chain) == marks["before"] and len(chain._state["accounts"]) == expected_population
                    and chain.compute_config()["evm"] == evm.PROFILE, "incorrect populated predecessor")
            require(evm_state["balance"] == FUNDS and application["jobs"]["verification-0"]["status"] == "accepted"
                    and application["jobs"]["verification-1"]["status"] == "open"
                    and all(application["jobs"][f"verification-{n}"]["escrow"] == jobs.REWARD for n in (0, 1)),
                    "pending payment, refund or vault custody is missing")
            original.update(protected(chain))
            right = omega_assets.inspect(chain, 1, plan["asset"], account=OPERATOR)
            require(right["principal"]["can_operate"] and right["principal"]["licence_active"]
                    and right["qualification"] == "exact-settled-job", "asset right or qualification missing at the upgrade")
        elif chain.height <= floor:
            label = "active" if chain.height < floor else "recovery"
            require(state_head(chain) == marks[label] and protected(chain) == original
                    and chain.compute_config()["evm"] == prague.PROFILE, "runtime or protected state changed incorrectly")
            if chain.height == floor:
                require(chain.compute_config()["storage"]["profile"] == storage.PROFILE, "missing governed storage growth")
        elif chain.height <= start + 7:
            item, = seal["native_block"]["body"]["transactions"]
            actor = item["body"]["actor"]
            tx = transaction_id(item)
            row = application["receipts"][tx]
            label = next((key for key, data in actions.items() if data["height"] == chain.height), None)
            if label:
                require(actions[label]["transaction"] == tx and row["status"] == ("reverted" if label == "duplicate_withdrawal" else "committed"),
                        f"wrong certified {label} receipt")
            credits = {}
            if label == "withdrawal":
                credits[BENEFICIARY] = FUNDS
            elif label == "settlement":
                credits["worker-0"] = jobs.REWARD
            elif label == "refund":
                credits["sponsor-1"] = jobs.REWARD
            credits[actor] = credits.get(actor, 0) - row["fee"]
            credits["collector"] = row["fee"]
            current = chain._state["accounts"]
            for name, (prior_balance, prior_nonce) in cursor.items():
                require(current[name]["balance"] == prior_balance + credits.get(name, 0)
                        and current[name]["nonce"] == prior_nonce + int(name == actor), "account fee, principal or nonce diverged")
            require(evm_state["balance"] == 0, "vault withdrawal was not unique")
            charges[label or "licensed_operation"] = row["fee"]
        for who in (AUTHOR, BENEFICIARY, "sponsor-1", "worker-1", OPERATOR, "collector"):
            acc = chain._state["accounts"][who]
            cursor[who] = (acc["balance"], acc["nonce"])
        if chain.height == terminal["height"]:
            right = omega_assets.inspect(chain, 1, plan["asset"], account=OPERATOR)
            require(right["principal"]["operation_sequence"] == 1 and right["principal"]["can_operate"]
                    and application["jobs"]["verification-0"]["status"] == "settled"
                    and application["jobs"]["verification-1"]["status"] == "refunded"
                    and sdk.native_supply(chain)["job_escrow"] == "0", "terminal productive rights or obligations differ")

    result = accounts.verify(directory, terminal, backend=backend, observe=observed,
                             examine_history=audit.finish if audit else None, observe_from=start - 2 if audit else 1)
    require(state_head(recovered) == terminal, "checkpoint restoration did not reach the terminal head")
    return {**result, "opening_custody_at_upgrade": original["supply"], "withdrawn": FUNDS, "settled": jobs.REWARD,
            "refunded": jobs.REWARD, "suffix_fees": charges, "original_capture_source": capture["source"],
            "original_capture_entitlement": capture["entitlement"], "witness_policy": policy_pin,
            "scope": "Fresh valueless lineage, co-administered disposable keys, local authenticated state recovery."}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("certify", "verify"))
    parser.add_argument("directory", type=Path)
    parser.add_argument("--capture-history", required=True, type=Path)
    parser.add_argument("--capture-head", required=True, type=Path)
    parser.add_argument("--capture-source", required=True)
    parser.add_argument("--libcrypto", type=Path)
    parser.add_argument("--initial", type=int, default=state_pages.MAX_ACCOUNTS)
    parser.add_argument("--next-capacity", type=int, default=state_pages.MAX_ACCOUNTS + 1)
    parser.add_argument("--prospective-frontier", action="store_true", help="use the sponsor-bound funded v2 campaign")
    parser.add_argument("--candidate-source", help="independently selected exact v2 producing Git commit")
    parser.add_argument("--head", type=Path)
    parser.add_argument("--recovery-pin", type=Path)
    args = parser.parse_args()
    if args.action == "verify" and (args.head is None or args.recovery_pin is None):
        parser.error("verification requires separately retained --head and --recovery-pin")
    if bool(args.candidate_source) != (args.action == "verify" and args.prospective_frontier):
        parser.error("--candidate-source is required only when verifying --prospective-frontier")
    capture = capture_receipt(args.capture_history, wallet.read_json(args.capture_head), args.capture_source)
    backend = StandardCrypto(memory_library=str(args.libcrypto)) if args.libcrypto else StandardCrypto()
    if args.action == "certify":
        result = accounts.certify(args.directory, initial=args.initial, next_capacity=args.next_capacity, backend=backend, capture=capture,
                                  prospective_frontier=args.prospective_frontier)
    else:
        from cryptogenesis.native_enrollment import MAX_ENROLLMENTS
        result = verify(args.directory, wallet.read_json(args.head), wallet.read_json(args.recovery_pin), capture,
                        args.next_capacity + MAX_ENROLLMENTS, backend, candidate_source=args.candidate_source)
    print(canonical(result).decode())


if __name__ == "__main__":
    main()
