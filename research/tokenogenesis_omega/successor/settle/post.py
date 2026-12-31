"""Read-only post-H7 boundary test. No signing, submission or extension."""
from pathlib import Path
import json
import sys
import subprocess
from tempfile import TemporaryDirectory
from cryptogenesis.certified_fees import certified_transaction_fee
from meter import Reservations, P
from verify import read, need, SOURCE


def recovered(root):
    seq = read(root)
    need(len(seq) == 7)
    head, packet = seq[-1]
    need(packet['body']['payload']['fee_sponsor']['account'] == P)
    spent = certified_transaction_fee(packet, head.state, head.height)
    need(spent == 10)
    need(seq[-2][0].state['accounts'][P]['balance'] - head.state['accounts'][P]['balance'] == spent)
    t = head.transaction('transfer', P, dict(to='worker-0', amount=1), valid_for=1)
    need(t['payload']['fee'] == 2)
    with TemporaryDirectory() as td:
        db = Path(td) / 'restored.sqlite'
        def admit(cap, prior):
            return Reservations(db, head, spent, cap, signed_through=prior).reserve(t)
        outcomes = [admit(12, 8), admit(11, 7), admit(12, 7), admit(12, 7)]
    need(outcomes == ['UNRESOLVED', 'OVER_CAP', 'RESERVED', 'BUSY'])
    return dict(certified_through=7, spender=P, net=spent, projected_fee=2,
                unresolved=outcomes[0], cap11=outcomes[1], cap12=outcomes[2],
                duplicate=outcomes[3], signed=False, submitted=False)


if __name__ == '__main__':
    need(subprocess.check_output(['git','rev-parse','HEAD'], text=True).strip() == SOURCE)
    print(json.dumps(recovered(Path(sys.argv[1])), indent=2, sort_keys=True))
