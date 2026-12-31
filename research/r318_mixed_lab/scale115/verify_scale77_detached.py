"""Key-free detached readback of exact framed proof, with independent CLI OpenSSL checks."""
import json,sys,hashlib,base64
from pathlib import Path
from cryptogenesis import codec,ledger as L,crypto,wallet
from cryptogenesis.submission import transaction_id
from qualification.round_transcript import _Rules,DOMAIN
from qualification.distributed_peer import signed_message
from committee_large_native_frames import *
def main(root,out):
    base=FramedLedger(codec.loads((root/'genesis.json').read_bytes()),crypto.OpenSSLCrypto(binary='openssl'))
    manifest=(root/'seal-manifest.json').read_bytes()
    def read(i,n):
        with (root/f'frame-{i:03}.bin').open('rb') as f:return f.read(n+1)
    decoded=unpack(base,manifest,read);advanced=authenticate(base,manifest,read)
    need(advanced.height==1 and advanced.state['accounts']['bob']['balance']==888,'REPLAY')
    block=decoded['native_block'];body=block['body'];rules=_Rules.from_certified_parent(base,[body])
    components=[]
    def append(v,sigs,msg,label):
        for alg,sig in sigs.items():
            components.append((alg,base.state['validators'][v]['keys'][alg],sig,msg,label))
    append(decoded['proposal']['validator'],decoded['proposal']['signatures'],signed_message(rules,decoded['proposal']),'proposal')
    for row in decoded['timeouts']:
        for p in row:append(p['validator'],p['signatures'],signed_message(rules,p),'timeout')
    for phase in ('prevotes','precommits'):
        p=decoded[phase]
        msg=DOMAIN+codec.canonical(rules.body(p['round'],p['phase'],p['proposal']))
        for v,sigs in p['signatures'].items():append(v,sigs,msg,phase)
    for v,sigs in block['certificate'].items():append(v,sigs,base.finality_message(body),'application')
    # Separate exact component checks are not an aggregate or shortcut.
    counts={}
    for alg,key,sig,msg,label in components:
        need(base.crypto.verify(alg,key,sig,msg),'AUTHENTIC_COMPONENT')
        b=bytearray(base64.b64decode(sig));b[len(b)//2]^=1
        need(not base.crypto.verify(alg,key,base64.b64encode(b).decode('ascii'),msg),'MUTATED_COMPONENT')
        counts[label]=counts.get(label,0)+1
    need(sum(counts.values())==618,'COMPONENT_COUNT')
    frames=codec.loads(manifest)['frames']
    result=dict(scope='detached key-free verification by separate OpenSSL CLI; this is not an independent operator or all-to-all live network',roster=base.validator_count,quorum=base.quorum,height=advanced.height,root=advanced.state_commitment(),tip=advanced.tip,payment_id=transaction_id(body['transactions'][0]),received_atoms=advanced.state['accounts']['bob']['balance'],total_supply=sum(x['balance'] for x in advanced.state['accounts'].values()),components=counts,authentic=len(components),altered_refused=len(components),frames=[x['bytes'] for x in frames],seal_bytes=sum(x['bytes'] for x in frames),signature_map_bytes=len(codec.canonical(block['certificate'],max_bytes=derived_bounds(base)['block'])),block_bytes=len(codec.canonical(block,max_bytes=derived_bounds(base)['block'])))
    out.write_bytes(codec.canonical(result));print(json.dumps(result),flush=True)
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]))
