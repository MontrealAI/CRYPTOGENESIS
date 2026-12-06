"""Qualify payable exchange and wrapped-native redemption in a signed TEST history."""

from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import re
from tarfile import open as open_tar

from eth_abi import decode

from cryptogenesis import ledger, sdk, wallet
from qualification.checkpoint_sync import state_head
from qualification.native_history import NativeHistory, seal_reader
from qualification.prague_live_launcher import operator_launcher
from qualification.unified_network import StandardCrypto
from .artifacts import OZ_SOURCES, _fixtures, _member, digest_file, load_artifacts, require
from .trial import Campaign, FIXTURE_SUPPLY, KeylessCrypto, MIN_LIQUIDITY, OTHER, OWNER, _data, exact_input, exact_output


WRAPPER = 'WrappedNativeTest'
WRAPPER_SOURCES = ('utils/Address.sol', 'utils/LowLevelCall.sol', 'utils/Errors.sol',
                   'utils/ReentrancyGuard.sol', 'utils/StorageSlot.sol')


def load_tender(packages, compiler):
    artifacts, pins = load_artifacts(packages, compiler)
    with open_tar(packages / pins['packages']['openzeppelin']['file'], 'r:gz') as upstream:
        imports = {f'@openzeppelin/contracts/{name}': _member(upstream, name).decode('utf-8')
                   for name in (*OZ_SOURCES, *WRAPPER_SOURCES)}
    wrapper, compilation = _fixtures(compiler, pins['compiler'], imports, fixture=f'{WRAPPER}.sol', names=(WRAPPER,))
    pins['wrapper_compilation'] = compilation
    pins['wrapper_creation_sha256'] = sha256(bytes.fromhex(wrapper[WRAPPER]['creation'])).hexdigest()
    return {**artifacts, **wrapper}, pins


class NativeCampaign(Campaign):
    def native(self, account):
        return self.chain.state['accounts'][account]['balance']

    @property
    def fee(self):
        return self.receipts[-1]['receipt']['fee']

    def collateral(self, token):
        actual = self.chain.state['compute']['evm'][token[2:]]['balance']
        liabilities = self.view(token, 'totalSupply()')
        require(actual == liabilities, 'Wrapped TEST collateral is not reconciled')
        return actual


    def tracked_funds(self):
        return {'native_wallets': {actor: self.native(actor) for actor in (OWNER, OTHER)},
                'native_supply': sdk.native_supply(self.chain)}

    def include(self, label, actor, action, parameters, expected_error=None):
        result = super().include(label, actor, action, parameters, expected_error)
        funds = self.tracked_funds()
        require(funds['native_supply']['total'] == self.initial_supply, 'Native TEST supply changed')
        self.receipts[-1]['funds'] = funds
        return result

    def terminal_market(self, token, wrapped, pair, router, factory):
        holdings = {account: self.balance(token, account)
                    for account in (*self.actors.values(), pair, router, factory, wrapped)}
        token_reserve, wrapped_reserve = self.reserves(pair, token, wrapped)
        require(self.view(token, 'totalSupply()') == FIXTURE_SUPPLY == sum(holdings.values())
                and holdings[pair] == token_reserve and holdings[router] == holdings[factory] == holdings[wrapped] == 0,
                'The local AGIALPHA TEST fixture does not reconcile')
        require(self.view(pair, 'totalSupply()') == MIN_LIQUIDITY
                and all(self.balance(pair, owner) == 0 for owner in self.actors.values())
                and self.collateral(wrapped) == self.balance(wrapped, pair) == wrapped_reserve,
                'Redeemable liquidity or an uncovered wrapped claim remains')
        return {'test_asset_holdings': holdings, 'reserves_raw': [token_reserve, wrapped_reserve],
                'wrapped_native_liability_raw': wrapped_reserve, 'locked_lp_raw': MIN_LIQUIDITY,
                'funds': self.tracked_funds()}


def workload(market, artifacts):
    owner, other = market.actors[OWNER], market.actors[OTHER]
    precision = market.chain.genesis['native_asset']['decimals']
    wrapped = market.create('deploy-wrapped-test-native', artifacts[WRAPPER], ('uint8',), (precision,))
    require(market.view(wrapped, 'decimals()') == precision, 'Wrapped denomination differs from native genesis')
    initial = market.native(OWNER)
    market.call('lock-exact-native-test', OWNER, wrapped, 'deposit()', value=12_345)
    require(market.native(OWNER) == initial - 12_345 - market.fee and market.collateral(wrapped) == 12_345
            and market.balance(wrapped, owner) == 12_345, 'Direct deposit did not lock the exact amount')
    previous = market.native(OWNER)
    refused = market.call('refuse-withdraw-beyond-balance', OWNER, wrapped, 'withdraw(uint256)', (12_346,), '')
    expected = _data('ERC20InsufficientBalance(address,uint256,uint256)', (owner, 12_345, 12_346))
    require(refused['output'] == expected and market.collateral(wrapped) == 12_345
            and market.native(OWNER) == previous - market.fee, 'Over-redemption refusal or collateral differs')
    previous = market.native(OWNER)
    market.call('return-exact-native-test', OWNER, wrapped, 'withdraw(uint256)', (12_345,))
    require(market.native(OWNER) == previous + 12_345 - market.fee and market.collateral(wrapped) == 0,
            'Direct unwrap failed to reconcile')

    factory = market.create('deploy-original-factory', artifacts['UniswapV2Factory'], ('address',), (owner,))
    token = market.create('deploy-local-agialpha-test-fixture', artifacts['TestAsset'], ('string', 'uint8', 'uint256'),
                          ('AGIALPHA-TEST', 6, FIXTURE_SUPPLY))
    pair = market.pair(factory, artifacts, (token, wrapped))
    router = market.create('deploy-original-v2-router', artifacts['UniswapV2Router02'], ('address', 'address'), (factory, wrapped))
    market.call('fund-test-asset-liquidity-supplier', OWNER, token, 'transfer(address,uint256)', (other, 2_000_000_000))
    for label, actor, contributor, asset_amount, native_amount in (
        ('first-native-position', OWNER, owner, 5_000_000_000, 5_000_000),
        ('second-native-position', OTHER, other, 1_000_000_000, 1_000_000),
    ):
        market.approve(actor, token, router, asset_amount)
        before = market.native(actor)
        market.call(label, actor, router, 'addLiquidityETH(address,uint256,uint256,uint256,address,uint256)',
                    (token, asset_amount, asset_amount, native_amount, contributor, market.deadline), value=native_amount)
        require(market.native(actor) == before - native_amount - market.fee, 'Position charged a different native amount')
        require(market.collateral(wrapped) == market.balance(wrapped, pair), 'Liquidity position left stray wrapped liabilities')

    quantity = 50_000
    before = market.native(OTHER), market.balance(token, other)
    snap = market.reserves(pair, wrapped, token)
    output = exact_input(*snap, quantity)
    result = market.call('swap-native-test-exact-input', OTHER, router, 'swapExactETHForTokens(uint256,address[],address,uint256)',
                         (output, (wrapped, token), other, market.deadline), value=quantity)
    require(decode(['uint256[]'], bytes.fromhex(result['output']))[0] == (quantity, output)
            and market.native(OTHER) == before[0] - quantity - market.fee and market.balance(token, other) == before[1] + output,
            'Native exact-input fill differs')
    snap = market.reserves(pair, token, wrapped)
    wanted = 12_345
    limit = exact_output(*snap, wanted)
    market.approve(OTHER, token, router, limit)
    before = market.native(OTHER), market.balance(token, other)
    result = market.call('swap-back-to-native-test-exact-output', OTHER, router, 'swapTokensForExactETH(uint256,uint256,address[],address,uint256)',
                         (wanted, limit, (token, wrapped), other, market.deadline))
    require(decode(['uint256[]'], bytes.fromhex(result['output']))[0] == (limit, wanted)
            and market.native(OTHER) == before[0] + wanted - market.fee and market.balance(token, other) == before[1] - limit,
            'Native exact-output fill differs')
    before = market.native(OTHER), market.reserves(pair, wrapped, token), market.collateral(wrapped)
    market.call('refuse-expired-payable-quote', OTHER, router, 'swapExactETHForTokens(uint256,address[],address,uint256)',
                (1, (wrapped, token), other, market.chain.state['certified_time']['timestamp']),
                'UniswapV2Router: EXPIRED', value=777)
    require((market.native(OTHER) + market.fee, market.reserves(pair, wrapped, token), market.collateral(wrapped)) == before,
            'Expired payable swap changed native balances or reserves')

    for actor, account in ((OTHER, other), (OWNER, owner)):
        shares = market.balance(pair, account)
        reserves = market.reserves(pair, token, wrapped)
        supply = market.view(pair, 'totalSupply()')
        expected = tuple(value * shares // supply for value in reserves)
        market.approve(actor, pair, router, shares)
        before = market.native(actor), market.balance(token, account)
        trade = market.call('remove-all-redeemable-shares-to-native-test', actor, router,
                            'removeLiquidityETH(address,uint256,uint256,uint256,address,uint256)',
                            (token, shares, *expected, account, market.deadline))
        require(decode(['uint256', 'uint256'], bytes.fromhex(trade['output'])) == expected
                and market.native(actor) == before[0] + expected[1] - market.fee and market.balance(token, account) == before[1] + expected[0],
                'Liquidity withdrawal did not release exact native value')
    addresses = {'token': token, 'wrapped': wrapped, 'pair': pair, 'router': router, 'factory': factory}
    return {'addresses': addresses, 'native_decimals': precision, 'exact_input_raw': [quantity, output],
            'exact_output_raw': [limit, wanted], 'terminal_market': market.terminal_market(**addresses)}


def produce(args):
    from qualification.revm_prague_reader.signed_trial import _network

    require(re.fullmatch(r'[0-9a-f]{40}', args.source), 'Select an exact producer source revision')
    root = args.archive
    require(not root.exists(), 'Choose a new tender archive directory')
    artifacts, pins = load_tender(args.packages, args.solc)
    with operator_launcher(1):
        backend = StandardCrypto(memory_library=args.libcrypto)
        fixture, genesis = _network(args.source, backend, evidence_domain='sovereign-exchange-native-tender-v1')
        market = NativeCampaign(fixture)
        market.initial_supply = sdk.native_supply(market.chain)['total']
        economic = workload(market, artifacts)
    (root / 'seals').mkdir(parents=True)
    for height, seal in enumerate(fixture.seals, 1):
        wallet.write_json(root / 'seals' / f'{height:08d}.json', seal)
    checkpoint = state_head(market.chain)
    wallet.write_json(root / 'genesis.json', genesis)
    wallet.write_json(root / 'checkpoint.json', checkpoint)
    wallet.write_json(root / 'production.json', {'schema': 'sovereign.exchange.native-tender.v1',
                     'producer_source': args.source, 'inputs': pins, 'checkpoint': checkpoint,
                     'economic': economic, 'native_signed_actions': market.receipts})
    return {'checkpoint_sha256': digest_file(root / 'checkpoint.json'), 'production_sha256': digest_file(root / 'production.json'),
            'height': checkpoint['height'], 'signed_actions': len(market.receipts), 'economic': economic}


def verify(args):
    root = args.archive
    for name, expected in (('production.json', args.report_sha256), ('checkpoint.json', args.checkpoint_sha256)):
        require(digest_file(root / name) == expected, f'{name} differs from the independently selected pin')
    report = wallet.read_json(root / 'production.json')
    checkpoint = wallet.read_json(root / 'checkpoint.json')
    require(report['schema'] == 'sovereign.exchange.native-tender.v1' and report['checkpoint'] == checkpoint,
            'Tender evidence and checkpoint disagree')
    rows = report['native_signed_actions']
    require([row['height'] for row in rows] == list(range(6, checkpoint['height'] + 1)),
            'Tender campaign does not match its block roster')
    genesis = wallet.read_json(root / 'genesis.json')
    read = seal_reader(root / 'seals')
    with operator_launcher(1), closing(NativeHistory(genesis, checkpoint['chain_id'], read, retain_blocks=False,
                                                      backend=KeylessCrypto(memory_library=args.libcrypto))) as observer:
        market = NativeCampaign(observer)
        for row in rows:
            height = row['height']
            observer.advance(height, ledger.block_id(read(height)['native_block']['body']))
            require(observer.ledger.state['compute']['receipts'].get(row['transaction']) == row['receipt']
                    and market.tracked_funds() == row['funds'], f'Certified tender receipt or balance differs at {height}')
        observer.advance(checkpoint['height'], checkpoint['block_id'])
        require(state_head(observer.ledger) == checkpoint, 'Tender checkpoint differs after replay')
        economic = report['economic']
        addresses = economic['addresses']
        require(market.view(addresses['wrapped'], 'decimals()') == economic['native_decimals'] == genesis['native_asset']['decimals']
                and market.terminal_market(**addresses) == economic['terminal_market'],
                'Replayed wrapped liabilities or liquidity differ')
    return {'status': 'VERIFIED', 'height': checkpoint['height'], 'matched_signed_actions': len(rows),
            'settled_native_fees_raw': sum(row['receipt']['fee'] for row in rows),
            'signing_keys_used': False, 'terminal_market': economic['terminal_market']}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--libcrypto', required=True, type=Path)
    modes = parser.add_subparsers(dest='mode', required=True)
    create = modes.add_parser('produce')
    create.add_argument('--source', required=True)
    create.add_argument('--packages', required=True, type=Path)
    create.add_argument('--solc', required=True, type=Path)
    create.add_argument('archive', type=Path)
    inspect = modes.add_parser('verify')
    inspect.add_argument('--report-sha256', required=True)
    inspect.add_argument('--checkpoint-sha256', required=True)
    inspect.add_argument('archive', type=Path)
    args = parser.parse_args()
    print(json.dumps(produce(args) if args.mode == 'produce' else verify(args), sort_keys=True, indent=2))


if __name__ == '__main__':
    main()
