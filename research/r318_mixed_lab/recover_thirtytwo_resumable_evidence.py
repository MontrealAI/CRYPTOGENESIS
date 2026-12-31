"""Package an independently retained actual signed H49 seal, no new signatures."""
import argparse,json
from pathlib import Path
from zipfile import ZipFile
from hashlib import sha256
from cryptogenesis import codec
from registry_group_native_lab import RegistryBound
from qualification.chained_peer import verify_seal
from verify_registry_group_native import read
from verify_native_round import need
def main(archive,dst):
 dst.mkdir(mode=0o700)
 with ZipFile(archive) as z:
  need(z.testzip() is None,'ZIP_CRC')
  for line in z.read('SHA256SUMS').decode().splitlines():
   digest,name=line.split('  ',1);need(sha256(z.read(name)).hexdigest()==digest,'MEMBER_INTEGRITY')
  for name in ['bound.json','origin','opening-prior','prepared.json','intents/49.json']+[str(i) for i in range(1,49)]:
   p=dst/name;p.parent.mkdir(exist_ok=True,parents=True);p.write_bytes(z.read('history/'+name))
  ev=dst/'peer-round-evidence';ev.mkdir()
  for name in z.namelist():
   if name.startswith('history/peer-round-evidence/run-') and name.endswith('.json'):
    (ev/Path(name).name).write_bytes(z.read(name))
  l=RegistryBound(read(dst/'bound.json'))
  for h in range(1,49):l.commit(read(dst/str(h))['block'])
  ids=tuple(sorted(l.state['validators']));need(len(ids)==32 and l.quorum==22,'EXACT_ROSTER')
  cmd=codec.loads((dst/'intents/49.json').read_bytes());proposal=l.prepare_block([cmd['intent']],timestamp=cmd['timestamp'])
  statuses=[];selected=None
  for n in ids:
   raw=z.read('history/actual-peer-seals/'+n+'.json');wrapped=codec.loads(raw)
   need(codec.canonical(wrapped)+b'\n'==raw,'ACTUAL_SEAL')
   (ev/f'49-{n}.json').write_bytes(raw)
   status=codec.loads(z.read('history/actual-peer-status/'+n+'.json'));statuses.append(status)
   need(status['identity']==n and status['height']==status['store_height']==49 and status['sources']['49']==wrapped['source'],'ACTUAL_FINAL_STATUS')
   if selected is None:selected=wrapped['seal']
  advanced=verify_seal(l,selected,[proposal]);receipt=l.commit(selected['native_block'])
  need(l.state==advanced.state and all(v['tip']==l.tip and v['state_root']==l.state_commitment() for v in statuses),'ACTUAL_STATE')
  (dst/'49').write_bytes(codec.canonical(dict(block=selected['native_block'],receipt=receipt,state=l.state)))
  (dst/'seal-49.json').write_bytes(codec.canonical(selected))
  # Final status file is sourced from existing raw actual status snapshots.
  (ev/'run-3-final.json').write_bytes(codec.canonical(statuses)+b'\n')
  (dst/'summary.json').write_bytes(codec.canonical(dict(scope='reconstructed packaging from actual signed H49 seals and retained 32 final native Store readbacks, no new signatures or re-execution of original payment; common local administration',origin=l.chain_id,tip=l.tip,height=49,prefix_height=48,round=selected['precommits']['round'],native_quorum=len(selected['native_block']['certificate']),run=3,command_sha256=sha256((dst/'intents/49.json').read_bytes()).hexdigest(),supply_atoms=sum(v['balance'] for v in l.state['accounts'].values())))+b'\n')
 print('RETAINED_ACTUAL_SEAL_REPACKAGED',l.height,l.tip,flush=True)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('archive',type=Path);p.add_argument('destination',type=Path);a=p.parse_args();main(a.archive,a.destination)
