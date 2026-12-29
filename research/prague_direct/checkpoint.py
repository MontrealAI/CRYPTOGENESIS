"""Restore the lab checkpoint from a disposable witness export in a temporary directory."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from cryptogenesis import evolution_registry, sdk, wallet
from qualification.checkpoint_sync import page_name, restore_ledger, state_head
from qualification.native_history import NativeHistory, seal_reader
from qualification.prague.developer.rpc import need
from sovereign_compute import native, native_sdk, prague_call_lab as lab
from sovereign_compute.native_campaign import AS_OF, _snapshot


def check(root, fingerprint):
    raw = (root/'pin.json').read_bytes()
    need(sha256(raw).hexdigest()==fingerprint,'wrong anchor')
    head = json.loads(raw)
    genesis = wallet.read_json(root/'genesis.json')
    need('financial_authority' not in genesis and head['height']==16,'only the direct TEST history')
    read = seal_reader(root/'seals')
    history = NativeHistory(genesis,head['chain_id'],read)
    try:
        current,_ = history.advance(head['height'],head['block_id'])
        need(state_head(current)==head and current.compute_config()['evm']==lab.PROFILE,'source history')
        lab.require_lab(genesis,current.state['evolution_registry']['active']['evm'])
        with TemporaryDirectory() as temporary:
            folder = Path(temporary)
            witness = _snapshot(current,[read(i) for i in range(1,17)],folder)
            def fetch(commitment):
                return wallet.read_json(folder/'snapshot'/'pages'/page_name(commitment))
            restored,_ = restore_ledger(genesis,head['chain_id'],wallet.read_json(folder/'witness-policy.json'),
                witness,wallet.read_json(folder/'checkpoint.json'),wallet.read_json(folder/'snapshot'/'manifest.json'),
                fetch,at_unix=AS_OF,backend=current.crypto)
            need(state_head(restored)==head and current.state==restored.state,'restored state')
            need(restored.compute_config()['evm']==lab.PROFILE,'restored runtime')
            evolution_registry.validate_snapshot(genesis,restored.state,restored.height)
            native.validate_snapshot(restored,restored.state,restored.height)
            receipts=restored.state['compute']['receipts']
            for key,row in receipts.items():
                proof=native_sdk.record_proof(restored,'receipts',key)
                need(native_sdk.verify_record_proof(proof,restored.state_commitment(),'receipts',key)==row,'receipt')
            need(len(receipts)==12,'receipt count')
            print(json.dumps(dict(height=restored.height,origin=head['chain_id'],root=head['state_root'],
                                  profile=lab.PROFILE,receipts=len(receipts),supply=sdk.native_supply(restored)['total'],
                                  scope='temporary local TEST witness policy and checkpoint restore'),indent=2))
    finally:
        history.close()


if __name__=='__main__':
    check(Path(sys.argv[1]),sys.argv[2])
