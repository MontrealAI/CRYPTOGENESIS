"""Single disposable sponsor and four local TEST seats. Only stdio to the test driver."""
import json
import sys
import exercise as lab

if not __debug__:
    raise RuntimeError("Assertions required")


def state():
    blob = lab.parts()
    print(json.dumps(dict(payload=blob, pins=lab.pins, tip=lab.fixture.ledger.tip,
                          ids=[lab.submission.transaction_id(item)
                               for item in lab.fixture.seals[-1]["native_block"]["body"]["transactions"]])),
          flush=True)


state()
roster = None
payments = []
for line in sys.stdin:
    request = json.loads(line)
    if request["kind"] == "enroll":
        assert roster is None
        roster = [(x["account"], x["policy"]) for x in request["public"]]
        assert len(roster) == 2 and roster[0][0] != roster[1][0]
        state()
        continue
    assert roster
    if request["kind"] == "grant":
        assert len(lab.rows) in (1, 2)
        body, proof = request["body"], request["proof"]
        msg = lab.checked_message(lab.fixture.ledger, lab.pins["chain"], roster, body, proof)
        item = lab.ledger.envelope(body, lab.wallet.sign_message(lab.crypto, lab.keys["sponsor"], msg),
                                   proof=proof)
    else:
        assert request["kind"] == "payment" and len(lab.rows) in (3, 4)
        item = json.loads(request["wire"])
        assert lab.canonical(item).decode() == request["wire"]
        payments.append(lab.submission.transaction_id(item))
    lab.rows.append(lab.include(item))
    for i, txid in enumerate(payments):
        proof = lab.port.payment_receipt(lab.parts(), lab.pins, txid)
        assert proof["id"] == txid and proof["height"] == i + 4 and proof["signed"] == 3
        assert proof["sender"] == roster[i][0] and proof["to"] == roster[1-i][0]
        assert proof["fee"] == 9 and proof["amount"] == (7, 5)[i]
    if len(payments) == 2:
        balances = lab.snapshot()["rows"][-1]["accounts"]
        assert [balances[name] for name, _ in roster] == [[89, 1], [93, 1]]
        assert sum(v[0] for v in balances.values()) == 10000
    state()
assert len(set(payments)) == 2
