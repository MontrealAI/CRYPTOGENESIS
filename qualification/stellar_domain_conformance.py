"""Independently project a public domain campaign onto the finite escrow specification."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

from cryptogenesis.codec import MAX_BYTES, canonical, digest, loads
from qualification.stellar_domain_model import Model, PROFILE, require
from qualification.stellar_formal import encode


FROZEN = "bdc9641bc3a317ec79b7c5103510e2c1c2e12623"
DIAGNOSTICS = {"drop", "send", "delivery", "refusal", "transport_restore"}
ECONOMIC = {"fund", "grant", "use", "return", "pay", "refund"}


def read(path):
    with path.open("rb") as stream:
        return loads(stream.read(MAX_BYTES + 1))


def domain_digest(kind, value):
    return digest("stellar-domain-escrow-" + kind, value)


def native_chain(capture, genesis, head):
    chain = digest("genesis", genesis)
    previous = chain
    rows = {}
    indexes = {}
    require(type(head["height"]) is int and head["height"] == 5, "unexpected enrolled native height")
    for height in range(1, head["height"] + 1):
        body = read(capture / "seals" / f"{height:08}.json")["native_block"]["body"]
        require((body["chain_id"], body["height"], body["parent_hash"]) == (chain, height, previous)
                and len(body["transactions"]) == 1, "native body is disconnected or ambiguous")
        previous = digest("block", body)
        tx, = body["transactions"]
        identity = sha256(canonical(tx)).hexdigest()
        require(identity not in indexes, "native effect repeated")
        sealed = {"chain_id": chain, "height": height, "block_id": previous, "state_root": body["state_root"]}
        rows[height] = (identity, tx["body"], sealed)
        indexes[identity] = height
    require(sealed == head, "sealed body differs from independently selected terminal head")
    return rows


def accounting(model, state, terms, openings, collector):
    actual = dict(openings)
    vaults = {}
    exclusive = dict.fromkeys(("unassigned", "remote_available", "used_awaiting_payout",
                               "returned_awaiting_refund", "release_fee_reserve"), 0)
    for i, op in enumerate(terms):
        bit, amount, fee = 1 << i, op["principal"], op["fee"]
        vaults[op["id"]] = state.vaults[i]
        if state.funded & bit:
            actual[op["sponsor"]] -= amount + 2 * fee
        if state.paid & bit:
            actual[op["beneficiary"]] += amount
        elif state.refunded & bit:
            actual[op["sponsor"]] += amount
        elif state.funded & bit:
            bucket = ("used_awaiting_payout" if state.uses & bit else
                      "returned_awaiting_refund" if state.returns & bit else
                      "remote_available" if state.received & bit else "unassigned")
            exclusive[bucket] += amount
            exclusive["release_fee_reserve"] += fee
    actual[collector] += state.collector
    require(min(actual.values()) >= 0, "individual native payer exceeded available funds")
    exclusive["nonvault_accounts"] = sum(actual.values())
    total = sum(openings.values())
    require(total == sum(exclusive.values()) == sum(actual.values()) + sum(vaults.values()), "income or custody differs")
    model.invariant(state)
    return actual, vaults, exclusive


def compare_snapshot(snapshot, model, state, terms, openings, collector):
    actual, vaults, exclusive = accounting(model, state, terms, openings, collector)
    native = snapshot["native"]
    require(actual == native["accounts"] and vaults == native["vaults"] and exclusive == snapshot["exclusive"],
            "independent per-account, per-vault or exclusive custody differs")
    require(all(v == (str(sum(openings.values())) if k in ("total", "accounts") else "0")
                for k, v in native["supply"].items()) and {"total", "accounts"} <= native["supply"].keys(),
            "native total differs or external custody appeared")


def verify(capture, pins, plan_path, source):
    plan_digest = sha256(plan_path.read_bytes()).hexdigest()
    require(plan_digest == json.loads(PROFILE.read_bytes())["implementation_plan_sha256"], "unenrolled implementation plan")
    plan = read(plan_path)
    trace, authority, genesis = (read(capture / n) for n in ("trace.json", "authority.json", "genesis.json"))
    selected, head, trace_pin = (read(pins / n) for n in ("authority-pin.json", "head.json", "trace-pin.json"))
    require(re.fullmatch(r"[a-f0-9]{40}", source) and trace["source"] == authority["source"] == source
            and trace["schema"] == "stellar.domain-escrow-trace.v1" and trace["prospective_commit"] == FROZEN,
            "trace is outside the selected implementation revision")
    terms = [{k: v for k, v in t.items() if k != "outcome"} for t in plan["operations"]]
    require(terms == authority["operations"] == trace["operations"] and len(terms) == 3
            and authority["plan"] == domain_digest("prospective-plan", plan), "operation terms differ from frozen plan")
    require(selected == trace["authority"] == domain_digest("authority", authority)
            and head == trace["head"] and trace_pin == domain_digest("execution-trace", trace)
            and authority["chain_id"] == head["chain_id"], "external authority, head or execution-trace pin differs")
    blocks = native_chain(capture, genesis, head)
    ids = {op["id"]: i for i, op in enumerate(terms)}
    all_vaults = {op["vault"] for op in terms}
    fee, collector = genesis["native_fees"]["transfer"], genesis["native_fees"]["collector"]
    require(len(ids) == len(all_vaults) == 3 and all(op["fee"] == fee for op in terms), "unscoped vault or fee")
    raw = {k: v["balance"] for k, v in genesis["accounts"].items()}
    require(all(raw[v] == 0 for v in all_vaults), "dedicated native vault already funded at genesis")
    openings = {k: v for k, v in raw.items() if k not in all_vaults}
    model = Model([op["principal"] for op in terms], fee, sum(openings[n] for n in {op["sponsor"] for op in terms}))
    state = model.initial
    counts, grant, choice, decision, funding, versions, next_nonce = Counter(), {}, {}, {}, {}, {"earth": 1, "relay": 1}, Counter()
    height = 0

    def advance(name, index=None, expected=None):
        nonlocal state
        state, reason = model.step(state, name, index)
        require(reason == (expected or name), f"model refused projected {name}: {reason}")

    for seq, row in enumerate(trace["events"], 1):
        action, key = row["action"], row["op"]
        require(type(row["seq"]) is int and row["seq"] == seq and (key is None or key in ids), "invalid event index or lot")
        counts[action] += 1
        if action in DIAGNOSTICS:
            require(key is None and "reconciliation" not in row, "unexpected diagnostic effect")
            continue
        if action == "clock":
            link = "disconnect" if row["isolated"] else "connect"
            state, _ = model.step(state, link)
            continue
        if action == "enable":
            require(versions.get(row["domain"]) == 1 and row["version"] == 2, "invalid version transition")
            versions[row["domain"]] = 2
            continue
        if action == "timeout":
            require(row["disposition"] == "hold", "timeout changed custody")
            continue
        require(key in ids, "protocol event lacks enrolled identity")
        i = ids[key]
        op = terms[i]
        if action == "issue":
            packet = read(capture / "messages" / (key + "-grant.json"))["body"]
            require(packet["terms"] == op and packet["authority"] == selected and packet["funding"] == funding[key]
                    and op["version"] <= versions[op["source"]], "grant binding or source activation differs")
            grant[key] = domain_digest("grant", packet)
            require(grant[key] == row["commitment"], "source grant commitment differs")
            advance("grant", i)
        elif action in ("grant", "idempotent_grant"):
            require(op["version"] <= versions[op["destination"]] and grant.get(key), "inactive or unissued grant")
            if action == "grant":
                require(grant[key] == row["message_pin"], "destination accepted a different grant")
            advance("deliver_grant", i, "duplicate" if action == "idempotent_grant" else "deliver_grant")
        elif action in ("use", "return"):
            packet = read(capture / "messages" / (key + "-decision.json"))["body"]
            require((packet["op"], packet["authority"], packet["choice"], packet["grant"]) ==
                    (key, selected, action, grant[key]), "destination decision binding differs")
            choice[key], decision[key] = action, domain_digest("decision", packet)
            require(decision[key] == row["message_pin"], "destination decision pin differs")
            advance(action, i)
        elif action == "decide_seen":
            require(key in choice and decision[key] == row["message_pin"] and row["domain"] == op["source"],
                    "origin accepted a different decision")
            delivery = "deliver_" + choice[key]
            advance(delivery, i, "duplicate" if row["retry"] else delivery)
        elif action in ("fund", "pay", "refund"):
            height += 1
            txid, tx, sealed = blocks[height]
            actor = op["sponsor"] if action == "fund" else op["vault"]
            target = op["vault"] if action == "fund" else op["beneficiary"] if action == "pay" else op["sponsor"]
            amount = op["principal"] + (fee if action == "fund" else 0)
            require((row["native_transaction"], tx["kind"], tx["actor"], tx["nonce"], tx["chain_id"], tx["payload"]) ==
                    (txid, "transfer", actor, next_nonce[actor], head["chain_id"], {"to": target, "amount": amount, "fee": fee}),
                    "sealed native transaction differs from exclusive terms")
            next_nonce[actor] += 1
            if action == "fund":
                funding[key] = {"head": sealed, "transaction": txid}
            advance(action, i, "funded" if action == "fund" else action)
        elif action == "crash":
            role = "origin" if row["domain"] == op["source"] else "recipient"
            require(row["domain"] in (op["source"], op["destination"]) and (row["signal"], row["exit_code"]) == ("SIGKILL", -9),
                    "unrecognized endpoint crash")
            for suffix in ("_stop", "_restore"):
                advance(role + suffix, expected="control")
        elif action == "safe_halt":
            require(key not in choice and state.vaults[i] == op["principal"] + fee, "unsafe halt of unfunded or decided lot")
        else:
            raise ValueError("event has no specified semantic projection: " + action)
        if action in ECONOMIC:
            require(type(row["native_height"]) is int and row["native_height"] == height, "wrong native position")
            compare_snapshot(row["reconciliation"], model, state, terms, openings, collector)
    require(versions == {"earth": 2, "relay": 2} and height == head["height"] and counts["crash"] == 2
            and counts["safe_halt"] == 1 and counts["timeout"] > 0, "missing version, endpoint recovery or held obligation")
    for role, party in (("source", "earth"), ("destination", "relay")):
        restart = trace["process_faults"][role]
        require(restart["signal"] == "SIGKILL" and restart["exit_code"] == -9 and restart["before"] == restart["reopened"]
                and restart["before"]["role"] == party and restart["before"]["authority"] == selected,
                "authoritative journal prefix changed across abrupt restart")
        final = trace["local_final"][party]
        require(final["authority"] == selected and final["epoch"] == 2 and final["role"] == party
                and final["lots"] == {op: {"grant": grant[op], "decision": decision.get(op)} for op in ids},
                "final durable commitments differ from the projected decisions")
    outcomes = {r["id"]: "use" if state.paid & (1 << i) else "return" if state.refunded & (1 << i) else "held"
                for i, r in enumerate(terms)}
    require(outcomes == {r["id"]: r["outcome"] for r in plan["operations"]}, "campaign outcomes differ from prospective plan")
    _, vaults, exclusive = accounting(model, state, terms, openings, collector)
    return {"schema": "stellar.genesis-independent-escrow-conformance.v1", "financial_authority": False, "source": source,
            "trace_sha256": sha256((capture / "trace.json").read_bytes()).hexdigest(),
            "implementation_plan_sha256": plan_digest, "authority": selected, "trace_pin": trace_pin, "head": head,
            "events": sum(counts.values()), "economic_snapshots": sum(counts[k] for k in ECONOMIC),
            "native_body_chain_length": height, "observed_sigkill_restorations": counts["crash"],
            "model_source_sha256": sha256(Path(__file__).with_name("stellar_domain_model.py").read_bytes()).hexdigest(),
            "conformance_source_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
            "outcomes": outcomes, "terminal_vaults": vaults, "terminal_exclusive": exclusive,
            "allocated_principal_paid": state.beneficiary, "collected_native_fees": state.collector}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--pins", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    receipt = encode(verify(args.capture, args.pins, args.plan, args.source))
    if args.output:
        with args.output.open("xb") as stream:
            stream.write(receipt)
        print(sha256(receipt).hexdigest())
    else:
        print(receipt.decode(), end="")


if __name__ == "__main__":
    main()
