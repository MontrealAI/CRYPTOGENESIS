"""Verify finality of the newly observed post-restart block on this private chain."""
import argparse
import hashlib
import json
from pathlib import Path
import time

from eth_chain import verify_block
from eth_gate import checkpoint, cl, el, identity, Pending, require


def observe(root, doc, recovered):
    require(identity(root) == doc['gate']['identity'], 'unexpected private chain')
    stopped = (root/'STOP').stat().st_mtime_ns
    first = recovered['first_head']
    h, slot = first['head_height'], first['head_slot']
    before = recovered['before']
    require(h > before['head_height'] and slot > before['head_slot'], 'no new block')
    start = time.monotonic()
    while time.monotonic()-start < 240:
        try:
            cp = checkpoint()
            if cp['height'] >= h:
                break
        except Pending:
            pass
        time.sleep(.25)
    else:
        raise TimeoutError('resumed block did not finalize')
    block = cl('v2/beacon/blocks/' + str(slot))
    require(block['finalized'] is True and block['execution_optimistic'] is False,
            'resumed block not safely finalized')
    payload = block['data']['message']['body']['execution_payload']
    require(int(block['data']['message']['slot']) == slot and int(payload['block_number']) == h
            and int(payload['timestamp'])*10**9 > stopped, 'not a fresh proposal')
    recognized = time.time_ns()
    previous = before['execution_hash']
    for height in range(before['height']+1,cp['height']+1):
        header = el('eth_getBlockByNumber',hex(height),False)
        require(int(header['number'],16) == height and header['parentHash'] == previous, 'fork mismatch')
        # Only empty EL blocks follow the campaign. Validator withdrawals are separate.
        verify_block(header,el,{},set())
        if height == h:
            require(header['hash'] == payload['block_hash'] and header['stateRoot'] == payload['state_root'],
                    'wrong EL payload')
        previous = header['hash']
    require(previous == cp['execution_hash'], 'wrong finalized anchor')
    rows = {}
    for address in [*doc['addresses'], *(r['contract'] for r in doc['runs'])]:
        proof = el('eth_getProof',address,[],hex(cp['height']))
        rows[address] = [proof[k] for k in ('nonce','balance','storageHash','codeHash')]
    digest = hashlib.sha256(json.dumps(rows,sort_keys=True).encode()).hexdigest()
    require(digest == recovered['participant_state_sha256'], 'participant state drift')
    return dict(stop_file_unix_ns=stopped, proposal_slot=slot, proposal_height=h,
                proposal_hash=payload['block_hash'], proposal_time=int(payload['timestamp']),
                observed_final_unix_ns=recognized, elapsed_wall_s=(recognized-stopped)/10**9,
                poll_ms=250, checkpoint=cp, verified_extension_headers=cp['height']-before['height'],
                participant_state_sha256=digest)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('out',type=Path)
    args = parser.parse_args()
    result = observe(args.root,json.loads((args.out/'eth.json').read_text()),
                     json.loads((args.out/'recovery.json').read_text()))
    with (args.out/'post.json').open('x') as file:
        json.dump(result,file,indent=2,sort_keys=True)
        file.write('\n')
    print(json.dumps(result))
