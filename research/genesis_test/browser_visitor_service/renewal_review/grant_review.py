"""Read-only LIGHT reconciliation exercise for immutable disposable public inputs.

Call only with an independently measured native port and external pins. A digest
does not authenticate its source. The test projection contains hashes of BLOBs
and claims, never the databases. This module cannot open files, sign or issue
requests. Absence, uncertainty and mismatches never authorize another grant.
"""
from hashlib import sha256
import re
from time import time


def need(condition):
    if not condition:
        raise ValueError("grant evidence incomplete or inconsistent")


def sha(raw):
    return sha256(raw).hexdigest()


def exact(port, raw):
    need(type(raw) is bytes and 0 < len(raw) <= 2 << 20)
    value = port.loads(raw)
    need(port.canonical(value) == raw)
    return value


def _review(port, frozen, commitments, pins, earlier, retained):
    start = int(time())
    authority = exact(port, pins)
    need(type(authority) is dict and set(authority) == {"chain", "pin", "height", "tip", "head", "state", "floor",
                             "floor_state", "floor_head", "sponsor", "policy", "request", "snapshot", "earlier"})
    for key in ("head", "floor_head", "sponsor", "policy", "request", "snapshot"):
        need(re.fullmatch("[a-f0-9]{64}", authority[key]))
    height = authority["height"]
    need(type(height) is int and 5 <= height <= 128)
    snap = exact(port, commitments)
    need(type(snap) is dict and sha(commitments) == authority["snapshot"])
    # Commitments cover all rows, including unrelated payments and pending
    # nonces. Do not filter the projection down to the target wallet.
    need(type(frozen) is tuple and len(frozen) == 4)
    profile, *parts = frozen
    header = exact(port, profile)
    need(type(header) is dict and set(header) == {"genesis", "chain", "pin", "policy"})
    need(all(type(part) is tuple and len(part) == height for part in parts))
    need(all(type(x) is bytes and 0 < len(x) <= 3 << 20 for part in parts for x in part))
    need(sum(len(x) for part in parts for x in part) + len(profile) <= 32 << 20)
    names = ("seals", "receipts", "checkpoints")
    data = port.decode_parts(dict(profile=profile, **dict(zip(names, parts, strict=True))))
    for key, originals in zip(names, parts, strict=True):
        need(all(port.canonical(x, max_bytes=3 << 20) == raw
                 for x, raw in zip(data[key], originals, strict=True)))
    chain, pin = authority["chain"], authority["pin"]
    need(data["chain"] == chain and data["pin"] == pin)
    need(len(data["receipts"]) == height and len(data["checkpoints"]) == height)
    policy = data["policy"]
    port.history.require_dual_family_witnesses(policy)
    need(policy["witness_threshold"] == 2 and len(policy["witnesses"]) == 3)
    cps = data["checkpoints"]
    need(port.digest(cps[4]) == authority["floor_head"] and
         cps[4]["statement"]["block_id"] == authority["floor"] and
         cps[4]["statement"]["state_root"] == authority["floor_state"])
    need(port.digest(cps[-1]) == authority["head"] and
         cps[-1]["statement"]["issued_at"] <= start < cps[-1]["statement"]["valid_until"])
    # Native replay verifies every block and both signature families, applies
    # every transition, and recomputes every submitted receipt commitment.
    reader = port.Reader(data, authority)
    head, rows = reader.current, reader.rows
    need(head.state_commitment() == authority["state"] and head.height == height)
    need(head.genesis["native_asset"] == dict(symbol="TEST", decimals=0) and
         head.genesis["native_fees"] == dict(collector="fees", registration=14, transfer=9))
    need(port.digest(head.state["accounts"]["sponsor"]["policy"]) == authority["sponsor"])
    need(rows[4]["accounts"]["sponsor"] == [9571, 2])
    tranche = dict(sponsor="sponsor", amount=25, fee=14, first_nonce=2, max_grants=100, reserve=5671)
    scope = port.digest(dict(profile="community-00001-public-h5-v1", chain=chain, floor_height=5,
                             floor_tip=authority["floor"], sponsor_policy_sha256=authority["sponsor"],
                             witness_policy_pin=pin, tranche=tranche, ttl_blocks=12))
    expected = dict(schema="light-test-grant-projection/1", public_scope=[[chain, scope]],
                    starter_tranche=[[chain, port.digest(dict(chain=chain, **tranche))]],
                    grant_nonce=[], journal=[], reservations=[], claims=[])

    def claim(kind, number, subject):
        value = dict(scope=scope, kind=kind, slot=str(number), ref=port.digest(subject))
        expected["claims"].append([f"{kind}-{number}.claim", port.digest(value)])

    # Pre-H6 claims are a separate, independently pinned inventory. No
    # sponsor or block claim can be absorbed into that historical set.
    need(type(earlier) is bytes and sha(earlier)==authority["earlier"])
    baseline = exact(port, earlier)
    need(type(baseline) is list and sorted(baseline)==baseline)
    known = set()
    for name, digest in baseline:
        need(re.fullmatch(r"(?:window|renew)-[0-9a-f]{64}[.]claim", name) and
             re.fullmatch("[0-9a-f]{64}", digest) and name not in known)
        known.add(name)
    need(all("window-"+n[6:] in known for n in known if n.startswith("renew-")))
    expected["claims"].extend(baseline)

    # A durable block claim binds the *initial* statement. A new witness
    # lease is a separate event and must never cause a claim to be rewritten.
    # Each tuple gives height, renewal window and the previous signed bundle.
    need(type(retained) is tuple and len(retained) <= 512)
    extensions = {}
    size = 0
    for record in retained:
        need(type(record) is tuple and len(record)==3)
        h, run, raw = record
        need(type(h) is int and 6 <= h <= height and type(raw) is bytes)
        size += len(raw)
        need(size <= 32 << 20 and re.fullmatch("[0-9a-f]{64}", run))
        name = "window-"+run+".claim"
        need(name not in known)
        known.add(name)
        window = dict(scope=scope,kind="window",slot=run,ref=scope)
        expected["claims"].append([name,port.digest(window)])
        extensions.setdefault(h,[]).append((run,exact(port,raw)))

    def original_statement(h, cp):
        # Bind the entire series to the same block/state accepted by replay.
        events = extensions.get(h,[])
        series = [prior for run,prior in events]+[cp]
        anchor = None
        for i,bundle in enumerate(series):
            statement = bundle["statement"]
            need(len(bundle["approvals"])==2 and
                 statement==dict(cp["statement"],issued_at=statement["issued_at"],
                                 valid_until=statement["valid_until"]))
            if i:
                prev = series[i-1]["statement"]
                need(prev["issued_at"] < statement["issued_at"] < prev["valid_until"] <
                     statement["valid_until"])
                claim("renew",events[i-1][0],statement)
            else:
                need(statement["issued_at"] >= cps[h-2]["statement"]["issued_at"])
            anchor,_ = port.history.authenticate(policy,pin,bundle,at_unix=statement["issued_at"],
                                                 minimum_height=h,previous=anchor,backend=port.c)
        return series[0]["statement"]

    found = []
    next_nonce = 2
    for h, (seal, cp, row) in enumerate(zip(data["seals"], cps, rows, strict=True), 1):
        need(len(row["validators"]) == 4 and len(row["certificate"]) >= 3 and
             sum(v[0] for v in row["accounts"].values()) == 10000)
        if h <= 5:
            continue
        original = original_statement(h, cp)
        claim("block", h, original)
        item, = seal["native_block"]["body"]["transactions"]
        txid = port.transaction_id(item)
        need(row["ids"] == [txid] and len(row["settlements"]) == 1)
        body = item["body"]
        actor, nonce, payload = body["actor"], body["nonce"], body["payload"]
        if body["kind"] == "transfer":
            need(re.fullmatch("wallet-[a-f0-9]{40}", actor) and payload["fee"] == 9)
            slot, intent = f"pay:{actor}:{nonce}", txid
        else:
            account = payload["account"]
            wallet = port.digest(payload["policy"])
            need(body["kind"] == "sponsor_account" and actor == "sponsor" and
                 nonce == next_nonce and next_nonce < 102 and
                 account == "wallet-" + wallet[:40] and payload["amount"] == 25 and payload["fee"] == 14)
            request = dict(body=body, proof=item["proof"])
            request_hash = port.digest(request)
            claim("sponsor", nonce, body)
            expected["grant_nonce"].append([chain, actor, nonce, txid])
            reserved = snap["reservations"][next_nonce-2]
            accepted = reserved[3]
            need(type(accepted) is int and
                 cps[h-2]["statement"]["issued_at"] <= accepted <= original["issued_at"])
            expected["reservations"].append([nonce, account, request_hash, accepted])
            intent = port.digest(dict(**request, sponsor=actor, amount=25, max_grants=102, ttl_blocks=12))
            slot = "grant:" + account
            if wallet == authority["policy"] or request_hash == authority["request"]:
                need(wallet == authority["policy"] and request_hash == authority["request"])
                found.append(dict(height=h, id=txid, settlement=row["settlements"][0],
                                  amount=25, fee=14, nonce=nonce))
            next_nonce += 1
        expected["journal"].append([chain, slot, intent, txid, port.digest(item)])
    expected["claims"].sort()
    expected["journal"].sort()
    need(port.canonical(expected) == commitments and
         head.state["accounts"]["sponsor"]["nonce"] == next_nonce and len(found) == 1)
    end = int(time())
    need(end >= start)
    port.history.authenticate(policy, pin, cps[-1], at_unix=end, minimum_height=height, backend=port.c)
    return dict(status="disposable-match", retry=False, live=False, receipt=found[0])


def review(port, frozen, commitments, pins, *, earlier=b"[]", retained=()):
    """No negative inference from a partial, stale or conflicting snapshot."""
    try:
        return _review(port, frozen, commitments, pins, earlier, retained)
    except (ValueError, TypeError, LookupError, AttributeError, ArithmeticError, RuntimeError, OSError):
        return dict(status="hold", retry=False, live=False)
