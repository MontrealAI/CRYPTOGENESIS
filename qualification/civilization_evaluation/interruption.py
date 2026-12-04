"""Recover a previously entitled archive delivery across a real SIGKILL and recheck the signed output."""
import argparse
from pathlib import Path
import json
import os
import shutil
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from .common import canonical, data, digest, file_hash, require, save
from .catalogs import certify_recovered, create_case
from .portable_sources import open_projection
from .meter import fetch


def read_range(store,r):
    with (store/'packs'/r['offer']).open('rb') as f:
        body=os.pread(f.fileno(),r['length'],r['offset'])
    require(len(body)==r['length'],'incomplete transfer');return body


def flush(path,body):
    with path.open('wb') as f:f.write(body);f.flush();os.fsync(f.fileno())


def writer(store,planfile,journal,case_hash):
    plan=data(planfile);first=plan['requests'][0];payload=read_range(store,first)
    flush(journal/'original-range.bin',payload);flush(journal/'receipt.json',canonical({'case_sha256':case_hash,'plan_sha256':file_hash(planfile),'range':first,'body_sha256':digest(payload),'bytes':len(payload)})); fd=os.open(journal,os.O_DIRECTORY);os.fsync(fd);os.close(fd)
    print('fsynced',flush=True);signal.pause()


def recover(packet,stage,folder):
    sources=open_projection(packet/'corpus');paths=packet/'stages'/stage;report=data(paths/'technical-report.json');receipt=data(paths/(stage+'.json'));case_ob=report['results'][0]; row=case_ob['physical'];require(row['classification']=='verified-complete' and len(row['ranges'])>=2,'choose a genuinely multi-response original')
    with TemporaryDirectory(prefix='r01-paused-receiver-') as temp:
        tmp=Path(temp);root=tmp/'original';case,_=create_case(sources,stage,0,bytes.fromhex(report['stage_reveal_hex']),root);arch=paths/'cases'/case['case_id'];plan=arch/'candidate-plan.json';orders=data(plan)['requests'];journal=tmp/'partial';journal.mkdir()
        require(digest(canonical(case))==file_hash(arch/'case.json') and file_hash(paths/'technical-report.json')==receipt['evaluation_sha256'],'externally held accepted report changed')
        cmd=[sys.executable,'-m','qualification.civilization_evaluation.interruption','--writer',str(root),str(plan),str(journal),file_hash(arch/'case.json')]
        p=subprocess.Popen(cmd,stdout=subprocess.PIPE,text=True);line=p.stdout.readline();require(line=='fsynced\n','first range never became durable');killed=time.perf_counter_ns();p.kill();require(p.wait()==-signal.SIGKILL,'actual abrupt worker exit was not SIGKILL');p.stdout.close()
        def authenticate(holding, first_body, enrollment):
            require(holding['case_sha256']==enrollment and holding['plan_sha256']==file_hash(plan) and holding['range']==orders[0] and holding['bytes']==len(first_body)==row['ranges'][0]['body_bytes'] and holding['body_sha256']==digest(first_body)==row['ranges'][0]['response_sha256'],'mismatched retained durable range')
        state=data(journal/'receipt.json');first=(journal/'original-range.bin').read_bytes();authenticate(state,first,file_hash(arch/'case.json'));bad={}
        for name,body,ck in [('wrong_case',first,'0'*64),('mutated_first_range',first[:-1]+bytes([first[-1]^1]),file_hash(arch/'case.json')),('truncated_first_range',first[:-1],file_hash(arch/'case.json'))]:
            try:authenticate(state,body,ck)
            except ValueError:bad[name]=True
            else:raise ValueError('corrupt resumption was accepted')
        retained=tmp/'downloaded';(retained/'packs').mkdir(parents=True);shutil.copytree(root/'holdings',retained/'holdings');shutil.copyfile(root/'lineage.json',retained/'lineage.json');sent=[]
        for i,order in enumerate(orders):
            body=first if i==0 else read_range(root,order);source='durable-prior-response' if i==0 else 'fresh-provider-response';require(digest(body)==row['ranges'][i]['response_sha256'],'received range differs from independent original receipt')
            path=retained/'packs'/order['offer'];fd=os.open(path,os.O_RDWR|os.O_CREAT,0o600)
            try: require(os.pwrite(fd,body,order['offset'])==len(body),'incomplete receipt write')
            finally:os.close(fd)
            sent.append({'origin':source,'bytes':len(body),'offset':order['offset'],'sha256':digest(body)})
        output=tmp/'new-checkpoint';r=fetch(case,data(plan),retained,output,case_ob['minimum_billed_bytes']);native=certify_recovered(retained,output,case);require(r['delivery_sha256']==row['delivery_sha256'] and r['billed_bytes']==row['billed_bytes'],'resumed recipient bytes differ from original')
        result={'schema':'sovereign.civilization.physical-range-restart.v1','published_stage_receipt_sha256':file_hash(paths/(stage+'.json')),'funding_checkpoint_sha256':receipt['funding_checkpoint_sha256'],'case_sha256':file_hash(arch/'case.json'),'plan_sha256':file_hash(plan),'original_body_bytes':row['body_bytes'],'actual_killed_exit':-9,'first_range_bytes_reused':len(first),'provider_bytes_after_restart':sum(x['bytes'] for x in sent[1:]),'whole_response_downloads':len(sent),'additional_downloads_of_first_range':0,'actual_source_intervals':sent,'adverse':bad,'written_output_bytes':r['output_bytes'],'resumed_delivery_sha256':r['delivery_sha256'],'original_delivery_sha256':row['delivery_sha256'],'verified_native':native,'kill_to_authenticated_final_ns':time.perf_counter_ns()-killed,'scope':'Restarted original entitled immutable data only, no new order, signer, provider payment, outside institutional operation or change to frozen verdict.'}
        save(folder,result);return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--writer',nargs=4);p.add_argument('--packet',type=Path);p.add_argument('--output',type=Path);p.add_argument('--stage',default='FC-C');a=p.parse_args()
    if a.writer:writer(*[Path(x) for x in a.writer[:3]],a.writer[3])
    else:print(json.dumps(recover(a.packet,a.stage,a.output),sort_keys=True))
