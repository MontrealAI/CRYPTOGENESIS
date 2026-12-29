"""Disposable, in-memory, dual-PQ TEST journey. Run only via run.py."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import json
import secrets
import sys

from cryptogenesis import ledger
from cryptogenesis.codec import canonical, digest
from cryptogenesis.crypto import OpenSSLCrypto
from cryptogenesis.ledger import Ledger, envelope, make_policy, PQ_ONLY_ALGORITHMS, tx_message
from newnet import mandate, node, osaka, profile as p, program
from sovereign_compute import native

from admission import inspect_compute


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def pin(value):
    return sha256(canonical(value)).hexdigest()


def journey(variant):
    require(Path(ledger.__file__).resolve() == Path.cwd() / "cryptogenesis/ledger.py",
            "unexpected imported core")
    require(p.NAME == "SOVEREIGN-v888-CONSTITUTIONAL-TEST-" + variant + "-", "profile mismatch")
    crypto = OpenSSLCrypto()
    roles = p.TEST_ROLES + p.NODES + p.WITNESSES
    keys = {r: {a: crypto.generate(a) for a in PQ_ONLY_ALGORITHMS}
            for r in (*roles, "g1", "newcomer", "backup", "replacement")}
    policies = {r: make_policy(keys[r].values(), version=2 if r == "replacement" else 1) for r in keys}
    network = p.NAME + secrets.token_hex(16)
    authority = p.sha(b"disposable parity research only, no authority")
    build = p.build_pin()
    genesis = p.construct(network, {r: policies[r] for r in roles}, authority)
    chain = Ledger(genesis, crypto)
    opening = {"frontier-reserve": 500000000, "network-security": 200000000,
               "ecosystem": 150000000, "treasury": 97800000, "founder": 52200000}
    require(genesis["native_asset"] == {"decimals": 9, "symbol": "TEST"}
            and "financial_authority" not in genesis
            and {k: a["balance"] for k, a in chain.state["accounts"].items() if a["balance"]}
            == {k: v * 10**9 for k, v in opening.items()}
            and chain.state["governors"] == {} and chain.quorum == 3,
            "unexpected TEST opening")
    public = [p.sha(k.encode()) for pol in policies.values() for k in pol["keys"].values()]
    require(len(set(public)) == 2 * len(policies), "roles must be distinct")
    blocks, roots, normalized, rejections = [], [], [], {}
    receipts = {}
    decisions = {}
    budgets = chain.state["founder_authority"]["reserve_mandates"]
    require(set(budgets) == set(opening) - {"founder"} and
            all(not m["terms"]["total_atoms"] for m in budgets.values()), "expected held reserves")

    def sign(role, message):
        return {a: crypto.sign(key, message) for a, key in keys[role].items()}

    def decision(kind, *, holder=True, review=False, seat_proof=False, **fields):
        action = mandate.action(chain.state["founding"], kind, **fields)
        policy = policies["g1"] if kind == "appoint" else None
        body = p.body_for(chain, action, policy)

        def auth(role, identity):
            key = "review-" + identity if role == "review" else identity
            return sign(key, p.message(body, role, identity))

        return envelope(body, auth("holder", p.HOLDER) if holder else {},
                        {"review": {"verification": auth("review", "verification")} if review else {},
                         "consent": {"g1": auth("consent", "g1")} if policy else {}},
                        {"g1": auth("seat", "g1")} if seat_proof else {})

    def state_pin():
        # Compare every field. Replace only verified, typed, origin-bound values.
        s = deepcopy(chain.state)
        require(sum(a["balance"] for a in s["accounts"].values()) + native.locked_supply(s)
                == 10**18, "supply mismatch")

        def policy(role, value):
            require(value == policies[role], "unexpected policy change")
            value["keys"] = {a: role + "/" + a for a in value["keys"]}

        for role, a in s["accounts"].items():
            replacement = role == "newcomer" and chain.height >= 19
            policy("replacement" if replacement else role, a["policy"])
            if "recovery" in a:
                require(role == "newcomer" and chain.height == 18, "unexpected recovery policy")
                policy("backup", a["recovery"])
        for name in ("validators", "governors"):
            for role, value in s[name].items():
                policy(role, value)
        policy(p.HOLDER, s["founder_authority"]["policy"])
        instrument = s["founding"]["instrument"]
        require(instrument["network"] == network and instrument["build"] == build
                and instrument["edition"] == mandate.R311 and instrument["budget_atoms"] == 0,
                "unbound or spending instrument")
        instrument.update(network="@network", build="@build")
        last = s["founding"]["last"]
        if last:
            h = last["height"]
            require(last["predecessor"] == decisions[h], "wrong parent commitment")
            last["predecessor"] = f"@mandate-before-{h}"
            if h == 1:
                require(last["subject"] == build, "wrong review subject")
                last["subject"] = "@build"
        for role, desc in s["evolution_registry"]["active"].items():
            if role != "evm":
                require(desc["evidence"] == digest("test-profile-binding", build), "wrong descriptor")
                desc["evidence"] = "@profile-binding"
        table = s["compute"]["receipts"]
        require(set(table) == set(receipts) and len(set(receipts.values())) == len(receipts)
                and all(table[k]["height"] == h for k, h in receipts.items()),
                "unmatched signed receipt")
        s["compute"]["receipts"] = {str(receipts[k]): v for k, v in table.items()}
        roots.append(pin(chain.state_commitment()))
        normalized.append(pin(s))

    def refuse(case, operation, reason):
        before = node.checkpoint(chain)
        try:
            operation()
        except ValueError as exc:
            require(reason in str(exc), f"{case} declined for an unexpected reason: {exc}")
            require(before == node.checkpoint(chain), "refusal changed final state")
            rejections[case] = str(exc)
        else:
            raise ValueError(f"{case} unexpectedly accepted")

    def reject(case, item, reason):
        refuse(case, lambda: chain.prepare_block([item]), reason)

    def commit(item):
        h = chain.height + 1
        if item["body"]["kind"] == p.KIND:
            decisions[h] = mandate.predecessor(chain.state["founding"])
        if item["body"]["kind"] == "compute":
            receipts[pin(item)] = h
        body = chain.prepare_block([item])
        votes = {r: sign(r, chain.finality_message(body)) for r in p.NODES[:3]}
        block = dict(body=body, certificate=votes)
        if h == 1:
            partial = deepcopy(block)
            partial["certificate"].pop(p.NODES[2])
            refuse("two_of_four_validators", lambda: chain.commit(partial), "3 distinct validator")
        result = chain.commit(block)
        require(result["state_root"] == chain.state_commitment(), "incorrect certified root")
        claim = node.checkpoint(chain)
        checkpoint = {"claim": claim, "proof": {r: sign(r, node.WITNESS + canonical(claim))
                                                for r in p.WITNESSES[:2]}}
        if h == 1:
            partial = deepcopy(checkpoint)
            partial["proof"].pop(p.WITNESSES[1])
            refuse("one_of_three_witnesses", lambda: node.verify_checkpoint(chain, partial),
                   "witness quorum")
        node.verify_checkpoint(chain, checkpoint)
        blocks.append((block, checkpoint))
        state_pin()
        return item

    def signed(body, signer=None):
        return envelope(body, sign(signer or body["actor"], tx_message(body)))

    def pay(actor, recipient, amount):
        return chain.transaction("transfer", actor, {"to": recipient, "amount": amount}, valid_for=1)

    state_pin()
    record = decision("record", subject=build)
    for algorithm in PQ_ONLY_ALGORITHMS:
        partial = deepcopy(record)
        del partial["signatures"][algorithm]
        reject("missing_" + algorithm, partial, "proof of possession requires every new key")
    reject("unlisted_spend_action", decision("spend", subject=build), "unauthorized action")
    for account in sorted(budgets):
        reject("held_" + account, signed(pay(account, "builder", 1)), "legacy institutional powers")
    commit(record)
    require(chain.state["founding"]["last"]["governor_votes"] == 0, "fictional vote")
    transfer = pay("founder", "builder", 1000000)
    reject("holder_is_not_owner", signed(transfer, p.HOLDER), "invalid cryptographic signature")
    commit(signed(transfer))
    commit(signed(pay("builder", "visitor", 10000)))

    checks = {}

    def inspect(case, item, expected):
        detail = inspect_compute(chain, item)
        require(detail["signed_envelope_sha256"] == pin(item)
                and detail["sdk_simulation"] == {"status": "committed", "evm": "success"}
                and detail["native_admission"] == expected
                and detail["permissions"] == [] and detail["retry"] is False
                and detail["finality"] == "UNKNOWN"
                and bool(detail["proposed_root"]) == (expected == "PROPOSAL_VALID"),
                f"wrong preflight for {case}")
        checks[case] = {"native_admission": expected, "sdk_simulation": detail["sdk_simulation"]}
        return detail["proposed_root"]

    def submit(body):
        item = signed(body)
        if chain.height != 4:
            return commit(item)
        refuse("unsigned_preview", lambda: inspect_compute(chain, envelope(body)),
               "requires a signed Compute envelope")
        inspect("wrong_role_h5", signed(body, p.NODES[0]), "REFUSED")
        root = inspect("owner_write_h5", item, "PROPOSAL_VALID")
        commit(item)
        require(chain.state_commitment() == root, "proposal root differs from certified write")
        return item

    evm = osaka.journey(chain, "builder", submit)
    wasm = program.journey(chain, "builder", "visitor", submit)
    require(chain.height == 12 and evm["value"] == 888 and evm["fees_atoms"] == 200077
            and wasm["fees_atoms"] == 4016, "execution or fee drift")
    payment = signed(pay("visitor", "builder", 250))
    reject("operator_is_not_owner", signed(payment["body"], p.NODES[0]), "invalid cryptographic signature")
    commit(payment)
    at13 = chain.state
    balances = {k: str(v["balance"]) for k, v in at13["accounts"].items()}
    fees = sum(int(balances[r]) for r in [*p.PAYEES.values(), "fees"])
    require(fees == evm["fees_atoms"] + wasm["fees_atoms"] + 27 and balances["visitor"] == "9741",
            "fee distribution mismatch")
    nomination = decision("appoint", review=True, seat_proof=True, available=["g1"],
                          terms=p.sha(b"reviewed TEST terms"), control=p.sha(b"fixture only"),
                          seat="g1")

    def registration():
        body = chain.transaction("sponsor_account", "builder", {
            "account": "newcomer", "policy": policies["newcomer"], "amount": 1000}, valid_for=1)
        return envelope(body, sign("builder", tx_message(body)),
                        sign("newcomer", ledger.proof_message(body)))

    # At H13 compare four signed proposals against the exact same normalized prefix.
    # Only the chosen proposal, if admitted, ever receives validator votes.
    call = chain.transaction("compute", "builder", {"action": "evm_call", "input": {
        "data": f"{889:064x}", "runtime": evm["runtime"], "gas": 100000, "value": 0,
        "code": evm["code"], "to": evm["address"]}}, valid_for=1)
    proposed = {"builder_to_visitor": signed(pay("builder", "visitor", 1)),
                "sponsored_enrollment": registration(), "contract_write": signed(call)}
    inspect("owner_write_h14", proposed["contract_write"], "REFUSED" if variant == "Y" else "PROPOSAL_VALID")
    if variant == "Y":
        reject("appoint_after_payment", nomination, "expected a native owner payment")
        for case, item in proposed.items():
            reject(case, item, "expected a native owner payment" if case == "sponsored_enrollment"
                   else "outside the visitor payment")
    else:
        for item in proposed.values():
            candidate = chain.fork(reuse_proposal=False)
            candidate.validate_proposal(candidate.prepare_block([item]))
        require(pin(chain.state_commitment()) == roots[13], "preview changed state")
        for field in ("review", "consent", "approvals"):
            partial = deepcopy(nomination)
            (partial if field == "approvals" else partial["proof"])[field].clear()
            reject("missing_" + field, partial,
                   {"review": "missing full-roster quorum", "consent": "invalid additive appointment",
                    "approvals": "readiness differs"}[field])
        commit(nomination)
        retired = chain.state["founding"]
        require(retired["mode"] == "ordinary" and retired["retired_at"] == 14
                and retired["last"]["governor_votes"] == 0, "handoff did not retire mandate")
        reject("retired_founder", decision("record", subject=build), "mandate inactive")
        reject("unavailable_governor", decision("authorize", holder=False, review=True,
                                                 subject=build), "missing full-roster quorum")
        commit(decision("authorize", holder=False, review=True, seat_proof=True, subject=p.sha(b"TEST report")))
        require(chain.state["founding"]["last"]["governor_votes"] == 1, "expected a real seat vote")
        commit(signed(pay("builder", "visitor", 1)))
        commit(registration())
        for kind, signer, target in (("set_recovery", "newcomer", "backup"),
                                     ("recover", "backup", "replacement")):
            body = chain.transaction(kind, "newcomer", {"policy": policies[target]}, valid_for=1)
            commit(envelope(body, sign(signer, tx_message(body)), sign(target, ledger.proof_message(body))))
        recovered = pay("newcomer", "visitor", 100)
        reject("obsolete_owner", signed(recovered, "newcomer"), "invalid cryptographic signature")
        commit(signed(recovered, "replacement"))
        require(chain.state["accounts"]["newcomer"]["balance"] == 891
                and "recovery" not in chain.state["accounts"]["newcomer"], "incorrect recovery")
    # Replay without the signing material. Reconcile the exact envelope once.
    keys.clear()
    replay = Ledger(genesis, OpenSSLCrypto())
    hits = []
    for block, witness in blocks:
        if variant == "Y":
            from newnet.continuity import verify_next
            replay = verify_next(replay, block, witness)
        else:
            replay.commit(block)
            node.verify_checkpoint(replay, witness)
        require(pin(replay.state_commitment()) == roots[replay.height], "replay drift")
        hits.extend(replay.height for item in block["body"]["transactions"] if pin(item) == pin(payment))
    require(hits == [13] and node.checkpoint(replay) == node.checkpoint(chain),
            "lost confirmation not reconciled exactly once")
    return dict(variant=variant, wheel=p.prepare.WHEEL, build=build, edition=mandate.R311,
                openssl=crypto.version, families=list(PQ_ONLY_ALGORITHMS), genesis=pin(genesis),
                key_fingerprints=public, raw_root_pins=roots, normalized=normalized,
                replayed=chain.height, refused=rejections, payment_occurrences=hits,
                resubmissions=0, balances_h13=balances, fees_h13=fees, fee_fraction=at13["fee_fraction"],
                reward_cursor=at13["reward_cursor"], validator_threshold=chain.quorum, witnesses=2,
                evm={"value": evm["value"], "fees": evm["fees_atoms"],
                     "malformed_static_call": evm["malformed_static_call"]},
                wasm={"balances": wasm["balances"], "fees": wasm["fees_atoms"],
                      "refused_simulations": wasm["refused_simulations"]},
                h14_proposals={case: ("REFUSED" if case in rejections else "ADMITTED")
                               for case in (*proposed, "appoint_after_payment")},
                preflight=checks,
                closing_mode=chain.state["founding"]["mode"],
                retirement=chain.state["founding"]["retired_at"])


if __name__ == "__main__":
    print(json.dumps(journey(sys.argv[1]), sort_keys=True))
