"""Disposable native TEST quorum. Run inside a fresh temporary directory only."""
import time
from pathlib import Path
from cryptogenesis import submission
from port import Seat, SEATS, LabWallet, policy, transaction_id
from proof_mirror import require
from proofs import retain


class Network:
    def __init__(self):
        self.seats = [Seat(name) for name in SEATS]
        self.bank = LabWallet({s.identity: policy(s.keys) for s in self.seats})
        self.doc = dict(self.bank.profile(), receipts=[])
        for seat in self.seats:
            seat.bind(self.doc)

    def certify(self, item):
        # Portal loss is independent of voter availability. Keep all four seats online.
        voters = self.seats
        for s in voters:
            s.start(item)
        time.sleep(.75)
        frames = []
        for _ in range(80):
            result = [s.step([f for j, f in enumerate(frames) if j != i]) for i, s in enumerate(voters)]
            frames = [r['frame'] for r in result]
            seal = next((r['seal'] for r in result if r['seal']), None)
            if seal:
                break
            time.sleep(.1)
        else:
            raise ValueError('Quorum unavailable')
        for s in voters:
            s.finish(seal)
        cp = self.bank.advance(seal)
        chain = self.bank.current
        block = seal['native_block']
        require(block['body']['transactions'] == [item] and all(
            s.ledger.tip == chain.tip for s in self.seats), 'Consensus divergence')
        packet = submission.browser_settlement(chain, cp, lambda h: block['body'],
                                               transaction_id(item), chain.height)
        self.doc['seals'].append(seal)
        self.doc['checkpoints'].append(cp)
        self.doc['receipts'].append([dict(packet=packet, certificate=block['certificate'])])
        self.anchor = retain(Path('survivor'), self.doc)
        return self.anchor

    def close(self):
        for seat in self.seats:
            if seat.db:
                seat.db.close()
            seat.store.close()
            seat.queue.close()
