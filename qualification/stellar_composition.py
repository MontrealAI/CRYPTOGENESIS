"""Measure read-only capped nested Wasm and resumable composition over certified contract deployments."""

from argparse import ArgumentParser
from pathlib import Path
from time import perf_counter_ns, process_time_ns
from tempfile import TemporaryDirectory

from cryptogenesis import ledger, wallet
from cryptogenesis.codec import canonical
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from sovereign_compute import native, omega_campaign, proof_bundle, query_continuation as q
from sovereign_compute.batch_campaign import material
from sovereign_compute.runtime import compile_contract, ExecutionFailure

ADD = '''(module
  (func (export "execute") (export "query") (param i64 i64) (param $input i64)
        (param $offset i64) (param i64) (result i64)
    (i64.add (local.get $input) (local.get $offset))))'''

FOLD = '''(module
  (import "sovereign" "call" (func $call (param i64 i64 i64 i64 i64) (result i64)))
  (func (export "execute") (export "query") (param i64 i64) (param $remaining i64)
        (param i64 i64) (result i64)
    (if (result i64) (i64.eqz (local.get $remaining))
        (then (i64.const 1))
        (else (i64.add (i64.const 1) (call $call (i64.const 2) (i64.const 0)
                (i64.sub (local.get $remaining) (i64.const 1)) (i64.const 0) (i64.const 0)))))))'''


def run(path):
    path.mkdir(exist_ok=False)
    (path/'seals').mkdir()
    crypto, seats, keys, genesis = material()
    omega_campaign.policies(genesis)
    wallet.write_json(path/'genesis.json', genesis)
    fixture = SealingFixture(StandardNativeLedger(genesis, crypto), seats, keys)
    for address, wat in enumerate((ADD,FOLD), 1):
        body = fixture.ledger.transaction('compute', 'sponsor-0',
            {'action': 'deploy', 'input': {'contract': address, 'module': compile_contract(wat)}})
        fixture.include(ledger.envelope(body, wallet.sign_message(crypto,keys['sponsor-0'],ledger.tx_message(body))))
        wallet.write_json(path/'seals'/f'{address:08d}.json', fixture.seals[-1])
    chain = fixture.ledger
    pins = q._pins(chain)
    wallet.write_json(path/'pins.json', pins)
    return replay(path, pins)


def replay(path, pins):
    wall = perf_counter_ns()
    chain = proof_bundle.load_history(path, pins)
    replay_ns = perf_counter_ns()-wall
    records = chain.state['compute']['contracts']
    pin = {name: records['2'][name] for name in ('code','epoch')}
    def fold(depth):
        return native.query(chain, 2, pin['code'], pin['epoch'], 0, [depth-1,0,0], 2000, dependencies={'2':pin})
    if fold(8)['result'] != 8:
        raise ValueError('bounded eight-frame query differs')
    try:
        fold(9)
    except ExecutionFailure:
        pass
    else:
        raise ValueError('nine synchronous frames unexpectedly accepted')

    step = {'contract': 1, 'code': records['1']['code'], 'epoch': 1, 'operation': 0,
            'args': [1,0], 'dependencies': {}, 'fuel': 40}
    next_hash = q.END
    links = []
    for _ in range(40):
        links.append({'step': step, 'following': next_hash})
        next_hash = q.step_link(step, next_hash)
    links.reverse()
    cursor = q.start(chain, next_hash, initial=0, max_steps=40, max_fuel=1600)
    measurements = []
    for n in range(0,40,q.PAGE_STEPS):
        if n == 16:
            # Reconstruct the verified source after crossing a process checkpoint.
            with TemporaryDirectory() as working:
                stored = Path(working)/'checkpoint.json'
                wallet.write_json(stored, cursor)
                retained = q.checkpoint_id(cursor)
                chain = proof_bundle.load_history(path,pins)
                cursor = wallet.read_json(stored)
            if q.checkpoint_id(cursor) != retained:
                raise ValueError('restored mission differs')
        wall, cpu = perf_counter_ns(), process_time_ns()
        cursor = q.advance(chain, cursor, q.checkpoint_id(cursor), links[n:n+q.PAGE_STEPS])
        measurements.append({'completed': cursor['completed'], 'wall_ns': perf_counter_ns()-wall, 'parent_cpu_ns': process_time_ns()-cpu})
    if (cursor['result'],cursor['completed'],cursor['next'],q._pins(chain)) != (40,40,q.END,pins):
        raise ValueError('read-only cumulative output differs')
    return {'schema': 'sovereign.stellar-composition-campaign.v1', 'native_pins': pins, 'cold_replay_ns': replay_ns,
            'synchronous_frames_accepted': 8, 'synchronous_nine_refused': True, 'certified_deployments': 2,
            'read_only_steps': cursor['completed'], 'accumulated': cursor['result'], 'metered_fuel': 1600-cursor['fuel_left'],
            'native_state_preserved': q._pins(chain) == pins, 'source_reloaded_after_step': 16,
            'pages': measurements, 'charged_native_fees_for_read_only_steps': 0, 'received_external_payments': 0}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('certify','verify'))
    parser.add_argument('directory',type=Path)
    parser.add_argument('--pins',type=Path)
    args = parser.parse_args()
    if args.action == 'verify' and args.pins is None:
        parser.error('verify needs independently retained native --pins')
    report = run(args.directory) if args.action == 'certify' else replay(args.directory,wallet.read_json(args.pins))
    print(canonical(report).decode('ascii'))


if __name__ == '__main__':
    main()
