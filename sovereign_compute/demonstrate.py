"""Execute and independently reconstruct a signed valueless application session."""

from argparse import ArgumentParser
from pathlib import Path
from hashlib import sha256
import json

from cryptogenesis import archive, extensions, ledger, wallet
from cryptogenesis.codec import canonical
from qualification.unified_network import StandardCrypto, verify_certified
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture

from .frontier import OPPORTUNITY, accept_opportunity, capture_public
from .runtime import Runtime, compile_contract


GAS = 100_000
EXHAUST = '''(module
  (import "sovereign" "write" (func $write (param i64 i64)))
  (import "sovereign" "read" (func $read (param i64) (result i64)))
  (func (export "execute") (param i64 i64 i64 i64 i64) (result i64)
    (call $write (i64.const 1) (i64.const 99))
    (loop $loop (br $loop)) (i64.const 0))
  (func (export "query") (param i64 i64 i64 i64 i64) (result i64) (call $read (i64.const 1))))'''
CROSS = '''(module (import "sovereign" "call" (func $call (param i64 i64 i64 i64 i64) (result i64)))
  (func (export "execute") (param i64 i64 i64 i64 i64) (result i64) (i64.const -1))
  (func (export "query") (param i64 i64) (param $account i64) (param i64 i64) (result i64)
    (call $call (i64.const 1) (i64.const 1) (local.get $account) (i64.const 0) (i64.const 0))))'''
FORBIDDEN = '''(module (import "external" "clock" (func $clock (result i64)))
  (func (export "execute") (param i64 i64 i64 i64 i64) (result i64) (call $clock))
  (func (export "query") (param i64 i64 i64 i64 i64) (result i64) (call $clock)))'''
UNAVAILABLE_MEMORY = '''(module (memory 5)
  (func (export "execute") (param i64 i64 i64 i64 i64) (result i64) (i64.const 1))
  (func (export "query") (param i64 i64 i64 i64 i64) (result i64) (i64.const 1)))'''


def execute(directory, frontier_source=None):
    directory.mkdir(mode=0o700, parents=True)
    backend = StandardCrypto()
    roles = tuple(f'validator-{n}' for n in range(4))
    governors = tuple(f'governor-{n}' for n in range(4))
    accounts = ('member', 'maker', 'agent', 'recipient', 'treasury')
    keys = {name: wallet.new_keys(backend, ledger.PQ_ONLY_ALGORITHMS) for name in (*roles, *governors, *accounts, 'frontier')}

    def policy(name):
        return ledger.make_policy(keys[name].values())

    genesis = ledger.make_genesis({name: {'balance': 10000 if name == 'member' else 0, 'policy': policy(name)}
                                  for name in accounts}, {name: policy(name) for name in roles},
                                  name='SOVEREIGN valueless programmable demonstration', pq_only=True,
                                  validator_replacement=True, native_rounds=True, sustained_rounds=True,
                                  governors={name: policy(name) for name in governors},
                                  native_fees={'collector': 'treasury', 'transfer': 1, 'registration': 2})
    initial = StandardNativeLedger(genesis, backend)
    body = initial.transaction('transfer', 'member', {'to': 'maker', 'amount': 2})
    native = SealingFixture(initial, roles, keys)
    native.include(ledger.envelope(body, wallet.sign_message(backend, keys['member'], ledger.tx_message(body))))
    archive.write_archive(directory / 'native.jsonl', genesis, [native.seals[0]['native_block']], crypto=backend)
    wallet.write_json(directory / 'native-seal.json', native.seals[0])
    boundary = native.ledger.state
    app = Runtime(native.ledger)
    actions, receipts = [], []

    def action(actor, action_kind, contract, payload, *, record=True):
        request = app.request(actor, action_kind, contract, payload)
        packet = {'request': request, 'signatures': wallet.sign_message(backend, keys[actor], app.message(request))}
        receipt = app.apply(packet)
        if record:
            actions.append(packet)
            receipts.append(receipt)
        return receipt

    def invoke(actor, contract, operation, a=0, b=0, c=0, *, fuel=GAS):
        return action(actor, 'invoke', contract, {'operation': operation, 'args': [a, b, c], 'fuel': fuel})

    def install(actor, identity, source, *, predecessor=None):
        return action(actor, 'deploy' if predecessor is None else 'upgrade', identity,
                      {'module': compile_contract(source), 'previous_code': predecessor})

    contracts = Path(__file__).with_name('contracts')
    ft, collection = (contracts / 'fungible.wat').read_text(), (contracts / 'collection.wat').read_text()
    ids = app.state['account_ids']
    checks = {}
    install('member', 1, ft)
    install('member', 2, collection)
    assert invoke('member', 1, 1, ids['member'], 1000)['status'] == 'committed'
    assert invoke('recipient', 1, 1, ids['recipient'], 55)['status'] == 'reverted'
    assert invoke('member', 1, 2, ids['maker'], 77)['status'] == 'committed'
    assert invoke('member', 1, 3, ids['agent'], 25, 0)['status'] == 'committed'
    assert invoke('agent', 1, 4, ids['member'], ids['recipient'], 9)['status'] == 'committed'
    assert invoke('agent', 1, 4, ids['member'], ids['recipient'], 17)['status'] == 'reverted'
    assert app.query(1, 2, [ids['member'], ids['agent'], 0])['value'] == 16
    assert sum(app.query(1, 1, [identity, 0, 0])['value'] for identity in ids.values()) == 1000
    checks['fungible_supply_and_scoped_delegated_allowance'] = True
    assert invoke('member', 2, 1, 20, ids['maker'], 0)['status'] == 'committed'
    assert invoke('maker', 2, 2, 20, ids['recipient'])['status'] == 'committed'
    assert invoke('member', 2, 3, 20)['status'] == 'reverted'
    assert invoke('member', 2, 1, 21, ids['maker'], 1)['status'] == 'committed'
    assert invoke('maker', 2, 2, 21, ids['recipient'])['status'] == 'reverted'
    assert invoke('member', 2, 3, 21)['status'] == 'committed'
    assert invoke('member', 2, 1, 21, ids['maker'], 1)['status'] == 'reverted'
    checks['collectible_transfer_and_revocable_nontransferable_credential'] = True
    install('maker', 3, EXHAUST)
    assert invoke('maker', 3, 1, fuel=250)['status'] == 'reverted'
    assert app.query(3, 0, [0, 0, 0])['value'] == 0
    install('maker', 4, CROSS)
    assert app.query(4, 0, [ids['maker'], 0, 0])['value'] == 77
    checks['cross_contract_query_and_atomic_fuel_rollback'] = True
    before = app.root
    try:
        install('maker', 5, FORBIDDEN)
    except ValueError as error:
        assert 'host import' in str(error) and app.root == before
        checks['uncontrolled_host_interfaces_refused'] = True
    else:
        raise AssertionError('unknown host import was accepted')
    install('maker', 5, UNAVAILABLE_MEMORY)
    assert invoke('maker', 5, 0)['status'] == 'reverted'
    checks['memory_limit_enforced'] = True
    previous = app.state['contracts']['1']['code']
    try:
        install('agent', 1, ft, predecessor=previous)
    except ValueError:
        checks['unauthorized_upgrade_refused'] = True
    else:
        raise AssertionError('unauthorized application upgrade')
    install('member', 1, ft, predecessor=previous)
    assert app.state['contracts']['1']['epoch'] == 2 and app.query(1, 0, [0, 0, 0])['value'] == 1000
    try:
        app.apply(actions[0])
    except ValueError:
        checks['duplicate_and_stale_intent_refused'] = True
    else:
        raise AssertionError('replayed stale app intent')
    assert native.ledger.state == boundary
    checks['native_balances_and_consensus_state_unchanged'] = True

    public = None if frontier_source is None else capture_public(frontier_source, directory / 'frontier-upstream.json')
    brief = {'schema': OPPORTUNITY, 'opportunity': public['id'] if public else 'sealed-history-reconstruction',
             'objective': 'Reconstruct the certified native block from its detached seal.',
             'acceptance': ['Verify the pinned chain', 'Compare the replayed terminal commitment'],
             'artifact': public['upstream_sha256'] if public else 'detached-seal'}
    file = directory / 'frontier-brief.json'
    file.write_bytes(canonical(brief))
    encoded = file.read_bytes()
    registry = {'schema': extensions.REGISTRY, 'version': 2, 'chain_id': native.ledger.chain_id,
                'extensions': {'frontier': {'capabilities': ['opportunity-brief'], 'policy': policy('frontier')}}}
    pin = extensions.registry_pin(registry)
    statement = {'schema': extensions.RECORD, 'chain_id': native.ledger.chain_id, 'height': native.ledger.height,
                 'tip': native.ledger.tip, 'registry': pin, 'principal': 'frontier', 'capability': 'opportunity-brief',
                 'sequence': 1, 'issued_at': 100, 'expires_at': 200,
                 'artifact': {'sha256': sha256(encoded).hexdigest(), 'size': len(encoded), 'format': 'application/json'}}
    docket = {'body': statement, 'signatures': wallet.sign_message(backend, keys['frontier'], extensions.message(statement))}
    imported = accept_opportunity(native.ledger, registry, pin, docket, file, at_unix=120)
    assert imported['authority'] == 'evidence-only'
    try:
        accept_opportunity(native.ledger, registry, pin, docket, file, at_unix=220)
    except ValueError:
        checks['expired_opportunity_envelope_refused'] = True
    else:
        raise AssertionError('expired opportunity evidence was accepted')
    wallet.write_json(directory / 'frontier-registry.json', registry)
    wallet.write_json(directory / 'frontier-docket.json', docket)
    wallet.write_json(directory / 'frontier-import.json', imported)
    wallet.write_json(directory / 'app-state.json', app.state)
    checks['signed_opportunity_import_is_evidence_only'] = True
    with (directory / 'app-intents.jsonl').open('wb') as stream:
        for packet in actions:
            stream.write(canonical(packet) + b'\n')
    with (directory / 'app-receipts.jsonl').open('wb') as stream:
        for receipt in receipts:
            stream.write(canonical(receipt) + b'\n')
    result = {'scope': 'single-administrator valueless native certificate and detached application execution',
              'native_chain_id': initial.chain_id, 'native_tip': native.ledger.tip, 'app_root': app.root,
              'actions': len(actions), 'checks': checks, 'asset_supply': 1000, 'frontier': public}
    wallet.write_json(directory / 'report.json', result)
    return result


def load_native(directory, chain_id, native_tip):
    pinned = archive.verify_archive(directory / 'native.jsonl', expected_chain_id=chain_id, expected_tip=native_tip)
    native = verify_certified(StandardNativeLedger(pinned.genesis, StandardCrypto()),
                              wallet.read_json(directory / 'native-seal.json'))
    if native.chain_id != chain_id or native.tip != native_tip or native.height != pinned.height:
        raise ValueError('the detached round proof differs from the pinned archived finality')
    return native


def replay(directory, chain_id, native_tip, app_root):
    native = load_native(directory, chain_id, native_tip)
    app = Runtime(native)
    from cryptogenesis.codec import loads
    with (directory / 'app-intents.jsonl').open('rb') as stream, (directory / 'app-receipts.jsonl').open('rb') as receipts:
        for line, receipt in zip(stream, receipts, strict=True):
            if app.apply(loads(line)) != loads(receipt):
                raise ValueError('receipt differs from exact application replay')
    if app.root != app_root or wallet.read_json(directory / 'app-state.json') != app.state:
        raise ValueError('application result differs from the expected state root')
    return {'verified': True, 'native_tip': native.tip, 'app_root': app.root}


def main():
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='operation', required=True)
    run = commands.add_parser('execute')
    run.add_argument('directory', type=Path)
    run.add_argument('--frontier-source', type=Path)
    replay_parser = commands.add_parser('replay')
    replay_parser.add_argument('directory', type=Path)
    for pin in ('chain_id', 'native_tip', 'app_root'):
        replay_parser.add_argument('--' + pin.replace('_', '-'), required=True)
    opts = parser.parse_args()
    result = (execute(opts.directory, opts.frontier_source) if opts.operation == 'execute'
              else replay(opts.directory, opts.chain_id, opts.native_tip, opts.app_root))
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
