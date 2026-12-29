"""Read a private, valueless rehearsal with authenticated origin and terminal pins.

Uses Python and OpenSSL only. No signer or import of the ledger, fixture, or
transition implementation. Independently controlled people, legal standing
and real-world eligibility cannot be established from signatures alone.
"""
import argparse
import base64
from collections import Counter
from hashlib import sha256, sha384, sha3_384
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory


# Canonical DER SubjectPublicKeyInfo prefixes, raw key and signature lengths.
SUITES = {
    "ml-dsa-65": ("308207b2300b0609608648016503040312038207a100", 1952, 3309),
    "slh-dsa-sha2-128f": ("3030300b0609608648016503040315032100", 32, 17088),
}


def check(valid, reason):
    if not valid:
        raise ValueError(reason)


def raw(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True, allow_nan=False).encode("ascii")


def same(value, expected, reason):
    # Distinguish JSON numbers and booleans even on platforms where True == 1.
    check(raw(value) == raw(expected), reason)


def read(path):
    with path.open("rb") as stream:
        data = stream.read(2**21 + 1)
    check(len(data) <= 2**21 and data.isascii(), "record size or encoding")
    result = json.loads(data)
    check(data == raw(result), "noncanonical record or duplicate fields")
    return result


def digest(domain, value):
    data = b"CRYPTOGENESIS/digest/v1\0" + domain.encode("ascii") + b"\0" + raw(value)
    return sha384(data).hexdigest() + ":" + sha3_384(data).hexdigest()


def decode(value, length):
    result = base64.b64decode(value, validate=True)
    check(len(result) == length and base64.b64encode(result).decode("ascii") == value,
          "wrong length or noncanonical base64")
    return result


def register(seen, policy, version=1):
    same(policy, dict(version=version, threshold=2, keys=policy["keys"]), "policy shape")
    check(set(policy["keys"]) == set(SUITES), "both registered families required")
    for name, encoded in policy["keys"].items():
        prefix, size, _ = SUITES[name]
        header = bytes.fromhex(prefix)
        key = decode(encoded, len(header) + size)
        check(key.startswith(header) and encoded not in seen, "wrong key family or reused key")
        seen.add(encoded)


def verify(policy, signatures, message):
    check(set(signatures) == set(SUITES), "incomplete signature")
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        (folder / "message").write_bytes(message)
        for name, (prefix, size, length) in SUITES.items():
            key = decode(policy["keys"][name], len(bytes.fromhex(prefix)) + size)
            (folder / "key").write_bytes(key)
            (folder / "signature").write_bytes(decode(signatures[name], length))
            result = subprocess.run(
                ["openssl", "pkeyutl", "-verify", "-rawin", "-pkeyopt",
                 "context-string:CRYPTOGENESIS-v1", "-pubin", "-keyform", "DER",
                 "-inkey", "key", "-sigfile", "signature", "-in", "message"],
                cwd=folder, capture_output=True, timeout=20)
            check(result.returncode == 0, "signature verification failed")


def quorum(votes, body):
    check(body and 3 * len(set(votes) & set(body)) > 2 * len(body), "full-roster quorum")


def certified(record, validators, origin, parent, height):
    block = record["block"]
    body, votes = block["body"], block["certificate"]
    check(set(block) == {"body", "certificate"}, "block fields")
    same(body, dict(protocol=1, chain_id=origin, parent_hash=parent, height=height, epoch=0,
                    transactions=body["transactions"], state_root=body["state_root"]),
         "invalid predecessor or header")
    check(type(body["transactions"]) is list and len(body["transactions"]) == 1, "one decision or transfer per block")
    block_hash = digest("block", body)
    same(record["receipt"], dict(height=height, block_hash=block_hash,
                                 state_root=body["state_root"], transactions=1), "receipt")
    quorum(votes, validators)
    for role, signatures in votes.items():
        verify(validators[role], signatures, b"CRYPTOGENESIS/finality/v1\0" + raw(body))
    return block_hash, body["transactions"][0]


OPENING = {
    "frontier": 500_000_000, "security": 200_000_000, "ecosystem": 150_000_000,
    "treasury": 97_800_000, "personal": 52_200_000, "provider": 0, "fees": 0,
}
PURPOSE = dict(frontier="discovery", security="operations", ecosystem="builders", treasury="continuity")
REVIEW = {"review1", "review2", "review3", "review4"}
EDITION = "7b55d73ee082ad6fa95fc05280b81396d06e9c6b2e6a5b9045296488e3d788d9"


FIELDS = {
    "appoint": "seat control policy evidence eligible voluntary conflict",
    "constitute": "", "terminate": "", "strategy": "direction", "create": "office purpose",
    "assign": "office control policy", "veto": "id", "revoke": "id",
    "mandate": "id office payer purpose recipient limit cap until report exit",
    "order": "id claim amount fee recipient purpose", "execute": "claim", "pay": "claim",
    "personal": "amount fee recipient", "incapacity": "case evidence disputed panels",
    "restore-office": "case evidence disputed panels policy",
    "restore-account": "case evidence disputed panels policy payer",
}


def signatures(record, policies, required, *panels):
    votes = record["signatures"]
    accepted = set(required)
    for panel in panels:
        quorum(votes, panel)
        check(not accepted.intersection(panel), "overlapping authority")
        accepted.update(set(votes).intersection(panel))
    check(set(votes) == accepted, "missing or out-of-scope authorization")
    content = record.get("body", record.get("instrument"))
    for role, proof in votes.items():
        verify(policies[role], proof, b"PD/TEST/1\0" + raw([role, content]))


def stock(state, accounts, validators):
    # Compare all native balances, nonces and custody policies and the static
    # validator set against the separate arithmetic and key succession record.
    same(state, dict(accounts=accounts, validators=validators, retired_families=["elliptic-curve"],
                     governance_nonce=0, epoch=0, pd=state["pd"]), "stock state")
    balances = [row["balance"] for row in accounts.values()]
    check(sum(balances) == 10**18 and min(balances) >= 0, "supply or overdraft")


def inventory(root):
    files = {p.name for p in root.iterdir() if p.name.isdecimal()}
    check(files and files == {str(i + 1) for i in range(len(files))}, "missing or extra heights")
    return len(files)


def decision(entry, pd, accounts, seen, terms):
    """Recompute authorizers and the affected fields from the signed predecessor."""
    body = entry["body"]
    op, data, height = body["action"], body["data"], body["height"]
    check(op in FIELDS and type(data) is dict and set(data) == set(FIELDS[op].split()), "action scope")
    for name in {"limit", "cap", "until", "fee", "amount"} & set(data):
        check(type(data[name]) is int and 0 < data[name] < 2**63, "amount or height")
    identifiers = {"seat", "office", "control", "direction", "id", "claim"}
    if op == "appoint":
        identifiers.add("evidence")
    for name in identifiers & set(data):
        check(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}", data[name]), "identifier")
    seats, mode = pd["seats"], pd["mode"]
    roles = {**pd["roles"], **{k: v["policy"] for k, v in accounts.items()},
             **{k: v["policy"] for k, v in seats.items()}}
    mandates, claims, offices = pd["mandates"], pd["claims"], pd["offices"]
    recovery = pd["recovery"]
    check(set(entry["signatures"]).isdisjoint(recovery["frozen"]), "frozen custody")
    if op in {"appoint", "assign"}:
        current = {r["control"] for r in [*offices.values(), *seats.values()]}
        check(data["control"] not in current | set(pd["roles"]) | set(accounts) | {"v1", "v2", "v3", "v4"},
              "shared declared control")
    if not recovery["active"]:
        check("founder" not in entry["signatures"], "Founder unavailable")

    def approval(*names, groups=()):
        signatures(entry, roles, names, *groups)

    def protected(*named):
        check(mode == "G" or mode == "B" and height <= terms["expiry"], "institutional hold")
        approval("founder", "operator", *named, groups=(REVIEW, seats) if mode == "G" else (REVIEW,))

    def retire_pending(affected):
        for row in claims.values():
            if row["status"] == "approved" and row["order"]["id"] in affected:
                row["status"] = "void"

    expired = {i for i, m in mandates.items() if height > m["terms"]["until"]}
    retire_pending(expired)
    for mid in expired:
        mandates[mid]["revoked"] = True
    if mode == "B" and height > terms["expiry"]:
        retire_pending(mandates)
        pd["mode"] = mode = "hold"
        pd["epoch"] += 1

    def debit(who, order):
        value = order["amount"]
        check(type(value) is int and value > 0 and order["fee"] == 9
              and order["recipient"] == "provider" and who not in recovery["frozen"], "debit")
        accounts[who]["balance"] -= value + 9
        accounts[who]["nonce"] += 1
        accounts["fees"]["balance"] += 9
        accounts["provider"]["balance"] += value

    if op in {"appoint", "constitute", "terminate"}:
        if op == "appoint":
            check(re.fullmatch(r"gov[1-9][0-9]*", data["seat"]) and data["seat"] not in roles
                  and data["eligible"] is data["voluntary"] is True
                  and data["conflict"] is False and data["evidence"], "ineligible addition")
            register(seen, data["policy"])
            roles["accept"] = data["policy"]
            approval("founder", "accept", groups=(REVIEW,))
            seats[data["seat"]] = dict(policy=data["policy"], control=data["control"])
        elif op == "constitute":
            check(not data and mode != "G" and len(seats) >= terms["opening"], "readiness")
            approval("operator", groups=(REVIEW, seats))
            pd["mode"] = "G"
        else:
            check(not data and mode == "B", "inactive founding mandate")
            approval("founder")
            pd["mode"] = "hold"
        retire_pending(mandates)
        pd["epoch"] += 1
    elif op == "strategy":
        approval("founder")
        pd["direction"] = data["direction"]
    elif op == "create":
        check(data["office"] not in offices and data["purpose"] in PURPOSE.values(), "office scope")
        protected()
        offices[data["office"]] = dict(purpose=data["purpose"], policy=None, control=None, generation=0)
    elif op == "assign":
        name = data["office"]
        office = offices[name]
        register(seen, data["policy"])
        roles["accept"] = data["policy"]
        if office["policy"] is None:
            protected("accept")
        else:
            roles["holder"] = office["policy"]
            protected("accept", "holder")
            replaced = {i for i, m in mandates.items() if m["terms"]["office"] == name}
            for mid in replaced:
                mandates[mid]["revoked"] = True
            retire_pending(replaced)
        office.update(policy=data["policy"], control=data["control"], generation=office["generation"] + 1)
    elif op == "mandate":
        office = offices[data["office"]]
        check(data["id"] not in mandates and data["recipient"] == "provider"
              and data["purpose"] == office["purpose"] == PURPOSE[data["payer"]]
              and 9 < data["limit"] <= data["cap"] and data["until"] > height
              and data["report"] == "certified-receipt" and data["exit"] == "preserve-earned", "mandate bounds")
        roles["holder"] = office["policy"]
        protected(data["payer"], "provider", "holder")
        mandates[data["id"]] = dict(terms=data, generation=office["generation"], used=0,
                                     revoked=False, veto=False)
    elif op in {"revoke", "veto"}:
        target = mandates[data["id"]]
        check(not target["revoked"] and not (op == "veto" and target["veto"]), "already retired")
        if op == "veto":
            approval("founder")
            target["veto"] = True
        else:
            protected(target["terms"]["payer"])
            target["revoked"] = True
        retire_pending({data["id"]})
    elif op in {"order", "execute", "pay"}:
        ref = data["claim"]
        order = data if op == "order" else claims[ref]["order"]
        mid = order["id"]
        mandate = mandates[mid]
        scope = mandate["terms"]
        payer = scope["payer"]
        office = offices[scope["office"]]
        roles["holder"] = office["policy"]
        if op != "pay":
            check(not mandate["veto"] and not mandate["revoked"] and height <= scope["until"]
                  and mandate["generation"] == office["generation"], "retired grant")
        if op == "order":
            check(ref not in claims and mode in {"B", "G"} and payer not in recovery["frozen"],
                  "unavailable authorization")
            check(order["recipient"] == scope["recipient"] and order["purpose"] == scope["purpose"]
                  and order["fee"] == 9 and type(order["amount"]) is int
                  and 0 < order["amount"] <= scope["limit"] - 9, "outside mandate")
            if mode == "B":
                check(height <= terms["expiry"], "expired founding authority")
                approval("holder", "provider", payer, "founder", groups=(REVIEW,))
            else:
                approval("holder", "provider", payer, groups=(REVIEW, seats))
            claims[ref] = dict(order=order, mode=mode, epoch=pd["epoch"],
                               generation=office["generation"], status="approved")
        elif op == "execute":
            check(claims[ref]["status"] == "approved" and claims[ref]["epoch"] == pd["epoch"]
                  and claims[ref]["mode"] == mode and claims[ref]["generation"] == office["generation"],
                  "obsolete approval")
            check(mode == "G" or height <= terms["expiry"], "expired execution")
            approval("holder", "operator")
            pd["queue"][payer].append(ref)
            claims[ref]["status"] = "due"
        else:
            check(claims[ref]["status"] == "due", "amount not payable")
            check(mode == "G" or mode == claims[ref]["mode"] == "B" and height <= terms["expiry"],
                  "inactive institutional approval")
            check(mode == "G" or height <= scope["until"], "expired permission")
            check(pd["queue"][payer] and pd["queue"][payer].pop(0) == ref, "unpaid senior claim")
            approval("operator", payer, groups=(seats,) if mode == "G" else ())
            debit(payer, order)
            claims[ref]["status"] = "paid"
    elif op == "personal":
        approval("personal")
        debit("personal", data)
    else:
        restore(op, data, pd, accounts, seen, roles, approval, height)
        if op == "incapacity":
            retire_pending(mandates)

    # Reconcile material commitments, including accrued but unpaid service.
    reserved = Counter()
    gross = Counter()
    for row in claims.values():
        if row["status"] == "void":
            continue
        order = row["order"]
        value = order["amount"] + order["fee"]
        gross[order["id"]] += value
        if row["status"] != "paid":
            reserved[mandates[order["id"]]["terms"]["payer"]] += value
    capacity = 0
    for identifier, mandate in mandates.items():
        check(gross[identifier] <= mandate["terms"]["cap"], "cumulative spending limit")
        mandate["used"] = gross[identifier]
        if not (mandate["revoked"] or mandate["veto"]):
            unused = mandate["terms"]["cap"] - gross[identifier]
            capacity += unused
            reserved[mandate["terms"]["payer"]] += unused
    check(sum(gross.values()) + capacity <= terms["budget"], "aggregate exposure")
    for payer, value in reserved.items():
        check(value <= accounts[payer]["balance"], "unfunded claim")
    pd["used_keys"] = sorted(sha256(k.encode("ascii")).hexdigest() for k in seen)


def restore(op, data, pd, accounts, seen, roles, approval, height):
    mode, seats, case = pd["mode"], pd["seats"], pd["recovery"]
    check(mode in {"B", "hold", "G"} and data["disputed"] is False, "unavailable recovery")
    check(op in {"incapacity", "restore-office", "restore-account"}, "unknown action")
    payer, policy = data.get("payer"), data.get("policy")
    check(data["evidence"] == digest("pd-findings", [data["case"], height, op, payer, policy]),
          "event evidence binding")
    needed = ["identity", "witness"]
    if mode != "G":
        check(op != "restore-account" and data["panels"] == sorted(set(data["panels"])), "panel register")
        panels = [{f"{p}{n}" for n in range(1, 5)} for p in ("cert", "confirm")]
        for body in panels:
            quorum(data["panels"], body)
        check(set(data["panels"]) <= set.union(*panels), "unknown confirmation role")
        needed.extend(data["panels"])
    else:
        check(data["panels"] == [], "ordinary confirmation")
    if op == "incapacity":
        check(case["active"] and ("G" if mode == "G" else "B") not in case["used"] and not case["frozen"], "loss profile")
        frozen = [*PURPOSE, "personal"] if mode == "G" else []
        ref = digest("pd-loss", [mode, height, roles["founder"], frozen])
        check(data["case"] == ref, "loss record")
        needed.append("steward")
        case.update(active=False, case=ref, until=height + 16, frozen=frozen)
        case["used"].append("G" if mode == "G" else "B")
    else:
        check(case["case"] == data["case"], "wrong recovery case")
        if op == "restore-office":
            check(not case["active"] and height <= case["until"], "office was not recoverable")
            pd["roles"]["founder"] = policy
            case["active"] = True
        else:
            check(payer in case["frozen"], "custody already active")
            if payer != "personal":
                check(case["active"], "missing strategic direction")
                needed.extend(["founder", "operator"])
            needed.append("backup-" + payer)
            case["frozen"].remove(payer)
            accounts[payer]["policy"] = policy
        register(seen, policy, roles[payer or "founder"]["version"] + 1)
        roles["proof"] = policy
        needed.append("proof")
    approval(*needed, groups=(REVIEW, seats) if mode == "G" else (REVIEW,))


def audit(root, origin, tip):
    """Authenticate a full, contiguous prefix ending at the pinned tip."""
    root = Path(root)
    document = read(root / "origin")
    x = document["instrument"]
    check(set(document) == {"instrument", "signatures"} and digest("instrument-pd", x) == origin,
          "origin pin")
    g = x["genesis"]
    check(x["edition"] == EDITION and g["launch_profile"] == "pq-only-valueless-v1"
          and g["retirement_rule"] == "survivors-v1", "edition or profile")
    check(x["profile"] == g["name"] and g["name"] in {"constitutional-test", "financial-design-shadow-test"}
          and x["amendment"] == "1e9d276ce9366b716ffa3215a97159d112e4d703a9138ea0f6d20d97efeebbdf", "unrecognized instrument")
    check(set(x) == {"edition", "profile", "amendment", "genesis", "build", "roles", "terms"}
          and x["build"] and all(re.fullmatch(r"[a-f0-9]{64}", v) for v in x["build"].values()),
          "instrument fields")
    same(x["terms"],
         dict(founder="Vincent Boucher", unit="valueless-TEST", opening=4, expiry=80, budget=2000,
              fee=9, purposes=PURPOSE, recipient="provider",
              authority=["create", "assign", "mandate", "revoke", "order"],
              appointment="unpaid-voluntary-additive-8.6-until-lawful-exit",
              delegation="exact-invoice-only-no-subdelegation",
              priority="fully-reserved-first-earned-first-paid-per-payer",
              recovery="same-holder-only", control="one-fixture-operator-no-field-independence",
              status="unsigned-review-no-activation"), "founding scope")
    required = {"founder", "operator", "identity", "witness", "steward"} | REVIEW
    required.update("backup-" + payer for payer in (*PURPOSE, "personal"))
    required.update(f"{prefix}{i}" for prefix in ("cert", "confirm") for i in range(1, 5))
    check(set(x["roles"]) == required, "role register")
    validators = g["validators"]
    check(set(validators) == {"v1", "v2", "v3", "v4"}, "validator roster")
    same(g, dict(name=x["profile"], protocol=1, retirement_rule="survivors-v1",
                 launch_profile="pq-only-valueless-v1", validators=validators, accounts=g["accounts"]),
         "unexpected genesis field")
    check(all(set(row) == {"balance", "policy"} for row in g["accounts"].values()), "account fields")
    accounts = {n: dict(row, nonce=0) for n, row in g["accounts"].items()}
    same({k: a["balance"] for k, a in accounts.items()}, {k: v*10**9 for k, v in OPENING.items()},
         "opening allocations")
    policies = {k: a["policy"] for k, a in accounts.items()}
    check(not (set(policies) & set(x["roles"])), "overlapping roles")
    policies.update(x["roles"])
    seen = set()
    for policy in [*policies.values(), *validators.values()]:
        register(seen, policy)
    signatures(document, policies, (set(x["roles"]) - REVIEW) | set(PURPOSE) | {"personal"}, REVIEW)
    pd = dict(roles=dict(x["roles"]), seats={}, mode="B", epoch=0, direction="founding",
              offices={}, mandates={}, claims={}, queue={p: [] for p in PURPOSE},
              recovery=dict(active=True, frozen=[], case=None, until=0, used=[]))
    parent, count = origin, inventory(root)
    events = Counter()
    rekeys = {}
    for height in range(1, count + 1):
        record = read(root / str(height))
        check(set(record) == {"block", "receipt", "state"}, "record fields")
        block_hash, tx = certified(record, validators, origin, parent, height)
        state = record["state"]
        check(digest("state", state) == record["receipt"]["state_root"], "state root")
        check(set(tx) == {"body", "signatures"}, "transaction fields")
        action, data = tx["body"]["action"], tx["body"]["data"]
        authorization = {
            "create": "F+" + pd["mode"], "assign": "F+" + pd["mode"],
            "mandate": "F+" + pd["mode"], "revoke": "F+" + pd["mode"],
            "appoint": "F", "strategy": "F", "veto": "F", "terminate": "F",
            "order": pd["mode"], "constitute": "readiness", "execute": "execution",
            "pay": "G" if pd["mode"] == "G" else "exact-prior-B", "personal": "owner",
        }.get(action, "G-confirmation" if pd["mode"] == "G" else "two-panels")
        same(tx["body"], dict(capacity=authorization, kind="pd", origin=origin, parent=parent, height=height, mode=pd["mode"],
                              epoch=pd["epoch"], action=action, data=data), "stale decision")
        decision(tx, pd, accounts, seen, x["terms"])
        stock(state, accounts, validators)
        same(state["pd"], pd, f"authority projection at height {height}")
        events[action] += 1
        if action == "restore-account":
            rekeys[data["payer"]] = height
        parent = block_hash
    check(parent == tip, "terminal pin")
    return dict(height=count, origin=origin, tip=parent, mode=pd["mode"], epoch=pd["epoch"],
                governors=len(pd["seats"]), accounts={k: v["balance"] for k, v in accounts.items()},
                rekeys=rekeys, events=dict(events), claims={i: c["status"] for i, c in pd["claims"].items()},
                supply=10**18, profile=x["profile"], amendment=x["amendment"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("origin")
    parser.add_argument("tip")
    args = parser.parse_args()
    print(json.dumps(audit(args.directory, args.origin, args.tip), sort_keys=True, indent=2))
