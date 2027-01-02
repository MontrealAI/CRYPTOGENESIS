"""One disposable recipient. Replay the public prefix. Authorize only three fixed TEST effects."""
from hashlib import sha256
from pathlib import Path
import sys

from cryptogenesis import codec, founder_authority as fa, ledger, opening_restoration as r, r31, wallet
from qualification.chartered_controller import installed_host
from qualification.unified_rules import StandardNativeLedger
from qualification.unified_network import StandardCrypto

ROLES = ("frontier-reserve", "network-security", "ecosystem", "treasury", "founder")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def answer(path, role):
    j = ROLES.index(role)
    public = path / "prefix"
    g = codec.loads((public / "origin.json").read_bytes())
    cfg = g["opening_continuity"]
    check(g["native_asset"] == dict(symbol="TEST", decimals=9) and
          cfg["admission_host"] == installed_host() and r.PROFILE == "sovereign.r311.money.public.test.1",
          "wrong TEST installation")
    engine = StandardCrypto()
    chain = StandardNativeLedger(g, engine)
    for i in range(1,28):
        chain.commit(codec.loads((public / f"block-{i:03}.json").read_bytes()))
    request = codec.loads((public / "request.json").read_bytes())
    check((chain.chain_id,chain.tip,chain.height,chain.state_commitment()) ==
          (request["origin"],request["tip"],27,request["state"]), "wrong checkpoint")
    state = chain.state
    authority = state[fa.FIELD]
    check(authority["identity"] == "founding-authority" and authority["generation"] == 2
          and authority["continuity"]["repaired"] == list(r.SLOTS)
          and not authority["continuity"]["dispute"] and authority["vetoes"]
          and state["r31"]["held"] and not state["r31"].get("conflict")
          and state["accounts"][role]["policy"]["version"] == 1, "wrong recovery state")
    check(sum(x["balance"] for x in state["accounts"].values()) == 10**18, "supply")
    credentials = wallet.new_keys(engine,ledger.PQ_ONLY_ALGORITHMS)
    policy = ledger.make_policy(credentials.values(),version=2)
    backup = request["backups"][role]
    records = {}

    def sign(message):
        records[sha256(message).hexdigest()] = wallet.sign_message(engine,credentials,message)

    if role == "founder":
        payload = dict(decision="r31-wallet",scope="SOVEREIGN-TEST",parent=chain.tip,
                       evidence=state["r31"]["finding"],replacement=policy)
        body = chain.transaction(fa.KIND,authority["identity"],payload,valid_for=1)
        sign(r31.message(body,"wallet-possession"))
        renew_height, transfer_height, increment = 46,51,0
        recipient,amount = "payee-0",1
    else:
        mandate = authority["reserve_mandates"][role]
        recipient,amount = f"service-{j}",100
        terms = mandate["terms"]
        check(terms["total_atoms"]-mandate["spent_atoms"] == 109 and not mandate["revoked"]
              and recipient in terms["recipients"] and terms["per_payment_atoms"] == 109
              and "recovery" in state["accounts"][role], "claim")
        recover = chain.transaction("recover",role,dict(policy=policy),valid_for=31+2*j-27)
        sign(ledger.proof_message(recover))
        renew_height, transfer_height, increment = 39+2*j,47+j,1

    # Pre-authorized exact future nonces. No submission. The active ledger must
    # certify every intermediate step and independently validate custody and G.
    nonce = state["accounts"][role]["nonce"] + increment
    renew = chain.transaction("set_recovery",role,dict(policy=backup),valid_for=renew_height-27)
    renew.update(nonce=nonce,policy_version=2)
    sign(ledger.tx_message(renew))
    payment = chain.transaction("transfer",role,dict(to=recipient,amount=amount),valid_for=transfer_height+1-27)
    payment.update(nonce=nonce+1,policy_version=2)
    check(payment["payload"]["fee"] == 9, "fee")
    sign(ledger.tx_message(payment))
    check(len(records)==3, "expected exactly three messages")
    data = codec.canonical(dict(role=role,origin=chain.chain_id,tip=chain.tip,policy=policy,records=records))
    (path / (role+".json")).write_bytes(data)
    print("REPLACEMENT", role, "H27", chain.tip, "public packet", sha256(data).hexdigest())


if __name__ == "__main__":
    answer(Path(sys.argv[1]),sys.argv[2])
