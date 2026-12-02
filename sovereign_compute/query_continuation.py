"""Execute read-only Wasm composition in bounded pages over a single authenticated native snapshot."""

from argparse import ArgumentParser
from pathlib import Path
from cryptogenesis.codec import MAX_INT, canonical, digest
from cryptogenesis.ledger import LedgerError, _integer, _object
from cryptogenesis.wallet import read_json, write_json
from . import native, proof_bundle

SCHEMA = 'sovereign.readonly-composition.v1'
END = digest('sovereign-readonly-plan-end-v1', None)
PAGE_STEPS = 8


def step_link(step, following):
    _object(step, {'contract','code','epoch','operation','args','fuel','dependencies'}, 'composition step')
    _integer(step['contract'], 1, label='contract address')
    _integer(step['epoch'], 1, label='contract epoch')
    native.commitment(step['code'])
    suffix = step['args']
    if type(suffix) is not list or len(suffix) != 2:
        raise LedgerError('read-only composition appends two words to the previous result')
    native.invocation({'operation': step['operation'], 'args': [0, *suffix], 'fuel': step['fuel']})
    _object(step['dependencies'], label='composition dependency pins')
    if len(step['dependencies']) > native.MAX_DEPENDENCIES:
        raise LedgerError('composition dependency budget exceeded')
    native.commitment(following)
    return digest('sovereign-readonly-plan-link-v1', [step, following])


def _pins(chain):
    if (chain.compute_config() or {}).get('profile') != native.STRICT_PROFILE:
        raise LedgerError('read-only composition requires the isolated valueless strict runtime')
    return {'chain_id': chain.chain_id, 'height': chain.height, 'tip': chain.tip,
            'root': chain.state_commitment()}


def start(chain, plan_head, *, initial, max_fuel, max_steps):
    native.commitment(plan_head)
    _integer(max_steps, 1, label='mission step budget')
    _integer(max_fuel, 1, label='mission fuel budget')
    _integer(initial, -MAX_INT, MAX_INT, 'initial word')
    anchors = _pins(chain)
    return {'schema': SCHEMA, 'pins': anchors, 'plan': plan_head, 'next': plan_head,
            'result': initial, 'steps_left': max_steps, 'fuel_left': max_fuel, 'completed': 0,
            'receipts': digest('sovereign-readonly-mission-v1', [anchors, plan_head, initial, max_steps, max_fuel])}


def checkpoint_id(checkpoint):
    return digest('sovereign-readonly-checkpoint-v1', checkpoint)


def advance(chain, checkpoint, expected, links):
    """Use a checkpoint retained from start/advance or independently reproduced along the same plan."""
    native.commitment(expected)
    if checkpoint_id(checkpoint) != expected:
        raise LedgerError('read-only checkpoint differs from separately retained reference')
    _object(checkpoint, {'schema','pins','plan','next','result','steps_left','fuel_left','completed','receipts'},
            'read-only mission checkpoint')
    if checkpoint['schema'] != SCHEMA or checkpoint['pins'] != _pins(chain):
        raise LedgerError('read-only composition snapshot changed')
    if type(links) is not list or not 1 <= len(links) <= PAGE_STEPS:
        raise LedgerError('read-only continuation needs one bounded page of steps')
    updated = checkpoint.copy()
    for item in links:
        _object(item, {'step','following'}, 'read-only plan link')
        step, following = item['step'], item['following']
        if updated['next'] == END or step_link(step, following) != updated['next']:
            raise LedgerError('unplanned, repeated or reordered read-only step')
        if not updated['steps_left'] or step['fuel'] > updated['fuel_left']:
            raise LedgerError('read-only mission resource reservation is exhausted')
        result = native.query(chain, step['contract'], step['code'], step['epoch'], step['operation'],
                              [updated['result'], *step['args']], step['fuel'], dependencies=step['dependencies'])
        used = _integer(result['fuel_used'], 0, step['fuel'], 'consumed query fuel')
        updated.update(next=following, result=result['result'], steps_left=updated['steps_left']-1,
                       fuel_left=updated['fuel_left']-used, completed=updated['completed']+1,
                       receipts=digest('sovereign-readonly-step-v1', [updated['receipts'], updated['next'], result]))
    return updated


def main(argv=None):
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('start','advance'))
    parser.add_argument('history', type=Path)
    parser.add_argument('pins', type=Path)
    parser.add_argument('request', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--expected', help='checkpoint commitment retained separately from the page')
    args = parser.parse_args(argv)
    chain = proof_bundle.load_history(args.history, read_json(args.pins))
    request = read_json(args.request)
    if args.action == 'advance' and not args.expected:
        parser.error('advance requires a separately retained --expected commitment')
    result = start(chain, **request) if args.action == 'start' else advance(chain, expected=args.expected, **request)
    write_json(args.output, result)
    print(canonical({'checkpoint': checkpoint_id(result), 'completed': result['completed'],
                     'finished': result['next'] == END}).decode('ascii'))


if __name__ == '__main__':
    main()
