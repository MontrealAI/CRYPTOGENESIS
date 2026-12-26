"""Call exercise(funded) with authenticated certified_funded_floor output only."""
from types import SimpleNamespace
from copy import deepcopy
from unittest import TestCase
from unittest.mock import Mock
from cryptogenesis.submission import transaction_id
from fresh_h45_receipts import check_accounts, scope, digest, registration, check_floor
from fresh_h45_seat import FreshSeat


def exercise(funded):
    t = TestCase()
    head = check_floor(funded)
    policy = scope(funded,1)
    t.assertEqual((policy["first_nonce"],policy["grants"],policy["amount"]),(1,1,100))
    seal = funded["seal"]
    tx = seal["native_block"]["body"]["transactions"][0]
    grant = digest(dict(body=tx["body"],proof=tx["proof"]))
    with t.assertRaises(ValueError):
        registration(funded,seal,transaction_id(tx),grant,1)
    seat = FreshSeat.__new__(FreshSeat)
    seat.phase,seat.funded,seat.parent,seat.ttl = "admit",funded,head,1
    seat._writable,seat.io = Mock(),Mock()
    seat.observe_phase = lambda height: dict(txid=transaction_id(tx),parent=head.tip,grant_id=grant)
    with t.assertRaises(ValueError):
        seat.call("admit",tx,remaining=1)
    seat.io.call.assert_not_called()
    t.assertEqual(seat.phase,"hold")
    old = funded["grant_account"]
    new = "wallet-fixture"
    four = SimpleNamespace(height=4,chain_id=head.chain_id,state=deepcopy(head.state))
    a = four.state["accounts"]
    a[new] = dict(balance=100,nonce=0)
    a["sponsor"].update(balance=9571,nonce=2)
    a["fees"]["balance"] += 14
    check_accounts(head,four,{"sponsor":(-114,1),"fees":(14,0)},new)
    five = deepcopy(four)
    five.height = 5
    b = five.state["accounts"]
    b[new].update(balance=84,nonce=1)
    b["alice"]["balance"] += 7
    b["fees"]["balance"] += 9
    changes = {new:(-16,1),"alice":(7,0),"fees":(9,0)}
    check_accounts(four,five,changes)
    b[old]["balance"] -= 1
    b[new]["balance"] += 1
    with t.assertRaises(ValueError):
        check_accounts(four,five,changes)
    print("H3 sponsor slot, original replay refusal, seat hold and synthetic H4/H5 deltas PASS")
