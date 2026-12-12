"""Require a canonical, non-genesis, non-optimistic, private PoS finality checkpoint."""
import argparse
import hashlib
import http.client
import json
from pathlib import Path
import re
import time


class Pending(Exception):
    """A health or finality condition has not yet been met."""


def require(ok, why):
    if not ok:
        raise ValueError(why)


def request(port, path, body=None):
    conn = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
    try:
        conn.request('GET' if body is None else 'POST', path,
                     None if body is None else json.dumps(body),
                     {'Accept':'application/json', 'Content-Type':'application/json'})
        response = conn.getresponse()
        require(response.status == 200, 'RPC failed: ' + str(response.status))
        return json.loads(response.read())
    finally:
        conn.close()


def el(method, *args):
    response = request(18545, '/', dict(jsonrpc='2.0', id=1, method=method, params=args))
    require(response.get('id') == 1 and 'result' in response, 'EL error: ' + method)
    return response['result']


def cl(path):
    return request(15052, '/eth/' + path)


def identity(root):
    pins = json.loads((root/'pins.json').read_text())
    for name in ('config.yaml', 'genesis.json', 'genesis.ssz', 'validators.txt'):
        require(hashlib.sha256((root/name).read_bytes()).hexdigest() == pins['files'][name], 'input changed')
    el_client = el('web3_clientVersion')
    cl_client = cl('v1/node/version')['data']['version']
    require('Geth/v1.17.11-stable-8f1cb155' in el_client, 'unexpected execution client')
    require('Lighthouse/v8.3.3-57c2abc' in cl_client, 'unexpected consensus client')
    require(int(el('eth_chainId'), 16) == 184184 and el('net_version') == '184184', 'unexpected chain')
    require(int(el('net_peerCount'), 16) == 0, 'unexpected EL peer')
    require(int(cl('v1/node/peer_count')['data']['connected']) == 0, 'unexpected CL peer')
    genesis = cl('v1/beacon/genesis')['data']
    ssz = (root/'genesis.ssz').read_bytes()
    require(int.from_bytes(ssz[:8],'little') == int(genesis['genesis_time'])
            and '0x'+ssz[8:40].hex() == genesis['genesis_validators_root']
            and genesis['genesis_fork_version'] == '0x00018418', 'wrong beacon genesis')
    genesis_hash = el('eth_getBlockByNumber','0x0',False)['hash']
    # Beacon genesis has an empty block body. The execution anchor is
    # carried by latest_execution_payload_header in the pinned SSZ state.
    require(bytes.fromhex(genesis_hash[2:]) in ssz, 'genesis payload mismatch')
    spec = cl('v1/config/spec')['data']
    expect = {'DEPOSIT_CHAIN_ID':184184, 'DEPOSIT_NETWORK_ID':184184, 'SLOTS_PER_EPOCH':32, 'FULU_FORK_EPOCH':0}
    require(all(int(spec[k]) == v for k,v in expect.items()), 'unexpected consensus parameters')
    require(int(spec.get('SLOT_DURATION_MS', 1000*int(spec.get('SECONDS_PER_SLOT',0)))) == 2000,
            'unexpected slot duration')
    active = cl('v1/beacon/states/head/validators?status=active_ongoing')['data']
    expected = {'0x' + row.split(':')[0] for row in (root/'validators.txt').read_text().splitlines()}
    require(len(active) == 64 and {v['validator']['pubkey'] for v in active} == expected, 'roster mismatch')
    return dict(el=el_client, cl=cl_client, network=184184, genesis=genesis,
                el_genesis=genesis_hash, active=len(active), peers=0, pins=pins)


def checkpoint():
    sync = cl('v1/node/syncing')['data']
    if any(sync[k] is not False for k in ('is_syncing','is_optimistic','el_offline')):
        raise Pending('Beacon not fully synced')
    data = cl('v1/beacon/states/head/finality_checkpoints')
    require(data['execution_optimistic'] is False, 'optimistic beacon state')
    cp = data['data']['finalized']
    epoch = int(cp['epoch'])
    if epoch <= 0:
        raise Pending('No non-genesis checkpoint yet')
    root = cp['root']
    require(re.fullmatch(r'0x[0-9a-f]{64}', root) and int(root,16) > 0, 'invalid root')
    block = cl('v2/beacon/blocks/' + root)
    require(block['finalized'] is True and block['execution_optimistic'] is False, 'unsafe checkpoint')
    require(block['version'].lower() == 'fulu', 'wrong fork')
    message = block['data']['message']
    payload = message['body']['execution_payload']
    slot, height = int(message['slot']), int(payload['block_number'])
    require(0 < slot <= epoch*32 and height > 0, 'wrong checkpoint slot or height')
    final = el('eth_getBlockByNumber', 'finalized', False)
    if not final or int(final['number'],16) != height:
        raise Pending('EL/CL finality not yet aligned')
    require(final['hash'] == payload['block_hash'] == el('eth_getBlockByNumber', hex(height), False)['hash'],
            'finalized execution block fork')
    require(final['stateRoot'] == payload['state_root'] and final['receiptsRoot'] == payload['receipts_root'],
            'finalized execution commitment mismatch')
    latest = el('eth_getBlockByNumber','latest',False)
    if abs(time.time()-int(latest['timestamp'],16)) > 8 or int(sync['head_slot']) - epoch*32 > 128:
        raise Pending('stale head or checkpoint')
    return dict(observed_unix=time.time(), epoch=epoch, root=root, slot=slot, height=height,
                execution_hash=final['hash'], state_root=final['stateRoot'], receipts_root=final['receiptsRoot'],
                head_slot=int(sync['head_slot']), head_height=int(latest['number'],16))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('--timeout',type=float,default=360)
    p.add_argument('--out',type=Path,required=True)
    args = p.parse_args()
    end = time.monotonic()+args.timeout
    info = identity(args.root)
    first_slot = int(cl('v1/node/syncing')['data']['head_slot'])
    first_height = int(el('eth_blockNumber'),16)
    reason = 'no progress'
    while time.monotonic() < end:
        try:
            cp = checkpoint()
            if cp['head_slot'] <= first_slot or cp['head_height'] <= first_height:
                raise Pending('heads have not advanced')
            result = dict(identity=info, start_slot=first_slot, start_height=first_height, checkpoint=cp)
            with args.out.open('x') as out:
                json.dump(result, out, indent=2, sort_keys=True)
                out.write('\n')
            print(json.dumps(cp))
            return
        except Pending as exc:
            reason = str(exc)
        time.sleep(1)
    raise SystemExit('SETUP FAILED: ' + reason)


if __name__ == '__main__':
    main()
