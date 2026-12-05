"""Run the unchanged OZ VestingWallet on fresh local installed RC.9 and Geth."""
from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import re
import shlex
import socket
import subprocess
import sys
from time import monotonic, perf_counter_ns, sleep
from urllib.request import ProxyHandler, Request, build_opener

parser = ArgumentParser(description=__doc__)
parser.add_argument('mode', choices=('native', 'native_replay', 'geth', 'geth_prague', 'compare'))
parser.add_argument('--output', required=True, type=Path, help='isolated working and evidence directory')
parser.add_argument('--installed', required=True, type=Path, help='clean official RC.9 wheel install target')
parser.add_argument('--geth', type=Path, help='exact frozen Geth executable for Geth arms')
parser.add_argument('--research', type=Path, help='clean pinned CRYPTOGENESIS V5 fixture helper checkout')
args = parser.parse_args()
HOME = args.output.resolve(strict=True)
INSTALLED = args.installed.resolve(strict=True)
PUBLIC = HOME / 'native-public'
GETH = args.geth
GETH_SHA = '0abd10aa1ade75ef4caab7a18cfd2a5b3cdc8ba2ef2acdba5a3bf749ffb406a2'
RC9 = '055de3aea48d240a2f9cda152abfc3b7a31acbed'
WHEEL = '63a653f2d23df8d5f0097e2ac9795e04b1af72765d770f6656b728c64435c5b2'
LAB = args.research
LAB_SHA = 'd06f4da7b86c3d790c4906722da629f8c73a7cd5'
NATIVE_ROLES = {'sender': 'sponsor-0', 'first': 'sponsor-1', 'second': 'worker-0'}
GAS = {'create': 1_400_000, 'deposit': 100_000, 'unlisted': 390_000,
       'release_one': 390_000, 'duplicate': 390_000}
EXPECTED_ESCROW = {'create': 30, 'deposit': 39, 'unlisted': 39, 'release_one': 0, 'duplicate': 0}
EXPECTED_PAID = {'create': [0, 0], 'deposit': [0, 0], 'unlisted': [0, 0], 'release_one': [39, 0], 'duplicate': [39, 0]}
REFUSED = {'unlisted'}
ARTIFACT_PATH = HOME / 'vesting-wallet-solidity.json'
ARTIFACT = json.loads(ARTIFACT_PATH.read_text())['artifacts']['VestingWallet']


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with Path(path).open('rb') as source:
        h = sha256()
        for block in iter(lambda: source.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def write(name, value):
    (HOME / name).write_text(json.dumps(value, sort_keys=True, indent=2) + '\n')


sys.path.insert(0, str(INSTALLED))
from eth_abi import encode


def operations(addresses):
    args = encode(['address', 'uint64', 'uint64'], [addresses['first'], 1, 1]).hex()
    yield 'create', 30, ARTIFACT['create'] + args
    yield 'deposit', 9, ''
    yield 'unlisted', 0, ARTIFACT['selectors']['transferOwnership(address)'] + encode(['address'], [addresses['second']]).hex()
    yield 'release_one', 0, ARTIFACT['selectors']['release()']
    yield 'duplicate', 0, ARTIFACT['selectors']['release()']


def normalize_logs(logs, addresses):
    words = {address.removeprefix('0x').lower().zfill(64): role for role, address in addresses.items()}
    def normalize(word):
        normalized = word.removeprefix('0x').lower()
        return words.get(normalized, normalized)
    result = []
    for item in logs:
        data = item['data'].removeprefix('0x')
        require(len(data) % 64 == 0, 'unexpected event ABI encoding')
        result.append({'topics': [normalize(topic) for topic in item['topics']],
                       'data': [normalize(data[index:index + 64]) for index in range(0, len(data), 64)]})
    return result


def check_effects(name, status, escrow, paid):
    require((status, escrow, paid) == (name not in REFUSED, EXPECTED_ESCROW[name], EXPECTED_PAID[name]),
            f'{name} did not reproduce the independently registered economic effects')


def bootstrap_native():
    from subprocess import check_output, run
    import qualification
    require(LAB is not None, 'native mode requires a pinned V5 lab helper checkout')
    require(check_output(['git', '-C', str(LAB), 'rev-parse', 'HEAD'], text=True).strip() == LAB_SHA,
            'historical V5 fixture helper has wrong revision')
    run(['git', '-C', str(LAB), 'diff', '--quiet', 'HEAD', '--'], check=True)
    qualification.__path__.append(str(LAB / 'qualification'))
    from qualification.agijobmanager_head_to_head import native_unchanged as enrolled
    return enrolled


def native():
    from cryptogenesis import ledger, sdk, wallet
    from cryptogenesis.submission import transaction_id
    from qualification.checkpoint_sync import state_head
    from sovereign_compute import evm, native_sdk, prague_state_execution
    from sovereign_compute.native_campaign import AS_OF
    enrollment = bootstrap_native()
    PUBLIC.mkdir(mode=0o700)
    seals = PUBLIC / 'seals'
    seals.mkdir(mode=0o700)
    genesis, fixture, reviewer, evidence = enrollment.material()
    wallet.write_json(PUBLIC / 'genesis.json', genesis)
    enrollment.admit(fixture, reviewer, evidence)
    for height, seal in enumerate(fixture.seals, 1):
        wallet.write_json(seals / f'{height:08d}.json', seal)
    fixture.seals.clear()
    opening = fixture.ledger
    require(opening.compute_config()['evm'] == prague_state_execution.PROFILE and opening.quorum == 3,
            'expected exact V5 and three-of-four authorization')
    opening_supply = sdk.native_supply(opening)['total']
    opening_balances = {role: opening._state['accounts'][account]['balance'] for role, account in NATIVE_ROLES.items()}
    roles = {role: '0x' + evm.native_address(opening._state['accounts'][account]['compute_id'])
             for role, account in NATIVE_ROLES.items()}
    contract, rows = None, []
    for name, value, data in operations(roles):
        parent = fixture.ledger
        started = perf_counter_ns()
        payload = {'gas': GAS[name], 'value': value, 'data': data}
        action = 'evm_create' if name == 'create' else 'evm_call'
        if action == 'evm_call':
            payload.update(to=contract, code=evm.code_commitment(ARTIFACT['runtime']))
        entrypoint = NATIVE_ROLES['sender']
        body = parent.transaction('compute', entrypoint, native_sdk.proposal(parent, entrypoint, action, payload)['payload'], valid_for=1)
        signatures = wallet.sign_message(parent.crypto, fixture.keys[entrypoint], ledger.tx_message(body))
        require(set(signatures) == set(ledger.PQ_ONLY_ALGORITHMS), 'both PQ signers are required')
        packet = ledger.envelope(body, signatures)
        fixture.include(packet, timestamp=AS_OF + parent.height + 1)
        elapsed = perf_counter_ns() - started
        chain = fixture.ledger
        seal_path = seals / f'{chain.height:08d}.json'
        wallet.write_json(seal_path, fixture.seals.pop())
        txid = transaction_id(packet)
        receipt = chain._state['compute']['receipts'][txid]
        if name == 'create':
            contract = receipt['evm']['address']
        record = chain._state['compute']['evm'][contract]
        require(record['code'] == ARTIFACT['runtime'], 'mismatched deployed runtime bytecode on RC.9')
        if name in REFUSED:
            require(parent._state['compute']['evm'] == chain._state['compute']['evm'], 'refusal altered EVM state')
        accounts = chain._state['accounts']
        paid = [accounts[NATIVE_ROLES[role]]['balance'] - opening_balances[role] for role in ('first', 'second')]
        check_effects(name, receipt['status'] == 'committed', record['balance'], paid)
        require(sdk.native_supply(chain)['total'] == opening_supply and
                parent._state['accounts'][entrypoint]['balance'] - accounts[entrypoint]['balance'] == receipt['fee'] + value,
                'native supply or sender cash flow differs')
        rows.append({'phase': name, 'transaction': txid, 'height': chain.height, 'elapsed_ns': elapsed,
                     'certified': state_head(chain), 'paid': paid, 'escrow': record['balance'], 'native_receipt': receipt,
                     'normalized_logs': normalize_logs(receipt['evm']['logs'], roles), 'seal_bytes': seal_path.stat().st_size})
    def getter(member):
        answer = prague_state_execution.query(chain, NATIVE_ROLES['sender'], contract,
                                              evm.code_commitment(ARTIFACT['runtime']), ARTIFACT['selectors'][member])
        require(answer['outcome'] == 'success', 'mature wallet certified state read failed')
        return int(answer['output'], 16)
    require(getter('owner()') == int(roles['first'], 16) and getter('released()') == 39
            and getter('releasable()') == 0 and getter('end()') == 2 and AS_OF + chain.height > 2,
            'RC.9 mature wallet state or beneficiary differs')
    write('native-execution.json', {'head': state_head(chain), 'rows': rows, 'contract': contract,
                                   'roles': roles, 'open_balances': opening_balances, 'supply': opening_supply,
                                   'fixture_source': LAB_SHA, 'rc9_source': RC9, 'wheel_sha256': WHEEL,
                                   'scope': 'Local three-of-four dual-PQ fixture, actual certificates, common administration.'})
    print('RC.9 V5 unchanged deployment and all five signed operations certified', flush=True)


def native_replay():
    from cryptogenesis import sdk, wallet
    from qualification.checkpoint_sync import state_head
    from qualification.native_history import NativeHistory, seal_reader
    from qualification.unified_network import StandardCrypto
    from sovereign_compute import prague_state_execution
    from cryptogenesis import ledger
    class VerifyOnlyCrypto(StandardCrypto):
        def sign(self, key, message):
            raise PermissionError('archive verifier cannot sign')
        def generate(self, algorithm):
            raise PermissionError('archive verifier cannot create keys')
    exact = json.loads((HOME / 'native-execution.json').read_text())
    started = perf_counter_ns()
    count = 0
    with closing(NativeHistory(wallet.read_json(PUBLIC / 'genesis.json'), exact['head']['chain_id'],
                               seal_reader(PUBLIC / 'seals'), retain_blocks=False, backend=VerifyOnlyCrypto())) as history:
        for row in exact['rows']:
            pin = row['certified']
            history.advance(row['height'], pin['block_id'])
            state = history.ledger
            require(state_head(state) == pin and sdk.native_supply(state)['total'] == exact['supply']
                    and state.compute_config()['evm'] == prague_state_execution.PROFILE,
                    'stock installed archive height, supply or V5 profile differs')
            rec = state._state['compute']['receipts'][row['transaction']]
            require(row['native_receipt'] == rec, 'archive receipt differs from authenticated execution')
            account_state = state._state['accounts']
            deltas = [account_state[NATIVE_ROLES[r]]['balance'] - exact['open_balances'][r] for r in ('first','second')]
            code = state._state['compute']['evm'][exact['contract']]
            require(code['code'] == ARTIFACT['runtime'], 'archive runtime bytecode differs')
            check_effects(row['phase'], rec['status'] == 'committed', code['balance'], deltas)
            count += 1
    write('native-keyless-restoration.json', {'head': exact['head'], 'certificate_count': exact['head']['height'],
        'application_receipts_verified': count, 'elapsed_ns': perf_counter_ns()-started,
        'public_input_sha256': sha(HOME / 'native-execution.json'), 'wheel_sha256': WHEEL,
        'keyless': True, 'terminal_escrow': 0, 'payouts': [39, 0]})
    print('Independent stock installed-product archive replay passed', flush=True)


def geth(prague=False):
    require(GETH is not None and sha(GETH) == GETH_SHA, 'incorrect or missing Geth binary')
    with closing(socket.socket()) as listener:
        listener.bind(('127.0.0.1', 0))
        port = listener.getsockname()[1]
    opener = build_opener(ProxyHandler({}))
    url = f'http://127.0.0.1:{port}'
    def rpc(method, *params):
        request = Request(url, json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}).encode(),
                          {'Content-Type': 'application/json'})
        with opener.open(request, timeout=8) as response:
            result = json.load(response)
        if 'error' in result:
            raise RuntimeError(f'{method}: {result["error"]}')
        return result['result']
    prefix = 'geth-prague' if prague else 'geth'
    data = HOME / (prefix + ('-dev-data-retry' if prague else '-dev-data'))
    if prague:
        plan = json.loads((HOME / 'geth-genesis.json').read_text())
        for future_fork in ('osakaTime', 'bogotaTime', 'amsterdamTime'):
            plan['config'].pop(future_fork, None)
        password = HOME / 'disposable-genesis-passphrase'
        try:
            password.touch(mode=0o600, exist_ok=False)
            password.write_text('\n')
            result = subprocess.run([str(GETH), '--datadir', str(data), 'account', 'new', '--password', str(password)],
                                    capture_output=True, text=True, check=True, timeout=20)
        finally:
            password.unlink(missing_ok=True)
        matched = re.search(r'Public address of the key: *(0x[0-9a-fA-F]{40})', result.stdout + result.stderr)
        require(matched is not None, 'disposable Geth account did not provide its public address')
        plan['alloc'][matched.group(1)] = {'balance': '0x10000000000000000000000000'}
        write('geth-prague-genesis-config.json', plan)
        with (HOME/'geth-prague-init.log').open('wb') as log:
            subprocess.run([str(GETH), '--datadir', str(data), 'init', str(HOME/'geth-prague-genesis-config.json')],
                           stdout=log, stderr=log, check=True, timeout=30)
    command = [str(GETH), '--datadir', str(data), '--dev', '--dev.period', '0', '--http', '--http.addr', '127.0.0.1',
               '--http.port', str(port), '--http.api', 'eth,net,web3', '--ipcdisable', '--nodiscover', '--maxpeers', '0']
    (HOME / (prefix + '-command.txt')).write_text(shlex.join(command) + '\n')
    with (HOME / (prefix + '-dev.log')).open('wb') as log:
        process = subprocess.Popen(command, stdout=log, stderr=log)
        try:
            stop = monotonic() + 20
            while True:
                if process.poll() is not None:
                    raise RuntimeError('Geth developer process exited before readiness')
                try:
                    chain_id = rpc('eth_chainId')
                    break
                except OSError:
                    if monotonic() > stop:
                        raise TimeoutError('Geth did not become ready')
                    sleep(0.05)
            sender, = rpc('eth_accounts')
            roles = {'sender': sender, 'first': '0x' + 'a7' * 20, 'second': '0x' + 'a8' * 20}
            def send(payload):
                started = perf_counter_ns()
                tx = rpc('eth_sendTransaction', {'from': sender} | payload)
                for _ in range(400):
                    try:
                        rec = rpc('eth_getTransactionReceipt', tx)
                    except RuntimeError as error:
                        if 'transaction indexing is in progress' not in str(error):
                            raise
                        rec = None
                    if rec is not None:
                        return tx, rec, perf_counter_ns()-started
                    sleep(0.005)
                raise TimeoutError('local Geth receipt not found')
            # Open both recipient accounts outside the measured workload.
            for role in ('first', 'second'):
                _, rec, _ = send({'to': roles[role], 'value': '0x1', 'gas': '0x5208'})
                require(rec['status'] == '0x1', 'Geth fixture recipient funding failed')
            open_balances = {role: int(rpc('eth_getBalance', addr, 'latest'),16) for role,addr in roles.items()}
            contract, rows = None, []
            for name, value, calldata in operations(roles):
                initial = int(rpc('eth_getBalance',sender,'latest'),16)
                payload = {'gas': hex(GAS[name]), 'value': hex(value), 'data': '0x' + calldata}
                if contract is not None:
                    payload['to'] = contract
                tx, rec, elapsed = send(payload)
                contract = rec['contractAddress'] if name == 'create' else contract
                require(rpc('eth_getCode', contract, 'latest') == '0x' + ARTIFACT['runtime'], 'Geth runtime bytes differ')
                escrow = int(rpc('eth_getBalance', contract, 'latest'),16)
                paid = [int(rpc('eth_getBalance', roles[role], 'latest'),16) - open_balances[role] for role in ('first','second')]
                check_effects(name, rec['status'] == '0x1', escrow, paid)
                gas, price = int(rec['gasUsed'],16), int(rec['effectiveGasPrice'],16)
                fee = price * gas
                block = rpc('eth_getBlockByHash', rec['blockHash'], False)
                tip_credit = (price - int(block['baseFeePerGas'],16)) * gas if block['miner'].lower() == sender.lower() else 0
                require(initial-int(rpc('eth_getBalance',sender,'latest'),16) == value+fee-tip_credit,
                        'Geth sender cash flow differs')
                rows.append({'phase':name, 'transaction':tx, 'receipt':rec, 'elapsed_ns':elapsed, 'fee_wei':fee,
                             'payer_as_block_fee_recipient_credit_wei':tip_credit,
                             'paid':paid, 'escrow':escrow, 'normalized_logs':normalize_logs(rec['logs'],roles)})
            def getter(member):
                return rpc('eth_call', {'to': contract, 'data': '0x' + ARTIFACT['selectors'][member]}, 'latest')
            require(int(getter('owner()'), 16) == int(roles['first'], 16) and int(getter('released()'), 16) == 39
                    and int(getter('releasable()'), 16) == 0 and int(getter('end()'), 16) == 2,
                    'Geth mature wallet state or beneficiary differs')
            require(int(rpc('eth_getBlockByNumber', 'latest', False)['timestamp'], 16) > 2, 'fixture must be mature')
            write(prefix + '-execution.json', {'rows':rows, 'software':rpc('web3_clientVersion'),
                                         'chain_id':chain_id,'head':rpc('eth_getBlockByNumber','latest',False),
                                         'genesis':rpc('eth_getBlockByNumber','0x0',False),'roles':roles,'contract':contract,
                                         'binary_sha256':GETH_SHA,'scope':'Single loopback developer node with unlocked disposable dev authority, instant local sealing.'})
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=15)
    print('Geth unchanged deployment and five signed operation receipts verified', flush=True)


def compare():
    a=json.loads((HOME / 'native-execution.json').read_text())
    t=json.loads((HOME / 'native-keyless-restoration.json').read_text())
    arms = {}
    for fork, path in (('prague', 'geth-prague-execution.json'),):
        b=json.loads((HOME / path).read_text())
        data_by_phase = {phase: bytes.fromhex(data) for phase, _, data in operations(b['roles'])}
        matched=[]
        for nr, gr in zip(a['rows'], b['rows'], strict=True):
            require(all(nr[k] == gr[k] for k in ('phase','escrow','paid','normalized_logs')), 'ordered application effects differ')
            n = nr['native_receipt']
            g = gr['receipt']
            data = data_by_phase[nr['phase']]
            zeroes = data.count(0)
            intrinsic = 21_000 + 4 * zeroes + 16 * (len(data) - zeroes)
            if nr['phase'] == 'create':
                intrinsic += 32_000 + 2 * ((len(data) + 31) // 32)
            matched.append({'phase': nr['phase'], 'paid':nr['paid'],'escrow':nr['escrow'],
                            'ordered_normalized_events':nr['normalized_logs'],
                            'geth_gas_used':int(g['gasUsed'],16),'native_charged_gas':n['evm_meter']['charged_gas'],
                            'geth_prague_classic_intrinsic':intrinsic if fork == 'prague' else None,
                            'geth_prague_eip7623_floor':21_000 + 10 * (zeroes + 4 * (len(data) - zeroes)) if fork == 'prague' else None,
                            'native_fee':n['fee'],'geth_fee_wei':gr['fee_wei'],
                            'native_wall_ns':nr['elapsed_ns'],'geth_wall_ns':gr['elapsed_ns']})
        arms[fork] = {'rows':matched,'native_total_operation_ns':sum(r['native_wall_ns'] for r in matched),
                     'geth_total_operation_ns':sum(r['geth_wall_ns'] for r in matched),
                     'geth_total_gas_used':sum(r['geth_gas_used'] for r in matched),
                     'native_total_charged_gas':sum(r['native_charged_gas'] for r in matched)}
    write('matched-result.json', {'source':'OpenZeppelin Contracts 5.6.1 VestingWallet.sol','fixture_sha256':sha(ARTIFACT_PATH),
          'unchanged_source_and_runtime':True,'native_rc9':RC9,'geth_binary_sha256':GETH_SHA,'threshold_payouts':[39,0],
          'terminal_escrow':0,'restored_native_certificates':t['certificate_count'],'scope':'Local single-host settlement, disparate authorization and consensus services. Fee denominations are distinct.',
          'arms':arms})
    print('Five economic and ordered event outcomes match', flush=True)


if args.mode == 'geth_prague':
    geth(prague=True)
else:
    globals()[args.mode]()
