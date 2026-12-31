"""Signer-free HTTP transfer of an authentic over-limit composite seal.
Not actual peer-sync settlement: the server serves preserved signed evidence.
"""
import argparse,json
from pathlib import Path
from threading import Thread
from copy import deepcopy
from cryptogenesis import codec
from qualification.distributed_peer import _Server
from qualification.chained_peer import verify_seal
from committee_seal_frames import pack
from committee_framed_transport import Handler,packet_snapshot,seal_pull,read_persisted,decode_snapshot,need,hashof
from registry_group_native_lab import RegistryBound
from verify_registry_group_native import read

def main(root):
    base=RegistryBound(read(root/'bound.json'))
    for h in range(1,49):base.commit(read(root/str(h))['block'])
    _,seal=read_persisted(root/'framed-seal-49')
    manifest,parts=pack(seal)
    basepath='/framed-seal/49'
    wire={basepath:manifest,**{basepath+'/'+k:b for k,b in parts.items()}}
    server=_Server(('127.0.0.1',0),Handler)
    server.packet_snapshot=packet_snapshot([]);server.framed_seals=wire
    th=Thread(target=server.serve_forever,daemon=True);th.start()
    def readback():return seal_pull(server.server_port,49)
    try:
        restored=readback();need(restored==seal,'EXACT_HTTP_SEAL')
        advanced=verify_seal(base,restored)
        need(advanced.state==read(root/'49')['state'],'EXACT_HTTP_STATE')
        rejected=0
        for k,b in parts.items():
            for bad in (b[:-1],b'!'+b[1:]):
                server.framed_seals={**wire,basepath+'/'+k:bad}
                need(readback() is None,'BAD_HTTP_COMPONENT_ACCEPTED');rejected+=1
        # Correct hashes do not authorize false semantics.
        altered=deepcopy(seal);altered['timeouts'][0].pop()
        m,p=pack(altered);server.framed_seals={basepath:m,**{basepath+'/'+k:v for k,v in p.items()}}
        reconstructed=readback();need(reconstructed==altered,'REHASHED_COMPONENT_PARSE')
        try:verify_seal(base,reconstructed)
        except ValueError:rejected+=1
        else:raise ValueError('REHASHED_SEMANTIC_TAMPER_ACCEPTED')
        server.framed_seals=wire
        need(readback()==seal,'RECOVERY_READ')
        print(json.dumps(dict(scope='signer-free real loopback HTTP transfer of preserved authentic H49 composite, not same live peer-sync',components=len(parts),bytes=len(manifest)+sum(map(len,parts.values())),max_component=max(map(len,parts.values())),exact_semantic_reconstruction=True,native_tip=advanced.tip,native_state_root=advanced.state_commitment(),transport_and_native_tamper_refusals=rejected),indent=2))
    finally:server.shutdown();server.server_close()
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);main(p.parse_args().root)
