"""Produce and keylessly verify the signed TEST exchange campaign on stock Prague V5."""

from argparse import ArgumentParser
from contextlib import closing
from pathlib import Path
import re
from time import perf_counter_ns

from eth_abi import decode, encode
from ethereum.crypto.hash import keccak256

from cryptogenesis import ledger, sdk, wallet
from cryptogenesis.submission import transaction_id
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, seal_reader
from qualification.prague_live_launcher import operator_launcher
from qualification.unified_network import StandardCrypto
from sovereign_compute import evm, native_sdk, prague_resources, prague_state_execution

from .artifacts import digest_file, load_artifacts, require


OWNER, OTHER = 'sponsor-0', 'sponsor-1'
ACTORS = (OWNER, OTHER)
ZERO = '0x' + '0' * 40
ASSETS = (('TEST-ALPHA', 6), ('TEST-QUOTE', 18), ('TEST-COMPUTE', 9))
FIXTURE_SUPPLY = 10**12
MIN_LIQUIDITY = 1000
SWAP_EVENT = keccak256(b'Swap(address,uint256,uint256,uint256,uint256,address)').hex()


class KeylessCrypto(StandardCrypto):
    def generate(self, algorithm):
        raise PermissionError('The exchange verifier has no key-generation authority')

    def sign(self, key, message):
        raise PermissionError('The exchange verifier has no signing authority')


def _data(signature, values):
    types = signature[signature.index('(') + 1:-1]
    return keccak256(signature.encode())[:4].hex() + encode(types.split(',') if types else [], values).hex()


def _revert_reason(output):
    if output.startswith('08c379a0'):
        return decode(['string'], bytes.fromhex(output[8:]))[0]
    return ''


def exact_input(reserve_in, reserve_out, amount_in):
    net = amount_in * 997
    return net * reserve_out // (reserve_in * 1000 + net)


def exact_output(reserve_in, reserve_out, amount_out):
    return reserve_in * amount_out * 1000 // ((reserve_out - amount_out) * 997) + 1


def receipt_fills(receipt, pairs):
    return [(f'0x{entry["address"]}', entry) for entry in receipt['logs']
            if f'0x{entry["address"]}' in pairs and entry['topics'][:1] == [SWAP_EVENT]]


class Campaign:
    def __init__(self, fixture):
        self.fixture = fixture
        self.actors = {name: '0x' + evm.native_address(self.chain.state['accounts'][name]['compute_id']) for name in ACTORS}
        self.receipts = []
        self.swaps = []

    @property
    def chain(self):
        return self.fixture.ledger

    @property
    def deadline(self):
        return self.chain.state['certified_time']['timestamp'] + 300

    def code(self, address):
        return self.chain.state['compute']['evm'][address.removeprefix('0x')]['code']

    def include(self, label, actor, action, parameters, expected_error=None):
        proposal = native_sdk.proposal(self.chain, actor, action, parameters)
        body = self.chain.transaction('compute', actor, proposal['payload'], valid_for=1)
        signatures = wallet.sign_message(self.chain.crypto, self.fixture.keys[actor], ledger.tx_message(body))
        packet = ledger.envelope(body, signatures)
        timestamp = self.chain.state['certified_time']['timestamp'] + 1
        self.fixture.include(packet, timestamp=timestamp)
        identity = transaction_id(packet)
        receipt = self.chain.state['compute']['receipts'][identity]
        result = receipt['evm']
        if expected_error is None:
            require(result['outcome'] == 'success', f'{label}: {result["outcome"]} {_revert_reason(result["output"])}')
        else:
            require(result['outcome'] == 'reverted' and not result['logs']
                    and _revert_reason(result['output']) == expected_error, f'{label}: unexpected refusal {result}')
        self.receipts.append({'label': label, 'actor': actor, 'height': self.chain.height, 'transaction': identity,
                              'receipt': receipt})
        return result

    def create(self, label, artifact, types=(), values=()):
        initcode = artifact['creation'] + encode(types, values).hex()
        result = self.include(label, OWNER, 'evm_create',
                              {'gas': prague_resources.MAX_CREATE_GAS, 'value': 0, 'data': initcode})
        return '0x' + result['address']

    def call(self, label, actor, contract, signature, values=(), expected_error=None, *, value=0):
        return self.include(label, actor, 'evm_call',
                            {'gas': prague_resources.MAX_CALL_GAS, 'value': value, 'to': contract[2:],
                             'code': evm.code_commitment(self.code(contract)), 'data': _data(signature, values)},
                            expected_error)

    def view(self, contract, signature, values=(), outputs=('uint256',)):
        result = prague_state_execution.query(self.chain, OWNER, contract[2:], evm.code_commitment(self.code(contract)),
                                               _data(signature, values))
        require(result['outcome'] == 'success', f'View failed: {signature}')
        items = decode(outputs, bytes.fromhex(result['output']))
        return items[0] if len(items) == 1 else items

    def balance(self, token, address):
        return self.view(token, 'balanceOf(address)', (address,))

    def pair(self, factory, artifacts, assets):
        p = self.create('create-pair-through-native-creation', artifacts['PoolCreation'],
                        ('address', 'address', 'address'), (factory, *assets))
        pair = self.view(p, 'pair()', outputs=('address',))
        require(self.view(factory, 'getPair(address,address)', assets, ('address',)) == pair
                and self.view(factory, 'getPair(address,address)', assets[::-1], ('address',)) == pair,
                'Factory registry and pool creation receipt differ')
        require(self.code(pair) == artifacts['UniswapV2Pair']['runtime'], 'Deployed pair differs from published core')
        require(self.view(pair, 'factory()', outputs=('address',)) == factory, 'Pair does not belong to factory')
        return pair

    def reserves(self, pair, first, second):
        actual = (self.view(pair, 'token0()', outputs=('address',)), self.view(pair, 'token1()', outputs=('address',)))
        require(actual == tuple(sorted((first, second))), 'Pair asset identities differ')
        left, right, _ = self.view(pair, 'getReserves()', outputs=('uint112', 'uint112', 'uint32'))
        return (left, right) if actual[0] == first else (right, left)

    def approve(self, actor, token, router, amount):
        result = self.call('approve-exact-maximum', actor, token, 'approve(address,uint256)', (router, amount))
        require(decode(['bool'], bytes.fromhex(result['output'])) == (True,), 'Explicit allowance failed')

    def add(self, actor, router, pair, assets, quantity):
        before = self.reserves(pair, *assets)
        supply = self.view(pair, 'totalSupply()')
        for asset in assets:
            self.approve(actor, asset, router, quantity)
        destination = self.actors[actor]
        prior = self.balance(pair, destination)
        expected = quantity - MIN_LIQUIDITY if supply == 0 else quantity * supply // before[0]
        trade = self.call('provide-liquidity', actor, router,
                          'addLiquidity(address,address,uint256,uint256,uint256,uint256,address,uint256)',
                          (*assets, quantity, quantity, quantity, quantity, destination, self.deadline))
        require(decode(['uint256'] * 3, bytes.fromhex(trade['output'])) == (quantity, quantity, expected)
                and self.balance(pair, destination) == prior + expected
                and self.reserves(pair, *assets) == tuple(old + quantity for old in before),
                'Liquidity issuance or reserves differ from the fixed workload')

    def swap(self, label, router, pairs, path, amounts, *, exact_in):
        destination = self.actors[OTHER]
        snapshots = [self.reserves(pair, first, second) for pair, first, second in zip(pairs, path, path[1:])]
        previous = (self.balance(path[0], destination), self.balance(path[-1], destination))
        self.approve(OTHER, path[0], router, amounts[0])
        method = 'swapExactTokensForTokens' if exact_in else 'swapTokensForExactTokens'
        terms = (amounts[0], amounts[-1]) if exact_in else (amounts[-1], amounts[0])
        receipt = self.call(label, OTHER, router, method + '(uint256,uint256,address[],address,uint256)',
                            (*terms, path, destination, self.deadline))
        require(decode(['uint256[]'], bytes.fromhex(receipt['output']))[0] == amounts, 'Router and quote differ')
        require((self.balance(path[0], destination), self.balance(path[-1], destination))
                == (previous[0] - amounts[0], previous[1] + amounts[-1]), 'Wallet balances differ from swap execution')
        for index, (pair, first, second) in enumerate(zip(pairs, path, path[1:])):
            old_in, old_out = snapshots[index]
            amount_in, amount_out = amounts[index:index + 2]
            after = (old_in + amount_in, old_out - amount_out)
            require(self.reserves(pair, first, second) == after, 'Reserves differ from signed swap amounts')
            require((after[0] * 1000 - amount_in * 3) * after[1] * 1000 >= old_in * old_out * 1000**2,
                    'Adjusted constant-product invariant decreased')
            logs = [entry for _, entry in receipt_fills(receipt, (pair,))]
            terminal = (amount_in, 0, 0, amount_out) if first < second else (0, amount_in, amount_out, 0)
            require(len(logs) == 1 and decode(['uint256'] * 4, bytes.fromhex(logs[0]['data'])) == terminal,
                    'Certified Swap event differs from reserve changes')
            self.swaps.append({'label': label, 'pair': pair, 'input_asset': first, 'input_raw': amount_in,
                               'output_raw': amount_out, 'retained_fee_input_numerator': amount_in * 3,
                               'fee_denominator': 1000, 'reserves_before': list(snapshots[index]),
                               'reserves_after': list(after)})

    def remove(self, actor, router, pair, assets, shares):
        before = self.reserves(pair, *assets)
        supply = self.view(pair, 'totalSupply()')
        destination = self.actors[actor]
        prior = self.balance(pair, destination)
        expected = tuple(value * shares // supply for value in before)
        self.approve(actor, pair, router, shares)
        result = self.call('withdraw-liquidity', actor, router,
                           'removeLiquidity(address,address,uint256,uint256,uint256,address,uint256)',
                           (*assets, shares, *expected, destination, self.deadline))
        require(decode(['uint256', 'uint256'], bytes.fromhex(result['output'])) == expected
                and self.balance(pair, destination) == prior - shares
                and self.reserves(pair, *assets) == tuple(a - b for a, b in zip(before, expected)),
                'Liquidity withdrawal differs from the signed and rounded share claim')

    def terminal(self, assets, pairs, router, factory):
        addresses = [*self.actors.values(), router, factory, *pairs]
        pools = {pair: {'total_lp': self.view(pair, 'totalSupply()'), 'locked_lp': self.balance(pair, ZERO),
                        'wallet_lp': [self.balance(pair, self.actors[actor]) for actor in ACTORS]} for pair in pairs}
        require(all(value == {'total_lp': MIN_LIQUIDITY, 'locked_lp': MIN_LIQUIDITY, 'wallet_lp': [0, 0]}
                    for value in pools.values()), 'Redeemable liquidity remains or the permanent floor changed')
        holdings = {asset: {account: self.balance(asset, account) for account in addresses} for asset in assets}
        require(all(self.view(asset, 'totalSupply()') == FIXTURE_SUPPLY and sum(rows.values()) == FIXTURE_SUPPLY
                    and rows[router] == 0 and rows[factory] == 0 for asset, rows in holdings.items()),
                'TEST asset accounting does not reconcile')
        require(self.view(factory, 'feeTo()', outputs=('address',)) == ZERO, 'Unexpected treasury fee recipient')
        return {'pools': pools, 'raw_balances': holdings}


def workload(campaign, artifacts):
    factory = campaign.create('deploy-original-factory', artifacts['UniswapV2Factory'],
                              ('address',), (campaign.actors[OWNER],))
    require(campaign.code(factory) == artifacts['UniswapV2Factory']['runtime'], 'Factory runtime differs from published core')
    assets = [campaign.create(symbol, artifacts['TestAsset'], ('string', 'uint8', 'uint256'),
                              (symbol, precision, FIXTURE_SUPPLY)) for symbol, precision in ASSETS]
    require([campaign.view(asset, 'decimals()') for asset in assets] == [precision for _, precision in ASSETS],
            'Fixture denominations differ')
    first, second, third = assets
    primary, secondary = (first, second), (second, third)
    campaign.call('normal-createPair-refused-at-native-call-limit', OWNER, factory, 'createPair(address,address)', primary, '')
    require(campaign.view(factory, 'getPair(address,address)', primary, ('address',)) == ZERO
            and campaign.view(factory, 'allPairsLength()') == 0, 'Refused pool created partial state')
    pair_ab = campaign.pair(factory, artifacts, primary)
    pair_bc = campaign.pair(factory, artifacts, secondary)
    require(campaign.view(factory, 'allPairsLength()') == 2, 'Second native pair did not extend the factory')
    router = campaign.create('deploy-original-v2-router', artifacts['UniswapV2Router02'],
                             ('address', 'address'), (factory, ZERO))
    require(campaign.view(router, 'factory()', outputs=('address',)) == factory
            and campaign.view(router, 'WETH()', outputs=('address',)) == ZERO, 'Router constructor configuration changed')
    for asset in assets:
        check = campaign.call('fund-second-native-holder', OWNER, asset, 'transfer(address,uint256)',
                              (campaign.actors[OTHER], 2_000_000))
        require(decode(['bool'], bytes.fromhex(check['output'])) == (True,), 'TEST funding failed')
    campaign.add(OWNER, router, pair_ab, primary, 5_000_000)
    campaign.add(OTHER, router, pair_ab, primary, 1_000_000)
    campaign.add(OWNER, router, pair_bc, secondary, 4_000_000)

    forward = (100_000, exact_input(*campaign.reserves(pair_ab, *primary), 100_000))
    campaign.swap('swap-exact-input-forward', router, (pair_ab,), primary, forward, exact_in=True)
    reverse = (exact_output(*campaign.reserves(pair_ab, *primary[::-1]), 43_210), 43_210)
    campaign.swap('swap-exact-output-back', router, (pair_ab,), primary[::-1], reverse, exact_in=False)
    trader = campaign.actors[OTHER]
    held = (campaign.reserves(pair_ab, *primary), *(campaign.balance(token, trader) for token in primary))
    for label, deadline, minimum, reason in (
        ('refuse-expired-quote', campaign.chain.state['certified_time']['timestamp'], 0, 'UniswapV2Router: EXPIRED'),
        ('refuse-slippage', campaign.deadline, exact_input(*held[0], 2_000) + 1, 'UniswapV2Router: INSUFFICIENT_OUTPUT_AMOUNT'),
    ):
        campaign.call(label, OTHER, router, 'swapExactTokensForTokens(uint256,uint256,address[],address,uint256)',
                      (2_000, minimum, primary, trader, deadline), reason)
        require((campaign.reserves(pair_ab, *primary), *(campaign.balance(token, trader) for token in primary)) == held,
                'Refused quote moved assets or reserves')
    hop = exact_input(*campaign.reserves(pair_ab, *primary), 21_000)
    multi = (21_000, hop, exact_input(*campaign.reserves(pair_bc, *secondary), hop))
    campaign.swap('swap-exact-input-two-pairs', router, (pair_ab, pair_bc), tuple(assets), multi, exact_in=True)
    campaign.remove(OTHER, router, pair_ab, primary, campaign.balance(pair_ab, trader) // 2)
    for actor, pair, tokens in ((OTHER, pair_ab, primary), (OWNER, pair_ab, primary), (OWNER, pair_bc, secondary)):
        campaign.remove(actor, router, pair, tokens, campaign.balance(pair, campaign.actors[actor]))
    result = campaign.terminal(assets, (pair_ab, pair_bc), router, factory)
    return {'assets': assets, 'pairs': [pair_ab, pair_bc], 'router': router, 'factory': factory, **result}


def produce(args):
    from qualification.revm_prague_reader.signed_trial import _network

    require(re.fullmatch(r'[0-9a-f]{40}', args.source), 'The runtime source must be an exact Git commit')
    require(not args.output.exists(), 'Choose a new qualification output directory')
    artifacts, pinned = load_artifacts(args.packages, args.solc)
    started = perf_counter_ns()
    backend = StandardCrypto(memory_library=args.libcrypto)
    with operator_launcher(1):
        fixture, genesis = _network(args.source, backend, evidence_domain='sovereign-exchange-native-qualification-v1')
        campaign = Campaign(fixture)
        opening_supply = sdk.native_supply(campaign.chain)['total']
        terminal = workload(campaign, artifacts)
        require(sdk.native_supply(campaign.chain)['total'] == opening_supply, 'Native TEST supply changed')
    archive = args.output
    archive.mkdir()
    (archive / 'seals').mkdir()
    wallet.write_json(archive / 'genesis.json', genesis)
    for height, seal in enumerate(fixture.seals, 1):
        wallet.write_json(archive / 'seals' / f'{height:08d}.json', seal)
    wallet.write_json(archive / 'checkpoint.json', state_head(campaign.chain))
    report = {'schema': 'sovereign.exchange.native-test.v1', 'runtime_source': args.source,
              'scope': 'Locally administered TEST history under the existing dual-PQ and Prague V5 rules.',
              'terminal': state_head(campaign.chain), 'native_test_supply': opening_supply,
              'native_signed_actions': campaign.receipts, 'swap_fee_accounting': campaign.swaps,
              'accounting': terminal, 'inputs': pinned, 'production_elapsed_ns': perf_counter_ns() - started}
    wallet.write_json(archive / 'production.json', report)
    return {'signed_actions': len(campaign.receipts), 'pool_fills': len(campaign.swaps), 'terminal': report['terminal'],
            'production_sha256': digest_file(archive / 'production.json'),
            'checkpoint_sha256': digest_file(archive / 'checkpoint.json')}


def verify(args):
    directory = args.directory
    for file, expected in (('production.json', args.report_sha256), ('checkpoint.json', args.checkpoint_sha256)):
        require(digest_file(directory / file) == expected, f'{file} differs from its trusted pin')
    report = wallet.read_json(directory / 'production.json')
    checkpoint = wallet.read_json(directory / 'checkpoint.json')
    genesis = wallet.read_json(directory / 'genesis.json')
    require(report['schema'] == 'sovereign.exchange.native-test.v1' and report['terminal'] == checkpoint,
            'Retained report and checkpoint scope differ')
    rows = report['native_signed_actions']
    require([row['height'] for row in rows] == list(range(6, checkpoint['height'] + 1)),
            'Signed exchange action roster differs from the enrolled campaign')
    started = perf_counter_ns()
    read_seal = seal_reader(directory / 'seals')
    accounts = report['accounting']
    verified_fills = []
    with operator_launcher(1), closing(NativeHistory(genesis, checkpoint['chain_id'], read_seal, retain_blocks=False,
                                                      backend=KeylessCrypto(memory_library=args.libcrypto))) as replay:
        campaign = Campaign(replay)
        # The live ledger intentionally retains a bounded receipt window.
        for row in rows:
            height = row['height']
            fills = []
            for pair, log in receipt_fills(row['receipt']['evm'], accounts['pairs']):
                token0 = campaign.view(pair, 'token0()', outputs=('address',))
                token1 = campaign.view(pair, 'token1()', outputs=('address',))
                in0, in1, out0, out1 = decode(['uint256'] * 4, bytes.fromhex(log['data']))
                require(bool(in0 and out1 and not (in1 or out0)) or bool(in1 and out0 and not (in0 or out1)),
                        'Certified fill is outside the one-directional workload')
                tokens = (token0, token1) if in0 else (token1, token0)
                fills.append((pair, tokens, in0 or in1, out0 or out1, campaign.reserves(pair, *tokens)))
            tip = ledger.block_id(read_seal(height)['native_block']['body'])
            replay.advance(height, tip)
            require(replay.ledger.state['compute']['receipts'].get(row['transaction']) == row['receipt'],
                    f'Certified exchange receipt differs at height {height}')
            for pair, tokens, amount_in, amount_out, before in fills:
                after = campaign.reserves(pair, *tokens)
                require(after == (before[0] + amount_in, before[1] - amount_out)
                        and (after[0] * 1000 - amount_in * 3) * after[1] * 1000 >= before[0] * before[1] * 1000**2,
                        f'Certified reserves disagree with fill at height {height}')
                verified_fills.append({'label': row['label'], 'pair': pair, 'input_asset': tokens[0], 'input_raw': amount_in,
                                       'output_raw': amount_out, 'retained_fee_input_numerator': amount_in * 3,
                                       'fee_denominator': 1000, 'reserves_before': list(before), 'reserves_after': list(after)})
        replay.advance(checkpoint['height'], checkpoint['block_id'])
        require(state_head(replay.ledger) == checkpoint, 'Replayed native state differs from its independent checkpoint')
        require(sdk.native_supply(replay.ledger)['total'] == report['native_test_supply'], 'Replayed TEST supply differs')
        require(verified_fills == report['swap_fee_accounting'], 'Replayed fill and fee accounting differs')
        actual = campaign.terminal(accounts['assets'], accounts['pairs'], accounts['router'], accounts['factory'])
        require(all(actual[name] == accounts[name] for name in ('pools', 'raw_balances')),
                'Replayed liquidity positions or TEST balances differ')
    return {'status': 'VERIFIED', 'terminal': checkpoint, 'signing_keys_used': False,
            'matched_signed_actions': len(rows), 'matched_pool_fills': len(verified_fills),
            'native_test_supply': report['native_test_supply'], 'replay_elapsed_ns': perf_counter_ns() - started}


def main():
    import json

    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--libcrypto', type=Path, required=True)
    modes = parser.add_subparsers(dest='mode', required=True)
    start = modes.add_parser('produce')
    start.add_argument('--source', required=True)
    start.add_argument('--packages', type=Path, required=True)
    start.add_argument('--solc', type=Path, required=True)
    start.add_argument('output', type=Path)
    read = modes.add_parser('verify')
    read.add_argument('--report-sha256', required=True)
    read.add_argument('--checkpoint-sha256', required=True)
    read.add_argument('directory', type=Path)
    args = parser.parse_args()
    print(json.dumps(produce(args) if args.mode == 'produce' else verify(args), sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
