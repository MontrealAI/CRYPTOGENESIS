"""Read a publicly funded TEST order with an independent integral accounting check."""
from copy import deepcopy
from hashlib import sha256

from cryptogenesis import codec, founder_authority, ledger, reserve_mandates, wallet_sdk
from qualification import native_archive
from liability_history import (ADMISSIONS, BENEFICIARY, DOMAIN, ORDER, PAYEES,
                               authority, profile, rejected, require, order_manifest)

EXPECTED = {
    1: ("founder", "ecosystem", 1),
    2: ("treasury", ORDER, 100),
    **{h: ("founder", "ecosystem", 1) for h in (10, 11, 12, 17, 18, 19, 20)},
    21: (ORDER, BENEFICIARY, 91),
    22: (BENEFICIARY, "ecosystem", 1),
}


def expected_balances(h):
    # Hand-calculated opening and cumulative validator split, independent of the ledger.
    balances = {"founder": 52_200_000, "ecosystem": 150_000_000, "treasury": 97_800_000,
                "frontier-reserve": 500_000_000, "network-security": 200_000_000}
    balances = {k: v * 10**9 for k, v in balances.items()}
    balances.update({ORDER: 0, BENEFICIARY: 0})
    fees = 0
    for at, (payer, payee, amount) in EXPECTED.items():
        if at <= h:
            balances[payer] -= amount + 9
            balances[payee] += amount
            fees += 9
    reward, carry = divmod(fees * 3333, 10_000)
    balances["fees"] = fees - reward
    for i, payee in enumerate(PAYEES):
        balances[payee] = (reward + 3 - i) // 4
    return balances, reward, carry


def check_scope(opening):
    require(opening["constitutional_test"] == profile.evolving()
            and not {"financial_authority", "native_compute"}.intersection(opening), "wrong rehearsal")
    terms = opening["founder_authority"][reserve_mandates.FIELD]["treasury"]
    require(terms["recipients"] == [ORDER] and terms["purpose"] == codec.digest(DOMAIN, {
        "recipient": BENEFICIARY, "amount": 91, "settlement_fee": 9, "account": ORDER}), "wrong mandate")
    # This profile expressly excludes Compute, even with the valueless configuration.
    from qualification.unified_rules import StandardNativeLedger
    try:
        StandardNativeLedger({**opening, "native_compute": {
            "profile": "sovereign-native-compute-valueless-v1", "base_fee": 3, "fuel_price": 1}},
            native_archive.Observer())
    except ledger.LedgerError as exc:
        require(str(exc) == "isolated constitutional TEST has missing or unexpected fields", str(exc))
        return str(exc)
    raise RuntimeError("the v888.2 profile unexpectedly admitted native Compute")


def audit(root, p, order, *, cold=False, restore=None):
    """Keep restored files private through the funded order and terminal pin checks."""
    if restore is None:
        return _audit(root, p, order, cold=cold)
    require(not cold, "choose restore or cold readback")
    from replay_fixture import staged_recovery
    with staged_recovery(restore) as staging:
        return _audit(root, p, order, restore=staging)


def _audit(root, p, order, *, cold=False, restore=None):
    rows, receipts, failures = [], {}, {}
    review = codec.digest("disposable-review-only", profile.evolving())
    initial_policies = {}
    require(p["height"] in (20, 22), "unexpected height")

    def observe(chain, block):
        state, h = chain.state, chain.height
        if h == 0:
            failures["native_compute"] = check_scope(chain.genesis)
            initial_policies.update({k: v["policy"] for k, v in state["accounts"].items()})
        balances, reward, carry = expected_balances(h)
        require({k: v["policy"] for k, v in state["accounts"].items()} == initial_policies,
                "account ownership changed")
        require({k: v["balance"] for k, v in state["accounts"].items()} == balances
                and sum(balances.values()) == 10**18, f"balance drift at height {h}")
        require(state["fee_fraction"] == carry and state["reward_cursor"] == reward % 4, "fee carry")
        require(state["accounts"][ORDER]["nonce"] == int(h >= 21), "order nonce")
        office = state[founder_authority.FIELD]
        require(office[reserve_mandates.FIELD]["treasury"]["spent_atoms"] == 109 * int(h >= 2),
                "treasury budget")
        require(office["generation"] == 1 + int(h >= 5)
                and office["identity"] == (authority.NEXT if h >= 5 else authority.HOLDER), "succession")
        require(len(office["permits"]) == int(h in (4, 6, 8, 13, 15)), "permit continuity")
        require(list(office["vetoes"].values()) == ([review] if h >= 3 else []),
                "veto changed")
        if block:
            tx, = block["body"]["transactions"]
            body = tx["body"]
            if h in EXPECTED:
                payer, beneficiary, amount = EXPECTED[h]
                data = body["payload"]
                require(body["kind"] == "transfer" and body["actor"] == payer and
                        (data["to"], data["amount"], data["fee"]) == (beneficiary, amount, 9), "wrong payment")
                receipt = wallet_sdk.certify([block], wallet_sdk.transaction_id(tx))
                require(receipt["height"] == h and receipt["state"] == "verified", "missing transfer receipt")
                receipts[str(h)] = receipt
                if h == 21:
                    require(codec.canonical(tx) == codec.canonical(order), "payment order was reissued")
            elif h in ADMISSIONS:
                require(body["kind"] == "admit_capability" and body["payload"]["component"] == ADMISSIONS[h],
                        "wrong admission")
            else:
                require(body["kind"] == "founder_decision", "wrong governance action")
            if h in (3, 4, 5, 6):
                require(body["payload"]["evidence"] == review, "instrument review mismatch")
            if h in (4, 6, 7):
                digest = sha256(order_manifest(chain.genesis, order)).hexdigest()
                require(body["payload"]["action"]["release_manifest_sha256"] == digest,
                        "signed order differs from the certified commitment")
            if h == 3:
                require(body["payload"]["decision"] == "veto"
                        and body["payload"]["action"]["payload"]["to"] == ORDER, "wrong veto")
        rows.append(dict(height=h, balances=balances, reward_atoms=reward, fee_carry_10000ths=carry,
                         state=chain.state_commitment()))

    native, head, records = native_archive.replay(
        root if cold else root/"seals.jsonl", root/"retained", p["origin"], p["trust"], p["sha256"],
        max_bytes=p["bytes"], max_blocks=p["height"], receipt=p["receipt"],
        restore=restore, cold=cold, observe=observe)
    h = p["height"]
    require(all(native[k] == p[k] for k in ("state", "height", "bytes", "sha256", "tip", "chain")),
            "state or history mismatch")
    require(native["receipt"] == receipts["1"] and native["full_rounds"] and native["handovers"] == 2
            and native["sqlite"] == h-16 and native["supply_atoms"] == 10**18
            and native["checkpoints"] == h-12 and native["authorization"] == "NONE", "native evidence")
    require(order["body"]["valid_until"] > 23, "order might expire before duplicate check")
    if h == 20:
        altered = deepcopy(order)
        altered["body"]["payload"]["to"] = "founder"
        failures["changed_recipient"] = rejected(head, altered, "invalid cryptographic signature")
        altered = deepcopy(order)
        altered["body"]["payload"]["amount"] -= 1
        failures["changed_amount"] = rejected(head, altered, "invalid cryptographic signature")
        partial = deepcopy(order)
        partial["signatures"].popitem()
        failures["incomplete_order"] = rejected(head, partial, "insufficient distinct active signature families")
    else:
        failures["duplicate_payment"] = rejected(head, order, "stale account nonce or policy version")
    return dict(reviewed_instrument=review, native=native, balances=rows, receipts=receipts, refused=failures,
                witness_links=[r["prior_evidence"] for r in records]), head
