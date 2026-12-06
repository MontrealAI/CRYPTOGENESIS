"""Qualify a signed local Ethereum to RC.12 TEST escrow round trip and refund."""

from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import re
from tarfile import open as open_tar
from tempfile import TemporaryDirectory

from eth_abi import decode, encode
from eth_hash.auto import keccak

from cryptogenesis import ledger, sdk, wallet
from cryptogenesis.codec import canonical, digest
from qualification.checkpoint_sync import state_head
from qualification.erc4626_portability import geth_reference as origin
from qualification.erc4626_portability.qualify import certified_prague_fixture
from qualification.native_history import NativeHistory, seal_reader
from qualification.prague_live_launcher import operator_launcher
from qualification.unified_network import StandardCrypto

from .artifacts import OZ_SOURCES, _fixtures, _member, digest_file, require
from .ethereum_receipts import anchor_digest, build_proof, make_anchor, verify_logs
from .historical_receipt_audit import selected_log
from .trial import Campaign, KeylessCrypto, OTHER, OWNER, _data


DIR = Path(__file__).resolve().parent
GETH_SHA256 = '0abd10aa1ade75ef4caab7a18cfd2a5b3cdc8ba2ef2acdba5a3bf749ffb406a2'
SYSTEM_ALLOC_SHA256 = '5a79b3cfd610218e249892ac3dbcded3ae00621cde308f9779d47faff4f1e6e1'
EXTRA_SOURCES = ('token/ERC20/utils/SafeERC20.sol', 'interfaces/IERC1363.sol', 'interfaces/IERC20.sol',
                 'interfaces/IERC165.sol', 'utils/introspection/IERC165.sol', 'utils/ReentrancyGuard.sol',
                 'utils/StorageSlot.sol')
INITIAL_BALANCE = 1_000_000_000
SCALE = 10**12


def _event(signature):
    return '0x' + keccak(signature.encode()).hex()


def _topic_address(address):
    return '0x' + address[2:].rjust(64, '0')


def _units(amount):
    return '0x' + amount.to_bytes(32, 'big').hex()


def _bytes32(value):
    return bytes.fromhex(value.removeprefix('0x'))


def _compile(compiler, packages):
    release = json.loads((DIR / 'inputs.json').read_bytes())
    oz = release['packages']['openzeppelin']
    upstream = packages / oz['file']
    require(digest_file(upstream) == oz['sha256'], 'OpenZeppelin archive differs from its pin')
    with open_tar(upstream) as archive:
        imports = {f'@openzeppelin/contracts/{name}': _member(archive, name).decode()
                   for name in (*OZ_SOURCES, *EXTRA_SOURCES)}
    names = ('BridgeTestAsset', 'BridgeTestEscrow', 'BridgeTestSettlement')
    artifacts, bindings = _fixtures(compiler, release['compiler'], imports, fixture='BridgeTest.sol', names=names)
    return artifacts, {'compiler': release['compiler'], 'openzeppelin': oz, 'compilation': bindings,
                       'artifact_creation_sha256': {name: sha256(bytes.fromhex(v['creation'])).hexdigest()
                                                    for name, v in artifacts.items()}}


def _send(rpc, keys, addresses, role, label, history, contract, data, *, status=1):
    receipt = origin.submit(rpc, addresses[role], keys[role], contract, data, 8_000_000 if contract is None else 1_000_000)
    require(int(receipt['status'], 16) == status, f'Unexpected source receipt for {label}')
    history.append({name: receipt[name] for name in ('transactionHash', 'blockHash', 'blockNumber', 'gasUsed', 'effectiveGasPrice')}
                   | {'label': label, 'status': status})
    return receipt


def _balance(rpc, token, owner):
    raw = rpc('eth_call', {'to': token, 'data': '0x' + _data('balanceOf(address)', (owner,))}, 'latest')
    return decode(['uint256'], _bytes32(raw))[0]


def _source_event(rpc, genesis, receipt, selected):
    header = rpc('eth_getBlockByNumber', receipt['blockNumber'], False)
    anchor = make_anchor(origin.CHAIN_ID, genesis, header)
    require(anchor['block_hash'] == receipt['blockHash'], 'Local source receipt differs from its execution block')
    receipts = rpc('eth_getBlockReceipts', receipt['blockNumber'])
    proof = build_proof(anchor, receipts, int(receipt['transactionIndex'], 16))
    logs = {}
    for log in selected:
        (position,) = (at for at, row in enumerate(receipt['logs']) if selected_log(row) == log)
        logs[position] = log
    result = verify_logs(anchor, anchor_digest(anchor), proof, logs)
    return {'anchor': anchor, 'proof': proof, 'logs': {str(pos): log for pos, log in logs.items()}, 'verification': result,
            'transaction_hash_observed': receipt['transactionHash']}


def _transfer(asset, sender, recipient, amount):
    return {'address': asset, 'topics': [_event('Transfer(address,address,uint256)'), _topic_address(sender),
                                        _topic_address(recipient)], 'data': _units(amount)}


def _lock_event(escrow, identifier, holder, recipient, amount):
    return {'address': escrow, 'topics': [_event('Locked(bytes32,address,address,uint256)'), '0x' + identifier.hex(),
                                          _topic_address(holder), _topic_address(recipient)], 'data': _units(amount)}


def _release_event(escrow, identifier, receiver, amount):
    return {'address': escrow, 'topics': [_event('Released(bytes32,address,uint256)'), '0x' + identifier.hex(),
                                          _topic_address(receiver)], 'data': _units(amount)}


def _state(chain, bridge, holder):
    names = ('reserve', 'pending', 'owed', 'totalSupply')
    return {name: chain.view(bridge, name + '()') for name in names} | {'holder': chain.balance(bridge, holder)}


def _archive(root, fixture, genesis):
    (root / 'seals').mkdir()
    for height, seal in enumerate(fixture.seals, 1):
        wallet.write_json(root / 'seals' / f'{height:08d}.json', seal)
    wallet.write_json(root / 'genesis.json', genesis)


def _keyless(root, genesis, checkpoint, rows, bridge, holder, libcrypto, claims=()):
    read = seal_reader(root / 'seals')
    with closing(NativeHistory(genesis, checkpoint['chain_id'], read, retain_blocks=False,
                              backend=KeylessCrypto(memory_library=libcrypto))) as history:
        for row in rows:
            height = row['height']
            history.advance(height, ledger.block_id(read(height)['native_block']['body']))
            require(history.ledger.state['compute']['receipts'].get(row['transaction']) == row['receipt'],
                    'Replayed native receipt differs from the certified transition')
        history.advance(checkpoint['height'], checkpoint['block_id'])
        require(state_head(history.ledger) == checkpoint, 'Native checkpoint differs after replay')
        campaign = Campaign(history)
        return {'accounting': _state(campaign, bridge, holder), 'supply': sdk.native_supply(history.ledger)['total'],
                'route': campaign.view(bridge, 'route()', outputs=('bytes32',)).hex(),
                'claims': [campaign.view(bridge, 'claims(bytes32)', (claim,),
                                         ('bytes32', 'uint256', 'bytes32', 'bytes32')) for claim in claims]}


def produce(args):
    require(re.fullmatch(r'[0-9a-f]{40}', args.source), 'Select an exact harness revision')
    require(digest_file(args.geth) == GETH_SHA256, 'Geth differs from the registered reference binary')
    require(digest_file(args.system_alloc) == SYSTEM_ALLOC_SHA256, 'Geth system allocation differs from its pin')
    artifacts, inputs = _compile(args.solc, args.packages)
    args.output.mkdir()
    libcrypto = args.libcrypto
    source_actions, source_evidence = [], {}
    source_amounts = {'ordinary': 1_000_000, 'refundable': 333_333}

    with TemporaryDirectory(prefix='bridge-source-', dir=args.output.parent) as temp, operator_launcher(1):
        evidence = digest('sovereign-exchange-bridge-test-v1', args.source)
        genesis, fixture = certified_prague_fixture(args.source, (OWNER, OTHER), evidence,
                                                    backend=StandardCrypto(memory_library=libcrypto),
                                                    balance_headroom=60_000_000)
        campaign = Campaign(fixture)
        initial_native = sdk.native_supply(campaign.chain)['total']
        holder = campaign.actors[OTHER]
        destination = sha256(canonical(genesis)).digest()
        data = Path(temp) / 'source-dev'
        log = args.output / 'geth-test.log'
        system_alloc = json.loads(args.system_alloc.read_bytes())['alloc']
        keys, addresses, source_genesis_file = origin.fixture_genesis(
            args.geth, data, args.output, ('holder', 'payout'), system_alloc)
        origin.run_cli(args.geth, data, log, 'init', source_genesis_file)
        with origin.rpc_node(args.geth, data, log, True) as rpc:
            genesis_block = rpc('eth_getBlockByNumber', '0x0', False)['hash']
            asset = _send(rpc, keys, addresses, 'holder', 'deploy-known-test-asset', source_actions, None,
                          artifacts['BridgeTestAsset']['creation'])['contractAddress']
            escrow_creation = artifacts['BridgeTestEscrow']['creation'] + encode(
                ['address', 'address', 'bytes32'], [asset, addresses['payout'], destination]).hex()
            escrow = _send(rpc, keys, addresses, 'holder', 'deploy-bounded-source-escrow', source_actions,
                           None, escrow_creation)['contractAddress']
            sender = addresses['holder']
            route_manifest = {'chain_id': origin.CHAIN_ID, 'genesis_hash': genesis_block,
                              'test_asset': asset, 'escrow': escrow, 'source_decimals': 6,
                              'destination_genesis_sha256': destination.hex(),
                              'escrow_code_sha256': sha256(_bytes32(rpc('eth_getCode', escrow, 'latest'))).hexdigest()}
            route = sha256(canonical(route_manifest)).digest()
            bridge = campaign.create('deploy-native-settlement', artifacts['BridgeTestSettlement'],
                                     ('address', 'bytes32', 'uint8'), (campaign.actors[OWNER], route, 6))
            _send(rpc, keys, addresses, 'holder', 'approve-exact-test-escrow-limit', source_actions, asset,
                  _data('approve(address,uint256)', (escrow, sum(source_amounts.values()))))
            identifiers = {}
            for name, amount in source_amounts.items():
                nonce = sha256(name.encode()).digest()
                identifier = keccak(encode(['address', 'uint256', 'address', 'bytes32'],
                                           [escrow, origin.CHAIN_ID, sender, nonce]))
                identifiers[name] = identifier
                receipt = _send(rpc, keys, addresses, 'holder', 'lock-' + name, source_actions, escrow,
                                _data('lock(bytes32,address,uint256)', (nonce, holder, amount)))
                source_evidence['lock-' + name] = _source_event(rpc, genesis_block, receipt, [
                    _transfer(asset, sender, escrow, amount), _lock_event(escrow, identifier, sender, holder, amount)])
            require(_balance(rpc, asset, escrow) == sum(source_amounts.values()), 'Source escrow lock balance differs')

        normal, refundable = identifiers.values()
        register = 'admit(bytes32,bytes32,address,uint256)'
        sender_field = _bytes32(_topic_address(sender))
        ordinary_input = (normal, sender_field, holder, source_amounts['ordinary'])
        campaign.call('refuse-unadmitted-issuance', OTHER, bridge, 'issue(bytes32)', (normal,), 'Deposit is not pending')
        campaign.call('refuse-unauthorized-admission', OTHER, bridge, register, ordinary_input, 'Source evidence authority required')
        campaign.call('accept-proven-source-deposit', OWNER, bridge, register, ordinary_input)
        campaign.call('refuse-duplicate-deposit', OWNER, bridge, register, ordinary_input, 'Invalid or repeated source event')
        campaign.call('issue-backed-test-claim', OTHER, bridge, 'issue(bytes32)', (normal,))
        amount = source_amounts['ordinary'] * SCALE
        require(campaign.balance(bridge, holder) == amount, 'Native issuance amount differs')
        nonce = sha256(b'ordinary-redemption').digest()
        redeem = 'redeem(bytes32,bytes32,uint256)'
        campaign.call('refuse-nonrepresentable-redemption', OTHER, bridge, redeem,
                      (nonce, sender_field, amount - 1), 'Nonrepresentable redemption')
        campaign.call('burn-exact-native-redemption', OTHER, bridge, redeem, (nonce, sender_field, amount))
        campaign.call('accept-refundable-source-deposit', OWNER, bridge, register,
                      (refundable, sender_field, holder, source_amounts['refundable']))
        campaign.call('refuse-refund-without-recipient', OWNER, bridge, 'cancel(bytes32)', (refundable,), 'Refund is unavailable')
        campaign.call('move-deposit-to-refund', OTHER, bridge, 'cancel(bytes32)', (refundable,))
        campaign.call('refuse-issue-after-refund', OWNER, bridge, 'issue(bytes32)', (refundable,), 'Deposit is not pending')

        claim_ids = {
            'ordinary': keccak(encode(['address', 'bytes32', 'uint8', 'address', 'bytes32'], [bridge, route, 1, holder, nonce])),
            'refundable': keccak(encode(['address', 'bytes32', 'uint8', 'bytes32'], [bridge, route, 0, refundable])),
        }
        pending = args.output / 'pending'
        pending.mkdir()
        checkpoint = state_head(campaign.chain)
        _archive(pending, fixture, genesis)
        wallet.write_json(pending / 'checkpoint.json', checkpoint)
        recovered = _keyless(pending, genesis, checkpoint, campaign.receipts, bridge, holder, libcrypto, claim_ids.values())
        require(recovered['accounting']['owed'] == sum(source_amounts.values()) * SCALE
                and recovered['accounting']['totalSupply'] == 0
                and [item[1] for item in recovered['claims']] == [item * SCALE for item in source_amounts.values()]
                and all(item[0] == sender_field and item[3] == bytes(32) for item in recovered['claims']),
                'Recovered native evidence does not authorize the exact scoped payouts')

        with origin.rpc_node(args.geth, data, log, True) as rpc:
            require(rpc('eth_getBlockByNumber', '0x0', False)['hash'] == genesis_block
                    and _balance(rpc, asset, escrow) == sum(source_amounts.values()), 'Resumed source escrow differs')
            used_evidence = None
            for name, claim in claim_ids.items():
                raw_amount = source_amounts[name]
                call = _data('release(bytes32,address,uint256)', (claim, sender, raw_amount))
                _send(rpc, keys, addresses, 'holder', 'refuse-source-release-without-authority-' + name,
                      source_actions, escrow, call, status=0)
                receipt = _send(rpc, keys, addresses, 'payout', 'release-' + name, source_actions, escrow, call)
                proof = _source_event(rpc, genesis_block, receipt, [
                    _transfer(asset, escrow, sender, raw_amount), _release_event(escrow, claim, sender, raw_amount)])
                source_evidence['release-' + name] = proof
                evidence = sha256(canonical(proof)).digest()
                confirm = 'confirmRelease(bytes32,bytes32,bytes32,uint256)'
                if used_evidence is not None:
                    campaign.call('refuse-reuse-of-release-evidence', OWNER, bridge, confirm,
                                  (claim, used_evidence, sender_field, raw_amount), 'Release evidence already used or empty')
                campaign.call('refuse-release-amount-substitution', OWNER, bridge, confirm,
                              (claim, evidence, sender_field, raw_amount + 1), 'Release differs from the claim')
                campaign.call('confirm-proven-release-' + name, OWNER, bridge, confirm,
                              (claim, evidence, sender_field, raw_amount))
                campaign.call('refuse-duplicate-native-confirmation', OWNER, bridge, confirm,
                              (claim, evidence, sender_field, raw_amount), 'Payout is not pending')
                used_evidence = evidence
                _send(rpc, keys, addresses, 'payout', 'refuse-source-payout-replay-' + name,
                      source_actions, escrow, call, status=0)
            balances = {'escrow': _balance(rpc, asset, escrow), 'holder': _balance(rpc, asset, sender)}
            require(balances == {'escrow': 0, 'holder': INITIAL_BALANCE}, 'Terminal source balances differ')

        archive_file = args.output / 'geth-history.rlp'
        origin.run_cli(args.geth, data, log, 'export', archive_file)
        cold = Path(temp) / 'source-keyless'
        origin.run_cli(args.geth, cold, log, 'init', source_genesis_file)
        origin.run_cli(args.geth, cold, log, 'import', archive_file)
        with origin.rpc_node(args.geth, cold, log, False) as rpc:
            require(_balance(rpc, asset, escrow) == 0 and _balance(rpc, asset, sender) == INITIAL_BALANCE,
                    'Keyless source recovery differs from final balances')
            for row in source_evidence.values():
                header = rpc('eth_getBlockByNumber', hex(row['anchor']['number']), False)
                require(make_anchor(origin.CHAIN_ID, genesis_block, header) == row['anchor'], 'Recovered source anchor differs')

        checkpoint = state_head(campaign.chain)
        _archive(args.output, fixture, genesis)
        terminal = _keyless(args.output, genesis, checkpoint, campaign.receipts, bridge, holder, libcrypto)
        require(all(value == 0 for value in terminal['accounting'].values()) and terminal['supply'] == initial_native,
                'Terminal native liabilities or monetary supply changed')

    wallet.write_json(args.output / 'checkpoint.json', checkpoint)
    report = {'schema': 'sovereign.exchange.bridge-test-receipt.v1', 'producer_source': args.source,
              'scope': 'Disposable Ethereum developer chain and locally administered four-validator RC.12 TEST history.',
              'inputs': inputs, 'route': route_manifest, 'native_bridge': bridge, 'native_holder': holder,
              'source_balances': balances, 'source_signed_transactions': source_actions, 'source_proofs': source_evidence,
              'source_archive_sha256': digest_file(args.output / 'geth-history.rlp'), 'native_signed_actions': campaign.receipts,
              'native_checkpoint': checkpoint, 'native_supply_raw': initial_native, 'native_terminal': terminal['accounting']}
    (args.output / 'bridge-trial.json').write_text(json.dumps(report, sort_keys=True, indent=2) + '\n')
    return {'signed_source_actions': len(source_actions), 'signed_native_actions': len(campaign.receipts),
            'certified_native_blocks': checkpoint['height'], 'proofs': len(source_evidence), 'source_terminal_balances': balances,
            'native_terminal': terminal['accounting'], 'report_sha256': digest_file(args.output / 'bridge-trial.json')}


def verify(args):
    root = args.output
    report_file, checkpoint_file = root / 'bridge-trial.json', root / 'checkpoint.json'
    require(digest_file(report_file) == args.report_sha256 and digest_file(checkpoint_file) == args.checkpoint_sha256,
            'Bridge report or native checkpoint differs from the selected digest')
    require(digest_file(args.geth) == GETH_SHA256, 'Geth differs from the registered reference binary')
    report, checkpoint = (json.loads(path.read_bytes()) for path in (report_file, checkpoint_file))
    require(report['schema'] == 'sovereign.exchange.bridge-test-receipt.v1' and report['native_checkpoint'] == checkpoint,
            'Unexpected bridge evidence envelope')
    route = report['route']
    genesis = wallet.read_json(root / 'genesis.json')
    require(sha256(canonical(genesis)).hexdigest() == route['destination_genesis_sha256'], 'Native genesis differs')
    require([row['height'] for row in report['native_signed_actions']] == list(range(6, checkpoint['height'] + 1)),
            'Native certificate coverage differs')
    with operator_launcher(1):
        native = _keyless(root, genesis, checkpoint, report['native_signed_actions'], report['native_bridge'],
                          report['native_holder'], args.libcrypto)
    require(native['route'] == sha256(canonical(route)).hexdigest() and native['accounting'] == report['native_terminal']
            and all(value == 0 for value in native['accounting'].values()) and native['supply'] == report['native_supply_raw'],
            'Certified bridge route, outstanding claims or native supply differ')

    history = root / 'geth-history.rlp'
    require(digest_file(history) == report['source_archive_sha256'], 'Source block archive differs')
    with TemporaryDirectory(prefix='bridge-keyless-', dir=root.parent) as staging:
        work = Path(staging)
        data, log = work / 'data', work / 'geth.log'
        origin.run_cli(args.geth, data, log, 'init', root / 'geth-genesis.json')
        origin.run_cli(args.geth, data, log, 'import', history)
        with origin.rpc_node(args.geth, data, log, False) as rpc:
            genesis_hash = rpc('eth_getBlockByNumber', '0x0', False)['hash']
            require(genesis_hash == route['genesis_hash'] and route['chain_id'] == origin.CHAIN_ID,
                    'Recovered source chain differs')
            escrow, asset = route['escrow'], route['test_asset']
            code = _bytes32(rpc('eth_getCode', escrow, 'latest'))
            require(sha256(code).hexdigest() == route['escrow_code_sha256'] and _balance(rpc, asset, escrow) == 0,
                    'Recovered escrow code or terminal reserve differs')
            for row in report['source_signed_transactions']:
                receipts = rpc('eth_getBlockReceipts', row['blockNumber'])
                (actual,) = (value for value in receipts if value['transactionHash'] == row['transactionHash'])
                require(int(actual['status'], 16) == row['status']
                        and all(actual[name] == row[name] for name in ('blockHash', 'gasUsed', 'effectiveGasPrice')),
                        'Signed source transaction differs after import')
            for row in report['source_proofs'].values():
                header = rpc('eth_getBlockByNumber', hex(row['anchor']['number']), False)
                pin = make_anchor(origin.CHAIN_ID, genesis_hash, header)
                result = verify_logs(pin, anchor_digest(pin), row['proof'],
                                     {int(pos): value for pos, value in row['logs'].items()})
                require(result == row['verification'] and row['anchor'] == pin
                        and header['transactions'][result['transaction_index']] == row['transaction_hash_observed'],
                        'Recovered source receipt proof, block or transaction location differs')
    return {'result': 'KEYLESS_LOCAL_BRIDGE_REPLAY_VERIFIED', 'native_height': checkpoint['height'],
            'signed_native_actions': len(report['native_signed_actions']), 'proofs': len(report['source_proofs']),
            'signed_source_actions': len(report['source_signed_transactions']), 'native_terminal': native['accounting']}


def main():
    parser = ArgumentParser(description=__doc__)
    for name in ('geth', 'libcrypto', 'output'):
        parser.add_argument('--' + name, required=True, type=Path)
    for name in ('solc', 'packages', 'system-alloc'):
        parser.add_argument('--' + name, type=Path)
    parser.add_argument('--source')
    parser.add_argument('--report-sha256')
    parser.add_argument('--checkpoint-sha256')
    args = parser.parse_args()
    if args.report_sha256 or args.checkpoint_sha256:
        if not (args.report_sha256 and args.checkpoint_sha256):
            parser.error('Verification requires both independently selected digests')
        result = verify(args)
    else:
        if not (args.source and args.solc and args.packages and args.system_alloc):
            parser.error('Provide the producer source, compiler, upstream packages and system allocation')
        result = produce(args)
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
