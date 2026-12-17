"""Generate a separate native, valueless TEST history for size qualification only.
All temporary TEST roles share a process. No signing material is persisted.
This fixture generator must stay out of the observer distribution.
"""
from concurrent.futures import ThreadPoolExecutor
import sys
import time
from pathlib import Path

from port import LabWallet, SEATS, policy, fresh, wallet, ledger, c, submission, transaction_id, digest
from proof_mirror import raw, cid, require, publish, LIMIT
from qualification.unified_network import SUSTAINED_SEAL_FORMAT
from qualification.unified_rules import Routes
from qualification.distributed_peer import leader, signed_message


def generate(out, count):
    out.mkdir(mode=0o700)
    started = time.monotonic()
    validators = {n: fresh() for n in SEATS}
    lab = LabWallet({n: policy(k) for n, k in validators.items()})
    profile = {k: v for k, v in lab.profile().items() if k not in ('seals', 'checkpoints')}

    def put(value):
        data = raw(value)
        require(len(data) <= LIMIT, 'Object bound')
        key = cid(data)
        publish(out/key, data)
        return key

    profile_id = put(profile)
    previous = None
    with ThreadPoolExecutor(max_workers=8) as pool:
        for height in range(1, count+1):
            item = lab.pay('sponsor', 'recipient', 1)
            body = lab.current.prepare_block([item])
            rules = Routes(lab.current, [body], prepared_timeouts=True)
            selected = ledger.block_id(body)
            proposer = leader(SEATS, 0, height)
            packet = dict(kind='proposal', round=0, prior=-1, proposal=selected, validator=proposer)
            propose = pool.submit(wallet.sign_message, c, validators[proposer], signed_message(rules, packet))
            signatures = {}
            for phase in ('prevote', 'precommit', 'application'):
                message = ledger.block_message(body) if phase == 'application' else signed_message(
                    rules, dict(kind=phase, round=0, proposal=selected))
                signatures[phase] = {n: pool.submit(wallet.sign_message, c, validators[n], message)
                                     for n in SEATS[:3]}
            signed = {phase: {n: f.result() for n, f in jobs.items()} for phase, jobs in signatures.items()}
            seal = dict(format=SUSTAINED_SEAL_FORMAT, candidates=[body], anchor=rules.anchor,
                        lock_observations=[], timeouts=[], prior_prevotes=None,
                        proposal=dict(packet, signatures=propose.result()),
                        native_block=dict(body=body, certificate=signed['application']))
            for phase in ('prevote', 'precommit'):
                seal[phase+'s'] = dict(phase=phase, round=0, proposal=selected, signatures=signed[phase])
            checkpoint = lab.advance(seal)
            tx = transaction_id(item)
            packet = submission.browser_settlement(lab.current, checkpoint, lambda h: body, tx, height,
                                                   at_unix=checkpoint['statement']['issued_at'])
            row = dict(seals=put(seal), checkpoints=put(checkpoint),
                       receipts=put([dict(packet=packet, certificate=signed['application'])]))
            chunk = dict(schema='node-native-chunk-1', profile=profile_id, height=height,
                         previous=previous, **row)
            previous = put(chunk)
            if height == 1:
                v1 = dict(schema='join-native-history-1', profile=profile_id, **{k:[v] for k,v in row.items()})
                pins = dict(chain=profile['chain'], pin=profile['pin'], height=1, head=digest(checkpoint),
                            cid=put(v1), tip=lab.current.tip)
                publish(out/'pins.json', raw(pins))
            if height <= 2 or height % 32 == 0 or height >= 510:
                target = dict(schema='node-native-target-1', chain=profile['chain'], first=pins['cid'],
                              height=height, root=previous, tip=lab.current.tip)
                publish(out/('target-%d.json' % height), raw(target))
                print(height, round(time.monotonic()-started, 3), previous, tx, row['receipts'], flush=True)


if __name__ == '__main__':
    generate(Path(sys.argv[1]), int(sys.argv[2]))
