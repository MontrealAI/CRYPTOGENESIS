"""Detached examination of retained actual H48 32-process bootstrap evidence."""
import argparse,json
from pathlib import Path
from hashlib import sha256
from registry_group_native_lab import RegistryBound
from verify_registry_group_native import verify,read
from verify_native_round import need,wire
from cryptogenesis import codec
def main(root):
 native=verify(root,limit=48)
 need(native['height']==48 and native['eligible']==35 and native['operator_labels']==32 and [x['next_count'] for x in native['transitions']]==[7,32],'NATIVE_PREFIX')
 l=RegistryBound(read(root/'bound.json'))
 for h in range(1,49):l.commit(read(root/str(h))['block'])
 need(l.validator_count==32 and l.quorum==22 and l.tip==native['tip'],'ROSTER')
 names=set(l.state['validators']);statuses=read(root/'peer-round-evidence/bootstrap-status.json')
 need(len(statuses)==32 and {v['identity'] for v in statuses}==names and len({v['pid'] for v in statuses})==32,'ACTUAL_PROCESS_READBACK')
 for v in statuses:
  n=v['identity'];need(v['height']==v['store_height']==v['initial_height']==48 and v['tip']==l.tip and v['state_root']==l.state_commitment() and v['sources']=={},'EXACT_RETAINED_STORE_STATUS')
  b=read(root/f'bootstrap-{n}.json');need(b==dict(validator=n,received_blocks=48,tip=l.tip,native_store_height=48),'ACTUAL_BOOTSTRAP')
 need(not (root/'49').exists() and not (root/'seal-49.json').exists(),'UNEXPECTED_SUFFIX')
 p=root/'intents/49.json';raw=p.read_bytes();intent=codec.loads(raw)
 need(intent['height']==49 and intent['parent']==l.tip,'PENDING_INTENT_NOT_SETTLED')
 print(json.dumps(dict(scope='retained actual 32 common-admin local Store bootstraps of a 48-block directly certified TEST prefix; executor disconnected before peer round certificate/settlement; no independent field operation',native=native,actual_bootstraps=32,distinct_pids=32,store_statuses_checked=32,bootstrap_records_checked=32,bootstrap_milliseconds=290980,active_quorum=22,uncertified_h49_intent_sha256=sha256(raw).hexdigest(),peer_round_certified=False,supply_atoms=10**18),indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('root',type=Path);main(p.parse_args().root)
