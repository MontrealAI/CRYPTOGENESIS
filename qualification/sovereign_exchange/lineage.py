"""Observe the flagged public asset lineage without submitting a chain transaction."""

from argparse import ArgumentParser
from base64 import b64decode
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import Request, urlopen

from eth_hash.auto import keccak
import rlp
from trie import HexaryTrie


ETHEREUM = ('https://ethereum-rpc.publicnode.com', 'https://mainnet.gateway.tenderly.co')
ETHEREUM_PROOF = ('https://rpc.mevblocker.io', 'https://mainnet.gateway.tenderly.co', 'https://eth.meowrpc.com')
SOLANA = ('https://api.mainnet-beta.solana.com', 'https://solana-rpc.publicnode.com')
MINT = 'tWKHzXd5PRmxTF5cMfJkm2Ua3TcjwNNoSRUqx6Apump'
SPL_TOKEN = 'TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA'
INTERIM = '0x2e8fb54c3ec41f55f06c1f082c081a609eaa4ebe'
OFFICIAL = '0xa61a3b3a130a9c20768eebf97e21515a6046a1fa'
VAULT = '0x27d6fe8668c6f652ac26ffae020d949f03af80d8'
LIMIT = 2 * 1024 * 1024
METHODS = frozenset({'eth_chainId', 'eth_getBlockByNumber', 'eth_getCode', 'eth_call', 'eth_getProof',
                     'getGenesisHash', 'getAccountInfo'})
PROXY_SLOTS = {name: '0x' + (int.from_bytes(keccak(f'eip1967.proxy.{name}'.encode()), 'big') - 1).to_bytes(32, 'big').hex()
               for name in ('implementation', 'admin', 'beacon')}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def _request(url, payload=None):
    req = Request(url, data=None if payload is None else json.dumps(payload).encode(),
                  headers={'Content-Type': 'application/json', 'User-Agent': 'sovereign-asset-observation/1'})
    with urlopen(req, timeout=18) as response:
        value = response.read(LIMIT + 1)
    require(len(value) <= LIMIT, 'Read-only RPC response exceeds its local size bound')
    return json.loads(value)


def rpc(endpoint, method, parameters=()):
    require(method in METHODS, 'This observer only permits public read methods')
    answer = _request(endpoint, {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': parameters})
    require('error' not in answer, f'{method} refused by {endpoint}: {answer.get("error")}')
    require(answer.get('id') == 1 and answer.get('result') is not None, f'Incomplete {method} response from {endpoint}')
    return answer['result']


def both(endpoints, function):
    with ThreadPoolExecutor(max_workers=len(endpoints)) as pool:
        return list(pool.map(function, endpoints))


def unhex(value, width=None):
    require(isinstance(value, str) and value[:2] == '0x', 'Noncanonical hex field')
    data = bytes.fromhex(value[2:])
    require(width is None or len(data) == width, 'Unexpected hex field width')
    return data


def verify_account(root, address, witness):
    require(address == witness['address'].lower(), 'Account proof address differs from selected contract')
    proof = tuple(rlp.decode(unhex(node)) for node in witness['accountProof'])
    account = HexaryTrie.get_from_proof(unhex(root, 32), keccak(unhex(address, 20)), proof)
    require(bool(account), 'Expected contract account is absent at selected root')
    nonce, balance, storage, code = rlp.decode(account)
    require(int.from_bytes(nonce, 'big') == int(witness['nonce'], 16)
            and int.from_bytes(balance, 'big') == int(witness['balance'], 16)
            and storage == unhex(witness['storageHash'], 32) and code == unhex(witness['codeHash'], 32),
            'Claimed account fields differ from authenticated proof')
    return code


def verify_proxy_slots(witness):
    entries = {item['key']: item for item in witness['storageProof']}
    require(set(entries) == set(PROXY_SLOTS.values()), 'Proxy proof lacks one or more requested ERC-1967 slots')
    root = unhex(witness['storageHash'], 32)
    result = {}
    for name, slot in PROXY_SLOTS.items():
        entry = entries[slot]
        nodes = tuple(rlp.decode(unhex(node)) for node in entry['proof'])
        value = HexaryTrie.get_from_proof(root, keccak(unhex(slot, 32)), nodes)
        actual = int.from_bytes(rlp.decode(value), 'big') if value else 0
        require(actual == int(entry['value'], 16) and actual < 2**160, f'Invalid storage proof for {name}')
        result[name] = f'0x{actual:040x}' if actual else None
    return result


def _header(block):
    return {key: block[key] for key in ('number', 'hash', 'stateRoot', 'timestamp')}


def eth_checkpoint():
    finalized = both(ETHEREUM, lambda url: (rpc(url, 'eth_chainId'), rpc(url, 'eth_getBlockByNumber', ('finalized', False))))
    require(all(int(chain, 16) == 1 for chain, _ in finalized), 'Unexpected Ethereum chain identity')
    chain_anchor = min((block for _, block in finalized), key=lambda row: int(row['number'], 16))
    number = chain_anchor['number']
    confirmation = both(ETHEREUM, lambda url: _header(rpc(url, 'eth_getBlockByNumber', (number, False))))
    require(confirmation[0] == confirmation[1] == _header(chain_anchor), 'Ethereum providers disagree at finalized anchor')
    return confirmation[0]


def _value(address, function, params, number, words=1):
    payload = '0x' + (keccak(function.encode())[:4] + params).hex()
    def read(endpoint):
        return unhex(rpc(endpoint, 'eth_call', ({'to': address, 'data': payload}, number)), words * 32)
    left, right = both(ETHEREUM, read)
    require(left == right, f'Providers disagree on {function} at {number}')
    result = tuple(int.from_bytes(left[pos:pos + 32], 'big') for pos in range(0, len(left), 32))
    return result[0] if words == 1 else result


def _contract(address, anchor, slots=()):
    code = both(ETHEREUM, lambda url: unhex(rpc(url, 'eth_getCode', (address, anchor['number']))))
    require(bool(code[0]) and code[0] == code[1], 'Providers disagree on contract code or code is missing')
    failures = []
    for provider in ETHEREUM_PROOF:
        try:
            witness = rpc(provider, 'eth_getProof', (address, slots, anchor['number']))
        except (OSError, ValueError) as error:
            failures.append(str(error))
        else:
            require(verify_account(anchor['stateRoot'], address, witness) == keccak(code[0]),
                    'Bytecode differs from the authenticated account code hash')
            result = {'address': address, 'code_sha256': sha256(code[0]).hexdigest(), 'code_bytes': len(code[0]),
                      'runtime_bytecode': '0x' + code[0].hex(),
                      'code_keccak256': '0x' + keccak(code[0]).hex(), 'account_proof': witness, 'proof_endpoint': provider,
                      'proof_status': 'VALID_AGAINST_PROVIDER_AGREED_ROOT', 'unavailable_attempts': failures}
            if slots:
                result['erc1967'] = verify_proxy_slots(witness)
            return result
    raise ValueError(f'An Ethereum account proof is required for the observed code: {failures}')


def _ethereum():
    anchor = eth_checkpoint()
    number = anchor['number']
    with ThreadPoolExecutor(max_workers=3) as pool:
        contracts = dict(zip(('interim', 'official', 'vault'), pool.map(
            lambda address: _contract(address, anchor, tuple(PROXY_SLOTS.values()) if address == INTERIM else ()),
            (INTERIM, OFFICIAL, VAULT))))
    slots = contracts['interim']['erc1967']
    implementation = slots['implementation']
    if implementation:
        contracts['interim_implementation'] = _contract(implementation, anchor)
    elif slots['beacon']:
        beacon = slots['beacon']
        logic = _value(beacon, 'implementation()', b'', number)
        require(0 < logic < 2**160, 'Beacon did not return a nonzero contract address')
        implementation = f'0x{logic:040x}'
        contracts['interim_beacon'] = _contract(beacon, anchor)
        contracts['interim_beacon']['implementation_observation'] = implementation
        contracts['interim_implementation'] = _contract(implementation, anchor)

    def operation(address, name, params=b'', words=1):
        return _value(address, name, params, number, words)

    for label, address in (('interim', INTERIM), ('official', OFFICIAL)):
        contracts[label]['decimals'] = operation(address, 'decimals()')
        contracts[label]['total_supply_raw'] = str(operation(address, 'totalSupply()'))
        balance_of_vault = operation(address, 'balanceOf(address)', unhex(VAULT, 20).rjust(32, b'\0'))
        contracts[label]['vault_balance_raw'] = str(balance_of_vault)
    official = contracts['official']
    official['cap_raw'] = str(operation(OFFICIAL, 'cap()'))
    role_ids = {'administrator': bytes(32), 'minter': keccak(b'MINTER_ROLE'), 'pauser': keccak(b'PAUSER_ROLE')}
    official['role_member_counts'] = {label: operation(OFFICIAL, 'getRoleMemberCount(bytes32)', role)
                                      for label, role in role_ids.items()}
    official['has_vault_minter_role'] = bool(operation(OFFICIAL, 'hasRole(bytes32,address)',
                                                       role_ids['minter'] + unhex(VAULT, 20).rjust(32, b'\0')))
    vault = contracts['vault']
    vault['accepted_asset'] = f'0x{operation(VAULT, "accepted()"):040x}'
    vault['issued_asset'] = f'0x{operation(VAULT, "agi()"):040x}'
    vault['paused'] = bool(operation(VAULT, 'paused()'))
    vault['reported_vault_balance_raw'] = str(operation(VAULT, 'vaultBalance()'))
    scale = operation(VAULT, 'scale()', words=2)
    vault['scale'] = list(scale)
    require(scale[0] > 0 and scale[1] > 0, 'Invalid observed migration scale')
    unit = 10 ** contracts['interim']['decimals']
    vault['preview_for_one_interim_unit_raw'] = str(operation(VAULT, 'previewMint(uint256)', unit.to_bytes(32, 'big')))
    vault['matches_supplied_interim_and_official'] = vault['accepted_asset'] == INTERIM and vault['issued_asset'] == OFFICIAL
    if vault['matches_supplied_interim_and_official']:
        vault['balance_matches_accepted_token_read'] = vault['reported_vault_balance_raw'] == contracts['interim']['vault_balance_raw']
    observed = _request('https://eth.blockscout.com/api/v2/smart-contracts/' + VAULT)
    require(observed['is_fully_verified'] and keccak(unhex(observed['deployed_bytecode'])) == unhex(vault['code_keccak256']),
            'Verified vault source metadata does not agree with the observed runtime')
    names = {part['name'] for part in observed['abi'] if part['type'] == 'function'}
    vault['verified_source'] = {'name': observed['name'], 'compiler': observed['compiler_version'],
                                'source_sha256': sha256(observed['source_code'].encode()).hexdigest(),
                                'deposit_interface_present': 'deposit' in names,
                                'administrative_rescue_interface_present': 'rescueAccepted' in names,
                                'user_redemption_interface_present': bool(names & {'redeem', 'withdraw', 'refund'}),
                                'source_url': 'https://eth.blockscout.com/address/' + VAULT + '?tab=contract'}
    require(both(ETHEREUM, lambda url: _header(rpc(url, 'eth_getBlockByNumber', (number, False)))) == [anchor, anchor],
            'Ethereum canonical anchor changed during observation')
    return {'chain_id': 1, 'checkpoint': anchor, 'providers': list(ETHEREUM), 'contracts': contracts,
            'authority_scope': 'Provider-agreed finalized header, account proofs for code identity, and matching pinned-block calls for values. Consensus finality and view values have separate qualification requirements.'}


def _solana():
    def observed(provider):
        genesis = rpc(provider, 'getGenesisHash')
        result = rpc(provider, 'getAccountInfo', (MINT, {'encoding': 'base64', 'commitment': 'finalized'}))
        data = result['value']
        require(data['owner'] == SPL_TOKEN and data['executable'] is False and data['data'][1] == 'base64',
                'Source mint token programme or representation differs')
        raw = b64decode(data['data'][0], validate=True)
        require(len(raw) == 82 and raw[45] == 1, 'Mint differs from initialized SPL Mint layout')
        mint_flag, freeze_flag = int.from_bytes(raw[:4], 'little'), int.from_bytes(raw[46:50], 'little')
        require(mint_flag in (0, 1) and freeze_flag in (0, 1), 'Invalid optional mint authority')
        return {'provider': provider, 'genesis': genesis, 'finalized_context_slot': result['context']['slot'],
                'account_sha256': sha256(raw).hexdigest(), 'account_base64': data['data'][0],
                'decimals': raw[44], 'supply_raw': str(int.from_bytes(raw[36:44], 'little')),
                'mint_authority_pubkey_hex': raw[4:36].hex() if mint_flag else None,
                'freeze_authority_pubkey_hex': raw[50:82].hex() if freeze_flag else None}
    entries = both(SOLANA, observed)
    require(entries[0]['genesis'] == entries[1]['genesis'] and entries[0]['account_sha256'] == entries[1]['account_sha256'],
            'Solana endpoints disagree on the observed mint')
    return {'network': 'solana-mainnet-beta', 'mint': MINT, 'token_program': SPL_TOKEN, 'observations': entries,
            'scope': 'Matching raw mint state from endpoints reporting finalized commitments. No Solana light-client proof.'}


def observe():
    with ThreadPoolExecutor(max_workers=2) as pool:
        eth = pool.submit(_ethereum)
        sol = pool.submit(_solana)
        ethereum, solana = eth.result(), sol.result()
    return {'schema': 'sovereign.exchange.agialpha-observation.v1', 'observed_at_utc': datetime.now(timezone.utc).isoformat(),
            'ethereum': ethereum, 'solana': solana,
            'lineage': [{'from': MINT, 'to': INTERIM, 'backing_status': 'UNVERIFIED_HISTORICAL_ROUTE'},
                        {'from': INTERIM, 'to': OFFICIAL, 'via': VAULT, 'backing_status': 'OBSERVED_CONVERSION_UNRECONCILED'},
                        {'from': OFFICIAL, 'to': None, 'backing_status': 'SOVEREIGN_ASSET_UNADMITTED'}],
            'reconciled_economic_supply': None, 'verified_redemption_routes': [], 'financial_authority': False}


def main():
    parser = ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    read = modes.add_parser('observe')
    read.add_argument('--output', required=True, type=Path)
    verify = modes.add_parser('verify')
    verify.add_argument('path', type=Path)
    verify.add_argument('--expected-block-hash', required=True)
    verify.add_argument('--expected-state-root', required=True)
    args = parser.parse_args()
    if args.mode == 'verify':
        evidence = json.loads(args.path.read_bytes())
        chain = evidence['ethereum']
        anchor = chain['checkpoint']
        require(evidence['schema'] == 'sovereign.exchange.agialpha-observation.v1' and chain['chain_id'] == 1
                and anchor['hash'] == args.expected_block_hash and anchor['stateRoot'] == args.expected_state_root,
                'Captured Ethereum header differs from the selected trust anchor')
        pins = {'interim': INTERIM, 'official': OFFICIAL, 'vault': VAULT}
        contracts = chain['contracts']
        for label, address in pins.items():
            require(contracts[label]['address'] == address, 'Observed identity differs from the selected address')
        interim = contracts['interim']
        slots = verify_proxy_slots(interim['account_proof'])
        require(slots == interim['erc1967'], 'Recorded proxy metadata differs from the authenticated slots')
        if slots['implementation']:
            pins['interim_implementation'] = slots['implementation']
        elif slots['beacon']:
            pins['interim_beacon'] = slots['beacon']
            implementation = contracts['interim_beacon']['implementation_observation']
            require(any(unhex(implementation, 20)), 'Beacon implementation observation is empty')
            pins['interim_implementation'] = implementation
        require(set(pins) == set(contracts), 'Observed contract set differs from the selected identities')
        for label, address in pins.items():
            row = contracts[label]
            code = verify_account(anchor['stateRoot'], address, row['account_proof'])
            runtime = unhex(row['runtime_bytecode'])
            require(row['address'] == address and code == keccak(runtime) == unhex(row['code_keccak256'], 32)
                    and len(runtime) == row['code_bytes'] and sha256(runtime).hexdigest() == row['code_sha256'],
                    'Account code hash or bytecode changed')
        print(json.dumps({'status': 'VERIFIED_ACCOUNT_AND_PROXY_PROOFS', 'ethereum_contracts': sorted(pins),
                          'block_hash': anchor['hash'], 'state_root': anchor['stateRoot'],
                          'solana_consensus_proof': False, 'view_call_storage_proofs': False}, sort_keys=True))
        return
    evidence = observe()
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(evidence, stream, sort_keys=True, indent=2)
        stream.write('\n')
    print(json.dumps({'output': str(args.output), 'ethereum_block': evidence['ethereum']['checkpoint']['number'],
                      'solana_observed_slots': [row['finalized_context_slot'] for row in evidence['solana']['observations']]},
                     sort_keys=True))


if __name__ == '__main__':
    main()
