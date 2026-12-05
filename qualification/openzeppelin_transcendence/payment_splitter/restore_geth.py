"""Verify saved receipts and economic effects on a clean, keyless Geth datastore."""
from argparse import ArgumentParser
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import socket
import subprocess
from time import monotonic, perf_counter_ns, sleep
from urllib.request import ProxyHandler, Request, build_opener

parser = ArgumentParser(description=__doc__)
parser.add_argument('prefix', choices=('geth', 'geth-prague'))
parser.add_argument('--output', required=True, type=Path)
parser.add_argument('--geth', required=True, type=Path)
args = parser.parse_args()
root = args.output.resolve(strict=True)
prefix, geth = args.prefix, str(args.geth.resolve(strict=True))
with open(geth, 'rb') as binary:
    assert sha256(binary.read()).hexdigest() == '0abd10aa1ade75ef4caab7a18cfd2a5b3cdc8ba2ef2acdba5a3bf749ffb406a2'
expected = json.loads((root / f'{prefix}-execution.json').read_bytes())
data = root / f'{prefix}-keyless-data'
assert not tuple((data / 'keystore').glob('*'))
with closing(socket.socket()) as listener:
    listener.bind(('127.0.0.1', 0))
    port = listener.getsockname()[1]
client = build_opener(ProxyHandler({}))


def rpc(method, *parameters):
    payload = {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': parameters}
    request = Request(f'http://127.0.0.1:{port}', json.dumps(payload).encode(), {'Content-Type': 'application/json'})
    with client.open(request, timeout=8) as response:
        result = json.load(response)
    if 'error' in result:
        raise RuntimeError(f'{method}: {result["error"]}')
    return result['result']


command = [geth, '--datadir', str(data), '--override.genesis', str(root / f'{prefix}-genesis.json'),
           '--nodiscover', '--maxpeers', '0', '--ipcdisable', '--http', '--http.api', 'eth,web3',
           '--http.addr', '127.0.0.1', '--http.port', str(port)]
started = perf_counter_ns()
with (root / f'{prefix}-keyless-live.log').open('wb') as log:
    process = subprocess.Popen(command, stdout=log, stderr=log)
    try:
        stop = monotonic() + 20
        while True:
            if process.poll() is not None:
                raise RuntimeError('restored node exited before readiness')
            try:
                accounts = rpc('eth_accounts')
                if rpc('eth_syncing') is False and rpc('eth_getTransactionReceipt', expected['rows'][-1]['transaction']):
                    break
            except OSError:
                pass
            except RuntimeError as error:
                if 'transaction indexing is in progress' not in str(error):
                    raise
            if monotonic() > stop:
                raise TimeoutError('restored node not reachable or indexed')
            sleep(0.025)
        assert accounts == []
        head = rpc('eth_getBlockByNumber', 'latest', False)
        assert head == expected['head'] and rpc('eth_getBlockByNumber', '0x0', False) == expected['genesis']
        contract, roles = expected['contract'], expected['roles']
        artifact = json.loads((root/'payment-splitter-solidity.json').read_bytes())['artifacts']['PaymentSplitter']
        assert rpc('eth_getCode', contract, 'latest') == '0x' + artifact['runtime']
        opening = hex(int(expected['rows'][0]['receipt']['blockNumber'], 16) - 1)
        balances = {r: int(rpc('eth_getBalance', roles[r], opening), 16) for r in ('first', 'second')}
        for step in expected['rows']:
            seen = rpc('eth_getTransactionReceipt', step['transaction'])
            assert seen == step['receipt']
            now, previous = seen['blockNumber'], hex(int(seen['blockNumber'], 16) - 1)
            payer = roles['sender']
            assert int(rpc('eth_getTransactionCount', payer, now), 16) == 1 + int(rpc('eth_getTransactionCount', payer, previous), 16)
            assert int(rpc('eth_getBalance', contract, now), 16) == step['escrow']
            assert [int(rpc('eth_getBalance', roles[r], now), 16) - balances[r] for r in ('first','second')] == step['paid']
            tx = rpc('eth_getTransactionByHash', step['transaction'])
            cash = int(rpc('eth_getBalance', payer, previous), 16) - int(rpc('eth_getBalance', payer, now), 16)
            assert cash == int(tx['value'], 16) + step['fee_wei'] - step['payer_as_block_fee_recipient_credit_wei']
        archive = root / f'{prefix}-public-history.rlp'
        result = {'keyless': True, 'verified_receipts': len(expected['rows']), 'height': int(head['number'], 16),
                  'head': head['hash'], 'state_root': head['stateRoot'], 'archive_sha256': sha256(archive.read_bytes()).hexdigest(),
                  'elapsed_ns_from_start': perf_counter_ns() - started, 'terminal_escrow': 0, 'payouts': [13,26]}
        (root / f'{prefix}-keyless-restoration.json').write_text(json.dumps(result, sort_keys=True, indent=2) + '\n')
        print(json.dumps(result, sort_keys=True))
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=15)
