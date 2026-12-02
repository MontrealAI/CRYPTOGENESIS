"""Disposable native-institution fixture. Test amounts and clock dates have no deployment significance."""

from cryptogenesis import commission_archive, contribution_pool, frontier_institution, ledger, monetary_constitution
from cryptogenesis import monetary_treasury, omega_reserve, wallet
from sovereign_compute import batch_campaign, native


def material():
    crypto, validators, keys, genesis = batch_campaign.material()
    clocks = [f"clock-{i}" for i in range(4)]
    for name in ["endowment", "program-cash", "field-budget", "test-vesting", *clocks]:
        keys[name] = wallet.new_keys(crypto, ledger.PQ_ONLY_ALGORITHMS)
        genesis["accounts"][name] = {"balance": 0, "policy": ledger.make_policy(keys[name].values())}
    for name, units in {"endowment": 301, "collector": 97, "field-budget": 63, "test-vesting": 83}.items():
        genesis["accounts"][name]["balance"] = units
    genesis["native_asset"] = {"symbol": "TEST", "decimals": 0}
    genesis["native_compute"] = {"profile": native.PROFILE, "base_fee": 1, "fuel_price": 1}
    genesis[monetary_treasury.FIELD] = {"schema": monetary_treasury.SCHEMA, "account": "collector"}
    genesis[omega_reserve.FIELD] = {
        "profile": omega_reserve.PROFILE, "account": "endowment",
        "ceiling": sum(row["balance"] for row in genesis["accounts"].values()),
        "affiliations": {name: name for name in (*genesis["accounts"], *genesis["governors"])},
        "reviewers": ["reviewer-0", "reviewer-1"], "threshold": 2}
    genesis[monetary_constitution.FIELD] = {
        "profile": monetary_constitution.PROFILE, "annual_limit": 47, "start_utc": 0, "time_attestors": clocks,
        "budgets": {"field-study": "field-budget"}, "vesting": {"test-vesting": {"cliff_months": 1, "term_months": 3}}}
    genesis[commission_archive.FIELD] = commission_archive.PROFILE
    genesis[contribution_pool.FIELD] = {"profile": contribution_pool.PROFILE, "account": "program-cash"}
    genesis[frontier_institution.FIELD] = frontier_institution.PROFILE
    return crypto, validators, keys, genesis


def sign(chain, keys, name, message):
    return wallet.sign_message(chain.crypto, keys[name], message)


def govern(chain, keys, kind, payload, custodian=None):
    body = chain.transaction(kind, "governance", payload)
    roster = sorted(chain.genesis["governors"])
    quorum = 2 * len(roster) // 3 + 1
    approvals = {name: sign(chain, keys, name, ledger.tx_message(body)) for name in roster[:quorum]}
    proof = sign(chain, keys, custodian, ledger.proof_message(body)) if custodian else {}
    return ledger.envelope(body, proof=proof, approvals=approvals)


def signed(chain, keys, kind, actor, payload):
    body = chain.transaction(kind, actor, payload)
    return ledger.envelope(body, sign(chain, keys, actor, ledger.tx_message(body)))


def award(chain, keys, index, job, artifact, evidence):
    order = index.orders[job]
    panel = chain.genesis[omega_reserve.FIELD]["reviewers"]
    body = chain.transaction(omega_reserve.REWARD, order["payee"],
                             {"job": job, "criteria": order["criteria"], "artifact": artifact, "evidence": evidence})

    def endorse(name, role):
        return sign(chain, keys, name, omega_reserve.acceptance_message(body, role, name))

    proof = {"beneficiary": endorse(order["beneficiary"], "beneficiary"),
             "reviewers": {name: endorse(name, "reviewer") for name in panel},
             "archive_paths": index.reward_proof(body, order, panel, chain.height + 1)}
    return ledger.envelope(body, sign(chain, keys, order["payee"], ledger.tx_message(body)), proof=proof)


def certify(chain, keys, validators, index, packet):
    body = chain.prepare_block([packet])
    quorum = 2 * len(validators) // 3 + 1
    proof = {name: sign(chain, keys, name, chain.finality_message(body)) for name in validators[:quorum]}
    block = {"body": body, "certificate": proof}
    chain.commit(block)
    index.record(packet, chain.height)
    return block
