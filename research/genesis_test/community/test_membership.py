"""Synthetic browser refusal tests with fresh TEST identities per case.

These fixtures are separate from the live, seven-block rehearsal. Re-sign
the outer certificates and witness statement so a stale digest cannot mask
a missing membership check. No network service or persistent role keys.
"""
import argparse
import hashlib
from pathlib import Path
import time

from playwright.sync_api import sync_playwright
from cryptogenesis import codec, history, history_renewal, ledger, submission, wallet, wallet_network
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger

HERE = Path(__file__).resolve().parent
ORIGIN = "https://wallet.invalid"


def case_files(case, js):
    c = StandardCrypto()
    old, new = ("a", "b", "c", "d"), ("a", "b", "c", "e")
    gov = ("g1", "g2", "g3", "g4")
    accounts = ("sender", "receiver", "fees")
    keys = {n: wallet.new_keys(c, ledger.PQ_ONLY_ALGORITHMS) for n in (*old, "e", *gov, *accounts)}

    def policy(n):
        return ledger.make_policy(keys[n].values())

    def quorum(names, message):
        return {n: wallet.sign_message(c, keys[n], message) for n in names}

    genesis = ledger.make_genesis(
        {n: {"balance": 100 if n == "sender" else 0, "policy": policy(n)} for n in accounts},
        {n: policy(n) for n in old}, name="isolated membership unit TEST", pq_only=True,
        validator_replacement=True, native_rounds=True, sustained_rounds=True,
        governors={n: policy(n) for n in gov}, native_asset={"symbol":"TEST", "decimals":0},
        native_fees={"collector":"fees", "transfer":9, "registration":14})
    chain = StandardNativeLedger(genesis, c)
    wp, witnesses = history_renewal._fixture_policy(chain.chain_id, 1, ledger.PQ_ONLY_ALGORITHMS, c)
    profile = dict(schema=wallet_network.PROFILE, chain_id=chain.chain_id, genesis=genesis,
                   witness_policy=wp, witness_pin=history.policy_digest(wp), minimum_height=1)
    tx = chain.transaction("replace_validator", "governance",
                           {"outgoing":"d", "incoming":"e", "policy":policy("e")})
    change = ledger.envelope(tx, approvals=quorum(gov[:3], ledger.tx_message(tx)),
                             proof=wallet.sign_message(c, keys["e"], ledger.proof_message(tx)))
    first = chain.prepare_block([change])
    change = first["transactions"][0]
    if case == "two governors":
        change["approvals"].popitem()
    elif case == "wrong governors":
        change["approvals"] = quorum(old[:3], ledger.tx_message(tx))
    elif case == "wrong possession":
        change["proof"] = wallet.sign_message(c, keys["c"], ledger.proof_message(tx))
    elif case == "one family":
        change["proof"].popitem()
    elif case == "stale nonce":
        body = change["body"]
        body["nonce"] += 1
        change["approvals"] = quorum(gov[:3], ledger.tx_message(body))
        change["proof"] = wallet.sign_message(c, keys["e"], ledger.proof_message(body))
    elif case == "reused key":
        body = change["body"]
        body["payload"]["policy"] = policy("d")
        change["approvals"] = quorum(gov[:3], ledger.tx_message(body))
        change["proof"] = wallet.sign_message(c, keys["d"], ledger.proof_message(body))

    voters = new if case == "incoming early" else old
    handover = dict(body=first, certificate=quorum(voters[1:], ledger.block_message(first)))
    payment = chain.transaction("transfer", "sender", {"to":"receiver", "amount":7})
    signed = ledger.envelope(payment, wallet.sign_message(c, keys["sender"], ledger.tx_message(payment)))
    identifier = submission.transaction_id(signed)
    # An invalid state transition cannot be executed by the native ledger.
    # Derive the second block's state root from the valid reference transition.
    reference = chain.prepare_block([ledger.envelope(tx, approvals=quorum(gov[:3], ledger.tx_message(tx)),
        proof=wallet.sign_message(c, keys["e"], ledger.proof_message(tx)))])
    if case in ("valid", "retired late"):
        chain.commit(handover)
    else:
        chain.commit(dict(body=reference, certificate=quorum(old[1:], ledger.block_message(reference))))
    second = chain.prepare_block([signed])
    second["parent_hash"] = ledger.block_id(first)
    voters = old if case == "retired late" else new
    final = dict(body=second, certificate=quorum(voters[1:], ledger.block_message(second)))
    if case == "valid":
        chain.commit(final)
    now = int(time.time())
    statement = dict(schema=history.STATEMENT, chain_id=chain.chain_id, policy_digest=profile["witness_pin"],
                     policy_version=1, height=2, block_id=ledger.block_id(second), state_root=second["state_root"],
                     issued_at=now, valid_until=now+3600)
    cp = history.assemble([history._sign(n, witnesses[n], statement, wp, c) for n in list(witnesses)[:2]])
    receipt = dict(packet=dict(schema=submission.SETTLEMENT_SCHEMA, id=identifier, checkpoint=cp, blocks=[second]),
                   certificate=final["certificate"])
    initial = dict(statement,height=1,block_id=ledger.block_id(first),state_root=first["state_root"])
    anchor = history.assemble([history._sign(n, witnesses[n], initial, wp, c) for n in list(witnesses)[:2]])
    sha = hashlib.sha256(codec.canonical(anchor)).hexdigest()
    page = ((HERE.parent/"index.html").read_text().replace("@lang","en").replace("@gateway",ORIGIN)
            .replace("<title>",f'<meta name="checkpoint" content="{sha}"><title>')
            .replace("@first",ledger.block_id(first)).replace("@pin",wallet_network.profile_pin(profile)))
    return identifier, {"/index.html":("text/html",page.encode()), "/app.js":("text/javascript",js),
        "/style.css":("text/css",b""), **{k:("application/json",codec.canonical(v)) for k,v in {
            "/anchor":anchor, "/profile":profile, "/head":cp, "/proof/"+identifier:receipt,
            "/bodies/2/2?certified=1":[final,handover]}.items()}}


def exercise(browser, case, js):
    identifier, files = case_files(case, js)
    seen = set()

    def serve(route):
        path = route.request.url.removeprefix(ORIGIN)
        if path not in files:
            return route.abort()
        seen.add(path)
        mime, body = files[path]
        route.fulfill(body=body, content_type=mime)

    page = browser.new_page()
    page.route("**/*", serve)
    page.goto(ORIGIN+"/index.html#"+identifier)
    page.wait_for_selector("#create:enabled")
    if ("/bodies/2/2?certified=1" not in seen or page.is_visible("#receipt") != (case=="valid")
            or (case!="valid" and "Could not verify" not in page.inner_text("#state"))):
        raise RuntimeError(case)
    page.close()
    print("VERIFIED" if case=="valid" else "REFUSED", case, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("js", type=Path)
    parser.add_argument("--chromium")
    args = parser.parse_args()
    js = args.js.read_bytes()
    if hashlib.sha256(js).hexdigest() != (HERE/"APP.sha256").read_text().split()[0]:
        raise ValueError("wrong browser bundle")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium)
        for case in ("valid", "two governors", "wrong governors", "wrong possession", "one family",
                     "stale nonce", "reused key", "incoming early", "retired late"):
            exercise(browser, case, js)
        browser.close()
