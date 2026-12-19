"""Runs in Chromium. The gateway supplies bytes only."""

import port as p


def require(condition):
    if not condition:
        raise ValueError("Unverified TEST data")


def boot(config):
    global chain, anchor, profile, seen, keys, receipts
    profile = config["profile"]
    chain = p.StandardNativeLedger(profile["genesis"], p.c)
    require(
        p.browser_access.test_network(chain)
        and chain.chain_id == config["start"]["chain"] == profile["chain"]
    )
    p.history.require_dual_family_witnesses(profile["policy"])
    require(p.history.policy_digest(profile["policy"]) == profile["pin"])
    anchor = None
    seen = set()
    keys = None
    receipts = {}


def checkblock(obj, expected=None):
    global chain, anchor
    seal, cp, receipt = [obj[k] for k in ("seal", "cp", "receipt")]
    h = chain.height + 1
    when = cp["statement"]["issued_at"]
    a, w = p.history.authenticate(
        profile["policy"],
        profile["pin"],
        cp,
        at_unix=when,
        minimum_height=h,
        previous=anchor,
        backend=p.c,
    )
    if anchor is None:
        p.history._observes_history(w)(chain, None)
    nxt = p.verify_certified(chain, seal, witness_keys=w)
    block = seal["native_block"]
    p.history._observes_history(w, a)(nxt, block)
    require(
        nxt.tip == a["block_id"]
        and a["height"] == nxt.height == h
        and chain.fork().commit(block)["state_root"] == nxt.state_commitment()
    )
    (tx,) = block["body"]["transactions"]
    tid = p.transaction_id(tx)
    require(tid not in seen and (not expected or expected == tid))
    packet = p.submission.browser_settlement(
        nxt, cp, lambda height: block["body"], tid, h, at_unix=when
    )
    require(
        p.digest(receipt)
        == p.digest(dict(packet=packet, certificate=block["certificate"]))
    )
    if h >= 30:
        p.history.authenticate(
            profile["policy"],
            profile["pin"],
            cp,
            at_unix=int(p.time.time()),
            previous=anchor,
            backend=p.c,
        )
    receipts[tid] = p.digest(obj)
    chain, anchor = nxt, a
    seen.add(tid)
    return dict(
        height=h,
        id=tid,
        tip=nxt.tip,
        balance=nxt.state["accounts"].get("visitor", {}).get("balance"),
        votes=len(block["certificate"]),
    )


def grant():
    global keys
    require(keys is None and chain.height == 30)
    keys = p.fresh()
    tx = chain.transaction(
        "sponsor_account",
        "sponsor",
        dict(account="visitor", policy=p.policy(keys), amount=100),
    )
    return dict(
        tx=tx, proof=p.wallet.sign_message(p.c, keys, p.ledger.proof_message(tx))
    )


def pay(amount):
    tx = chain.transaction("transfer", "visitor", dict(to="recipient", amount=amount))
    item = p.ledger.envelope(
        tx, p.wallet.sign_message(p.c, keys, p.ledger.tx_message(tx))
    )
    p.certified_time.preview_at_head(chain, [item])
    return dict(item=item, id=p.transaction_id(item))


def verify_old(obj, tid):
    require(receipts[tid] == p.digest(obj))
    return True
