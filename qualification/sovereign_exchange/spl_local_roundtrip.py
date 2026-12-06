"""Exercise a direct signed SPL TEST lock and return through an isolated RC.12 history."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

from eth_abi import encode
from eth_hash.auto import keccak
from solders.account import Account
from solders.instruction import Instruction
from solders.keypair import Keypair
from solders.litesvm import LiteSVM
from solders.message import Message
from solders.pubkey import Pubkey
from solders.system_program import CreateAccountParams, create_account
from solders.transaction import VersionedTransaction
from solders.transaction_metadata import TransactionMetadata
from spl.token import _layouts, instructions, models
from spl.token.constants import TOKEN_PROGRAM_ID

from cryptogenesis import sdk, wallet
from cryptogenesis.codec import canonical, digest
from qualification.checkpoint_sync import state_head
from qualification.erc4626_portability.qualify import certified_prague_fixture
from qualification.prague_live_launcher import operator_launcher
from qualification.sovereign_exchange.artifacts import require
from qualification.sovereign_exchange.bridge_trial import _archive, _compile, _keyless
from qualification.sovereign_exchange.trial import Campaign, OTHER, OWNER
from qualification.unified_network import StandardCrypto


MEMO = Pubkey.from_string('MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr')
INITIAL_LAMPORTS = 1_000_000_000
INITIAL_TEST = 4_000_000
LOCKED_TEST = 765_432
DECIMALS = 6
SCALE = 10**12
RETURN_NONCE = sha256(b'direct-spl-return').digest()
RECEIPT_ORDER = ('initialize-disposable-spl-test-mint', 'direct-spl-lock', 'direct-spl-return')


def source_vm(payer):
    vm = LiteSVM().with_sigverify(True)
    vm.set_account(payer, Account(INITIAL_LAMPORTS, b'', Pubkey.default()))
    require(vm.get_account(TOKEN_PROGRAM_ID).executable and vm.get_account(MEMO).executable,
            'The source TEST runtime lacks the official token or memo program')
    return vm


def balance(vm, address, mint, owner):
    account = vm.get_account(address)
    require(account.owner == TOKEN_PROGRAM_ID, 'Source account belongs to a different token program')
    data = _layouts.ACCOUNT_LAYOUT.parse(account.data)
    require(bytes(mint) == data.mint and bytes(owner) == data.owner, 'Source account mint or custody differs')
    return data.amount


def execute(vm, transaction, label):
    message_hash = transaction.verify_and_hash_message()
    receipt = vm.send_transaction(transaction)
    require(isinstance(receipt, TransactionMetadata), f'Unexpected SPL result for {label}: {receipt}')
    require(receipt.signature() == transaction.signatures[0], 'Source signed transaction and runtime receipt differ')
    return {'label': label, 'signature': str(receipt.signature()), 'message_hash': str(message_hash),
            'signed_transaction_hex': bytes(transaction).hex(), 'fee_lamports': receipt.fee(),
            'compute_units': receipt.compute_units_consumed(), 'logs': receipt.logs()}


def send(vm, payer, signers, program, label, evidence):
    message = Message.new_with_blockhash(program, payer.pubkey(), vm.latest_blockhash())
    transaction = VersionedTransaction(message, signers)
    result = execute(vm, transaction, label)
    evidence.append(result)
    return result


def token_transfer(sender, mint, recipient, owner, amount, memo):
    return [instructions.transfer_checked(models.TransferCheckedParams(
            program_id=TOKEN_PROGRAM_ID, source=sender, mint=mint, dest=recipient,
            owner=owner, amount=amount, decimals=DECIMALS)), Instruction(MEMO, memo, [])]


def return_claim(bridge, route, native_holder):
    return keccak(encode(['address', 'bytes32', 'uint8', 'address', 'bytes32'],
                         [bridge, route, 1, native_holder, RETURN_NONCE]))


def replay_source(scope, receipts, native_bridge, native_holder):
    require(scope.get('source_network') == 'local-litesvm' and scope.get('precision') == DECIMALS,
            'Unsupported direct SPL qualification scope')
    require(tuple(row['label'] for row in receipts) == RECEIPT_ORDER, 'Direct SPL receipt sequence differs')
    payer = Pubkey.from_string(scope['source_owner'])
    custody = Pubkey.from_string(scope['source_custody_owner'])
    mint = Pubkey.from_string(scope['mint'])
    user_tokens = instructions.get_associated_token_address(payer, mint)
    escrow = instructions.get_associated_token_address(custody, mint)
    require(str(escrow) == scope['escrow_ata'] and scope['source_token_program'] == str(TOKEN_PROGRAM_ID),
            'Source program or fixture custody differs')
    replay = source_vm(payer)
    route = sha256(canonical(scope)).digest()
    expected_memos = {
        'direct-spl-lock': {'route': route.hex(), 'settlement': native_bridge, 'recipient': native_holder,
                            'purpose': 'deposit'},
        'direct-spl-return': {'route': route.hex(), 'settlement': native_bridge,
                              'claim': return_claim(native_bridge, route, native_holder).hex(), 'purpose': 'redemption'},
    }
    require(str(replay.latest_blockhash()) == scope['initial_blockhash'], 'Source fixture anchors differ')
    for row in receipts:
        signed = VersionedTransaction.from_bytes(bytes.fromhex(row['signed_transaction_hex']))
        require(row == execute(replay, signed, row['label']), 'Keyless signed SPL replay differs')
        if row['label'] in expected_memos:
            keys = signed.message.account_keys
            (memo,) = (json.loads(bytes(ix.data)) for ix in signed.message.instructions if keys[ix.program_id_index] == MEMO)
            require(memo == expected_memos[row['label']],
                    'Signed source memo differs from the admitted transfer or return')
    minted = _layouts.MINT_LAYOUT.parse(replay.get_account(mint).data)
    require(minted.supply == INITIAL_TEST and minted.decimals == DECIMALS and minted.freeze_authority_option == 0,
            'Replayed SPL mint state differs')
    return {'escrow': balance(replay, escrow, mint, custody), 'owner': balance(replay, user_tokens, mint, payer)}


def run(args):
    args.output.mkdir()
    artifacts, inputs = _compile(args.solc, args.packages)
    origin_holder, custody, mint = Keypair(), Keypair(), Keypair()
    payer, custodian, mint_id = (key.pubkey() for key in (origin_holder, custody, mint))
    source = source_vm(payer)
    initial_hash = str(source.latest_blockhash())
    user_tokens = instructions.get_associated_token_address(payer, mint_id)
    escrow = instructions.get_associated_token_address(custodian, mint_id)
    evidence = []
    mint_size = _layouts.MINT_LAYOUT.sizeof()
    send(source, origin_holder, [origin_holder, mint], [
        create_account(CreateAccountParams(from_pubkey=payer, to_pubkey=mint_id,
                      lamports=source.minimum_balance_for_rent_exemption(mint_size), space=mint_size, owner=TOKEN_PROGRAM_ID)),
        instructions.initialize_mint2(models.InitializeMint2Params(decimals=DECIMALS, program_id=TOKEN_PROGRAM_ID,
                                      mint=mint_id, mint_authority=payer)),
        instructions.create_associated_token_account(payer, payer, mint_id),
        instructions.create_associated_token_account(payer, custodian, mint_id),
        instructions.mint_to_checked(models.MintToCheckedParams(program_id=TOKEN_PROGRAM_ID, mint=mint_id,
                                     dest=user_tokens, mint_authority=payer, amount=INITIAL_TEST, decimals=DECIMALS)),
    ], RECEIPT_ORDER[0], evidence)

    with operator_launcher(1):
        genesis, fixture = certified_prague_fixture(
            args.source, (OWNER, OTHER), digest('sovereign-bridge-direct-spl-lab-v1', args.source),
            backend=StandardCrypto(memory_library=args.libcrypto), balance_headroom=60_000_000)
        native = Campaign(fixture)
        recipient = native.actors[OTHER]
        opening_native_supply = sdk.native_supply(native.chain)['total']
        scope = {'source_network': 'local-litesvm', 'initial_blockhash': initial_hash, 'mint': str(mint_id),
                 'source_token_program': str(TOKEN_PROGRAM_ID), 'escrow_ata': str(escrow), 'precision': DECIMALS,
                 'source_owner': str(payer), 'source_custody_owner': str(custodian),
                 'destination_genesis_sha256': sha256(canonical(genesis)).hexdigest()}
        route = sha256(canonical(scope)).digest()
        bridge = native.create('deploy-spl-test-settlement', artifacts['BridgeTestSettlement'],
                               ('address', 'bytes32', 'uint8'), (native.actors[OWNER], route, DECIMALS))
        lock_memo = canonical({'route': route.hex(), 'settlement': bridge, 'recipient': recipient, 'purpose': 'deposit'})
        lock = send(source, origin_holder, [origin_holder], token_transfer(
            user_tokens, mint_id, escrow, payer, LOCKED_TEST, lock_memo), 'direct-spl-lock', evidence)
        require(balance(source, escrow, mint_id, custodian) == LOCKED_TEST
                and balance(source, user_tokens, mint_id, payer) == INITIAL_TEST - LOCKED_TEST,
                'Signed SPL lock differs from the enrolled amount')
        entry = sha256(canonical({'route': route.hex(), 'source_signature': lock['signature']})).digest()
        native.call('admit-observed-spl-transfer', OWNER, bridge, 'admit(bytes32,bytes32,address,uint256)',
                    (entry, bytes(payer), recipient, LOCKED_TEST))
        native.call('issue-spl-backed-test-claim', OTHER, bridge, 'issue(bytes32)', (entry,))
        amount = LOCKED_TEST * SCALE
        require(native.balance(bridge, recipient) == amount, 'Native SPL claim differs from the source debit')
        native.call('burn-native-claim-for-spl-return', OTHER, bridge, 'redeem(bytes32,bytes32,uint256)',
                    (RETURN_NONCE, bytes(payer), amount))
        claim = return_claim(bridge, route, recipient)
        requested = native.view(bridge, 'claims(bytes32)', (claim,), ('bytes32', 'uint256', 'bytes32', 'bytes32'))
        require(requested == (bytes(payer), amount, bytes(32), bytes(32)), 'Native return differs from the reviewed SPL claim')
        release_memo = canonical({'route': route.hex(), 'settlement': bridge, 'claim': claim.hex(), 'purpose': 'redemption'})
        release = send(source, origin_holder, [origin_holder, custody], token_transfer(
            escrow, mint_id, user_tokens, custodian, LOCKED_TEST, release_memo), 'direct-spl-return', evidence)
        release_pin = sha256(canonical({'route': route.hex(), 'source_signature': release['signature']})).digest()
        native.call('confirm-spl-return', OWNER, bridge, 'confirmRelease(bytes32,bytes32,bytes32,uint256)',
                    (claim, release_pin, bytes(payer), LOCKED_TEST))
        native.call('refuse-duplicate-spl-return', OWNER, bridge, 'confirmRelease(bytes32,bytes32,bytes32,uint256)',
                    (claim, release_pin, bytes(payer), LOCKED_TEST), 'Payout is not pending')
        checkpoint = state_head(native.chain)
        _archive(args.output, fixture, genesis)
        terminal = _keyless(args.output, genesis, checkpoint, native.receipts, bridge, recipient, args.libcrypto)
        require(all(amount == 0 for amount in terminal['accounting'].values()) and terminal['supply'] == opening_native_supply,
                'Native SPL claim or supply remains outstanding')

    balances = {'escrow': balance(source, escrow, mint_id, custodian), 'owner': balance(source, user_tokens, mint_id, payer)}
    require(balances == {'escrow': 0, 'owner': INITIAL_TEST} == replay_source(scope, evidence, bridge, recipient),
            'Replayed SPL return differs')
    wallet.write_json(args.output / 'checkpoint.json', checkpoint)
    result = {'scope': scope, 'inputs': inputs, 'native_checkpoint': checkpoint, 'native_terminal': terminal['accounting'],
              'native_actions': native.receipts, 'native_bridge': bridge, 'native_holder': recipient,
              'native_supply_raw': opening_native_supply, 'source_receipts': evidence,
              'source_genesis_fixture': {'payer': str(payer), 'lamports': INITIAL_LAMPORTS}, 'source_terminal': balances,
              'source_keyless_replay': True, 'native_keyless_replay': True, 'public_source_consensus': False}
    (args.output / 'direct-spl-roundtrip.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    return {'source_transactions': len(evidence), 'native_blocks': checkpoint['height'],
            'native_actions': len(native.receipts), 'returned_source_test_raw': LOCKED_TEST, 'terminal_source': balances}


def verify(args):
    root = args.output
    raw = (root / 'direct-spl-roundtrip.json').read_bytes()
    require(sha256(raw).hexdigest() == args.receipt_sha256, 'Direct SPL receipt differs from the selected digest')
    result = json.loads(raw)
    scope = result['scope']
    require(result.get('public_source_consensus') is False, 'This receipt requires the isolated SPL TEST scope')
    balances = replay_source(scope, result['source_receipts'], result['native_bridge'], result['native_holder'])
    require(balances == result['source_terminal'] == {'escrow': 0, 'owner': INITIAL_TEST}, 'SPL balances differ')
    checkpoint = wallet.read_json(root / 'checkpoint.json')
    genesis = wallet.read_json(root / 'genesis.json')
    require(checkpoint == result['native_checkpoint']
            and sha256(canonical(genesis)).hexdigest() == scope['destination_genesis_sha256'],
            'Native checkpoint or genesis differs')
    with operator_launcher(1):
        native = _keyless(root, genesis, checkpoint, result['native_actions'], result['native_bridge'],
                          result['native_holder'], args.libcrypto)
    require(native['route'] == sha256(canonical(scope)).hexdigest()
            and native['accounting'] == result['native_terminal'] and all(value == 0 for value in native['accounting'].values())
            and native['supply'] == result['native_supply_raw'], 'Native route or terminal claim differs')
    return {'status': 'DIRECT_SPL_LOCAL_KEYLESS_REPLAY_VERIFIED', 'source_transactions': len(result['source_receipts']),
            'native_blocks': checkpoint['height'], 'native_actions': len(result['native_actions']), 'terminal_source': balances}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--source')
    parser.add_argument('--receipt-sha256')
    for name in ('output', 'libcrypto'):
        parser.add_argument('--' + name, required=True, type=Path)
    for name in ('solc', 'packages'):
        parser.add_argument('--' + name, type=Path)
    args = parser.parse_args()
    if not args.receipt_sha256 and not (args.source and args.solc and args.packages):
        parser.error('Provide the producer source, compiler and packages')
    print(json.dumps(verify(args) if args.receipt_sha256 else run(args), sort_keys=True))


if __name__ == '__main__':
    main()
