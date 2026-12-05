from gzip import GzipFile
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import sys

from cryptogenesis.codec import MAX_BYTES, loads
from cryptogenesis.ledger import block_id
from cryptogenesis.submission import transaction_id
from eth_abi import encode
from eth_utils import keccak
from qualification.agijobmanager_transcendence import plan
from sovereign_compute.evm import native_address

native_parent, geth, plan_path, output = map(Path, sys.argv[1:])
campaign=native_parent/'campaign'
pub=campaign/'public'
journal=campaign/'journal'
pin='435b162a71b4c341bf7ae8d35ed76746593d3bd7d9bd2bccc37c957a2eb9fa46'
pins={
    'scope':'7c8abd220cdc65e21330e741b52377e343670c9d7b9a75d18d97e0125fc5cf17',
    'source_freeze':'eb04b576d4421491b09ba2da90126dbb48602711c2c8176a4549db7262b767fd',
    'installed_h43_readiness':'92b6dd9e289a83260b9e13c1f0f1d7bb5b14543dc56e36ef44bde0fa2cabcc29',
    'installed_stock_observer_wheel':'63a653f2d23df8d5f0097e2ac9795e04b1af72765d770f6656b728c64435c5b2',
    'matched_geth_funded':'ea80267344a602b379d7267c5fc53bbbfbd4db9fd3dcd9d086293e1736930168',
    'matched_geth_stock_receipt':'9c433c3678ad71c5eb62d8c429a8f9b673e852fb22394e876aca54e5ed748739',
    'matched_geth_signed_history':'c5bfbbee9219964df739b74114f6bb043833b1ff8a044b7903e09d268db866ff',
}
liabilities={'lockedEscrow','lockedAgentBonds','lockedValidatorBonds','lockedDisputeBonds','lockedClaims'}
normalize=lambda address:address.removeprefix('0x').lower()
digest=lambda path:sha256(path.read_bytes()).hexdigest()
def read(path, sha=None):
    raw=path.read_bytes()
    if sha is not None: assert sha256(raw).hexdigest()==sha,str(path)
    return loads(raw)

def read_geth(path, sha=None):
    def unique_object(pairs):
        value = dict(pairs)
        if len(value) != len(pairs):
            raise ValueError(f'Duplicate key: {path}')
        return value

    def finite_float(field):
        value = float(field)
        if not isfinite(value):
            raise ValueError(f'Non-finite number: {path}')
        return value

    raw = path.read_bytes()
    if sha is not None:
        assert sha256(raw).hexdigest() == sha, str(path)
    return json.loads(raw, object_pairs_hook=unique_object, parse_float=finite_float, parse_constant=finite_float)
frozen, plan_pin=plan.load_plan(plan_path)
assert frozen['population']==1000 and plan_pin==pin
expected_jobs=list(plan.jobs(1000))
scope=read(pub/'durable-scope.json',pins['scope'])
readiness=read(native_parent/'readiness-independent.json',pins['installed_h43_readiness'])
producer_freeze=read(native_parent/'source-freeze.json',pins['source_freeze'])
binding=read(pub/'binding.json',scope['binding_sha256'])
genesis=read(pub/'genesis.json',scope['genesis_sha256'])
deployment=read(pub/'deployment.json')
assert scope['plan_sha256']==readiness['plan_sha256']==pin
assert scope['opening']==readiness['opening']==read(pub/'baseline-terminal.json')
assert readiness['genesis_sha256']==scope['genesis_sha256'] and readiness['authority_sha256']==scope['authority_sha256']
assert readiness['scope_sha256']==producer_freeze['prepared_1k_scope_sha256']==pins['scope']
assert producer_freeze['base']=='aa549cae1c21bb7f69e21e2a25fce4060cbbdf3d'
assert producer_freeze['installed_runtime_base']==frozen['native_base']=='055de3aea48d240a2f9cda152abfc3b7a31acbed'
assert readiness['manager']==binding['manager'] and scope['opening']['height']==43
assert deployment['source_release']==frozen['application_commit']
assert deployment['chain_id']==scope['opening']['chain_id']
assert deployment['genesis_sha256']==scope['genesis_sha256']
assert deployment['compiler']['runtime_template_abi_and_dependencies_equal']
assert deployment['compiler']['unadapted_compiler_output_sha256']=='f90a00162aedd8f3f591fa19cea7726ff7f01a42d37f7ee433df78245399977c'
creation=deployment['certified_constructors'][-1]['receipt']['evm']
assert creation['address']==binding['manager'] and creation['creation']['runtime_bytes']==24477
manager_commitment=creation['creation']['code_commitment']
role_compute_ids={name:identity for identity,name in enumerate(sorted(genesis['accounts']),1)}
native_employer=native_address(role_compute_ids[binding['roles']['employer']])

geth_receipt=read_geth(geth/'restore-receipt.json',pins['matched_geth_stock_receipt'])
geth_funded=read_geth(geth/'funded-checkpoint.json',pins['matched_geth_funded'])
geth_opening=read_geth(geth/'opening-checkpoint.json',geth_receipt['checkpoint_sha256']['opening'])
geth_roles=read_geth(geth/'opening.json',geth_receipt['opening_sha256'])['roles']
assert digest(geth/'history.rlp')==pins['matched_geth_signed_history']
assert geth_receipt['plan_sha256']==pin and geth_receipt['status']=='PASS_FRESH_GETH_HISTORY_REPLAY'
assert geth_receipt['funded']==geth_funded['anchor'] and len(geth_funded['jobs'])==1000

opening_path = campaign/'opening-observation.json'
native_opening = read(opening_path, scope['opening_observation_sha256'])
assert native_opening['checkpoint'] == scope['opening']
opening_state = native_opening['application']
assert opening_state['balances'] == geth_opening['balances']
assert opening_state['liabilities'] == geth_opening['liabilities'] == dict.fromkeys(liabilities, '0')
assert opening_state['supply'] == geth_opening['supply'] == '840000000'
assert opening_state['next_job_id'] == int(geth_opening['nextJobId']) == 2
assert opening_state['next_token_id'] == int(geth_opening['nextTokenId']) == 1

funded_path=campaign/'funded-observation.json'
native_funded=read(funded_path,'ae85267fc3e127251cb3eae0588c5e6553556107c82adc1249da43c093e316da')
pages=native_funded['jobs']
assert set(pages)=={'count','pages','schema'}
assert pages['schema']=='sovereign.transcendence-job-evidence-pages.v1'
assert pages['count']==1000 and len(pages['pages'])==len(set(pages['pages']))==10
native_rows=[]
for page in pages['pages']:
    assert len(page)==64 and all(ch in '0123456789abcdef' for ch in page)
    values=read(campaign/'job-evidence-pages'/(page+'.json'),page)
    assert type(values) is list and len(values)==100
    native_rows.extend(values)

native_state=native_funded['application']
assert geth_funded['balances']==native_state['balances']
assert set(native_state['liabilities'])==liabilities and native_state['liabilities']==geth_funded['liabilities']
assert native_state['supply']==geth_funded['supply']=='840000000'
assert sum(map(int,native_state['balances'].values()))==int(native_state['supply'])
assert sum(map(int,native_state['liabilities'].values()))==int(native_state['balances']['manager'])
assert native_state['liabilities']==(dict.fromkeys(liabilities-{'lockedEscrow'},'0')|{'lockedEscrow':'100003997'})
for name in opening_state['balances']:
    expected_change = {'employer': -100003997, 'manager': 100003997}.get(name, 0)
    assert int(native_state['balances'][name]) - int(opening_state['balances'][name]) == expected_change
assert native_state['next_job_id']==int(geth_funded['nextJobId'])==1002
assert native_state['next_token_id']==int(geth_funded['nextTokenId'])==1
assert native_funded['counts']=={'funded':1000,'settled':0,'cancelled':0}
assert native_funded['storage']['signed_storage']==scope['storage_policy']
for expected,nrow,grow in zip(expected_jobs,native_rows,geth_funded['jobs'],strict=True):
    assert expected['id']==nrow['id']==grow['id']
    assert expected['spec']==nrow['spec']==grow['spec']
    assert expected['payout_micro_units']==int(nrow['payout'])==int(grow['core'][2])
    assert nrow['duration_seconds']==int(grow['core'][3])==frozen['assignment_timeout_seconds']
    assert nrow['status']==grow['state']=='funded'
    assert normalize(nrow['employer'])==native_employer
    assert normalize(grow['core'][0])==normalize(geth_roles['employer'])
    assert int(nrow['assigned_agent'],16)==int(grow['core'][1],16)==0
    assert nrow['assigned_at']==int(grow['core'][4])==0
    assert [nrow[key] for key in ('completed','disputed','expired')]==grow['core'][5:8]==[False,False,False]

# The h43 opening already has reference lifecycle history. Only the following
# 1000 transactions are the new population's funding-only enrollment.
old=read(pub/'seals/00000043.json')['native_block']['body']
assert block_id(old)==scope['opening']['block_id'] and old['state_root']==scope['opening']['state_root']
parent=scope['opening']['block_id']
chain=scope['opening']['chain_id']
geth_fund=[]
for batch in sorted((geth/'batches').glob('fund-*.json')):
    geth_fund.extend(read_geth(batch)['records'])
assert len(geth_fund)==1000
assert geth_opening['anchor']['height'] < geth_fund[0]['height']
assert geth_fund[-1]['height'] == geth_funded['anchor']['height'] == 169
assert geth_fund[-1]['block_hash'] == geth_funded['anchor']['hash']
assert len({record['hash'] for record in geth_fund}) == len(geth_fund)
assert sorted(geth_fund, key=lambda record: (int(record['height']), int(record['index']))) == geth_fund
assert sum(int(record['gas']) for record in geth_fund) == int(geth_receipt['funding']['gas'])
assert sum(int(record['fee_wei']) for record in geth_fund) == int(geth_receipt['funding']['fee_wei'])
gas=fee=0
total_funded=0
ids=set()
nonce=None
last_height=None
trace=sha256()
selector=keccak(text='createJob(string,uint256,uint256,string)')[:4]
for index,(job,geth_record) in enumerate(zip(expected_jobs,geth_fund,strict=True),1):
    height=43+index
    with GzipFile(pub/'durable-seals'/f'{height:08}.json.gz') as file:
        seal=loads(file.read(MAX_BYTES+1))
    block=seal['native_block']
    body=block['body']
    assert body['parent_hash']==parent and seal['anchor']['parent']==parent
    parent=block_id(body)
    assert body['height']==seal['anchor']['height']==height
    assert body['chain_id']==seal['anchor']['chain_id']==chain
    certificate=block['certificate']
    assert len(certificate)==3 and set(certificate)<=set(genesis['validators'])
    assert all(set(signatures)=={'ml-dsa-65','slh-dsa-sha2-128f'} for signatures in certificate.values())
    packet,=body['transactions']
    assert packet==read(journal/'packet'/f'{index:08}.json')
    intent=read(journal/'intent'/f'{index:08}.json')
    row=read(journal/'outcome'/f'{index:08}.json')
    tx=packet['body']
    action=tx['payload']['input']
    assert tx==intent['body'] and set(packet['signatures'])=={'ml-dsa-65','slh-dsa-sha2-128f'}
    assert tx['chain_id']==chain and tx['kind']=='compute' and tx['valid_until']==height
    assert tx['actor']==binding['roles']['employer']
    assert intent['phase']==row['phase']=='fund' and intent['role']==row['role']=='employer'
    assert intent['job']==row['job']==job['id'] and intent['timestamp']==body['timestamp']
    assert intent['parent']=={'chain_id':chain,'height':height-1,'tip':body['parent_hash']}
    assert row['height']==height and row['block_id']==parent and row['status']=='committed'
    assert row['evm_outcome']=='success' and row['settlement']=='execution'
    assert tx['payload']['action']=='evm_call' and action['to']==binding['manager'] and action['code']==manager_commitment
    assert action['value']==0 and action['gas']==2_000_000 and row['gas_reservation']==2_000_000
    assert 0<=row['gas']<=row['gas_reservation'] and row['native_fee']==row['gas']+3
    assert nonce is None or tx['nonce']==nonce+1
    nonce=tx['nonce']
    data=selector+encode(['string','uint256','uint256','string'],
                        [job['spec'],job['payout_micro_units'],3600,plan.DETAILS])
    assert bytes.fromhex(action['data'].removeprefix('0x'))==data
    assert geth_record['action']=={'actor':'employer','method':'createJob','expected':1,'event':'JobCreated',
                                  'job':job['id'],'args':[job['spec'],job['payout_micro_units'],3600,plan.DETAILS]}
    assert geth_record['input_sha256']==sha256(data).hexdigest()
    txid=transaction_id(packet)
    assert txid==row['transaction'] and txid not in ids
    ids.add(txid)
    trace.update((txid+' '+parent+'\n').encode())
    gas+=row['gas']
    fee+=row['native_fee']
    total_funded+=job['payout_micro_units']
    last_height=height
assert last_height==1043 and len(ids)==1000 and total_funded==100003997
funded_pin={'height':body['height'],'block_id':parent,'state_root':body['state_root'],'chain_id':chain}
assert native_funded['checkpoint']==funded_pin
assert scope['opening']['block_id']!=parent
assert geth_funded['anchor']['height']==169

# Keep receipt fields tied to source hashes without implying EVM execution verification.
result={'status':'PASS_INDEPENDENT_EXACT_MATCHED_1K_FUNDED_READBACK',
    'plan_sha256':pin,'distinct_funded_jobs':len(native_rows),'first_job_id':native_rows[0]['id'],'last_job_id':native_rows[-1]['id'],
    'native_opening':scope['opening'],'geth_opening':geth_opening['anchor'],
    'native_funded':funded_pin,'geth_funded':geth_funded['anchor'],
    'native_funded_observation_sha256':digest(funded_path),'native_job_evidence_page_sha256s':pages['pages'],
    'native_funding_trace_commitment_sha256':trace.hexdigest(),
    'matched_opening_role_balances_micro_units':opening_state['balances'],
    'matched_role_balances_micro_units':native_state['balances'],'matched_liabilities_micro_units':native_state['liabilities'],
    'matched_supply_micro_units':native_state['supply'],'next_job_id':native_state['next_job_id'],'next_nft_token_id':native_state['next_token_id'],
    'no_new_workload_terminal_calls_before_funded_peak':True,'funded_prefix_canonical_call_count':len(ids),
    'post_peak_native_terminal_status':'NOT RUN IN THIS AUDIT',
    'source_hashes':pins,'native_producer_source_base':producer_freeze['base'],
    'native_producer_source_file_hashes':producer_freeze['current_source_sha256'],
    'native_producer_runtime_scope':'Pinned isolated producer and approved valueless constructor adaptation; official installed stock package is the separately enrolled keyless observer and h43 readiness verifier.',
    'gas_metrics_with_separate_denominations':{'native_journal_charge_gas':gas,'native_journal_fees':fee,
                 'geth_execution_gas':geth_receipt['funding']['gas'],'geth_execution_fee_wei':geth_receipt['funding']['fee_wei']},
    'limitations':'Matches signed funding inputs, linked native seal IDs, independent raw observations and archived Geth funded state. Does not execute another Native stock replay or qualify terminal settlements, distributed operation, latency or fee superiority.'}
output.write_bytes((json.dumps(result,indent=2,sort_keys=True)+'\n').encode())
print(json.dumps({key:result[key] for key in ('status','plan_sha256','distinct_funded_jobs','native_funded',
                                             'matched_liabilities_micro_units','matched_supply_micro_units','post_peak_native_terminal_status')}))
