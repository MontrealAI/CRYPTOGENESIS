"""Physically read only authorized response ranges and reconstruct independently pinned originals."""
import os
import time
from pathlib import Path
import zstandard

from .common import canonical, data, digest, file_hash, number, require, sha_string, token


def verify_catalog(case, store):
    require(case['schema']=='sovereign.civilization.recovery-case.v1' and token(case['case_id']), 'wrong case binding')
    require(number(case['budget_bytes']) and len(case['receivers']) in (1,2) and 1<=len(case['targets'])<=16 and len(case['offers'])<=16,'bad resource limits')
    targets={t['id']:t for t in case['targets']}; receivers={r['id']:r for r in case['receivers']}; offers={o['id']:o for o in case['offers']}
    require(len(targets)==len(case['targets']) and len(receivers)==len(case['receivers']) and len(offers)==len(case['offers']),'duplicate catalog identity')
    for key,t in targets.items():
        require(token(key) and number(t['bytes'],1) and sha_string(t['sha256']), 'bad target')
    for key,r in receivers.items():
        require(token(key) and all(len(set(r[k]))==len(r[k]) and set(r[k])<=targets.keys() for k in ('have','want')),'bad receiver holdings or requested scope')
    lineage=data(store/'lineage.json')
    require(lineage['case_sha256']==digest(canonical(case)) and lineage['objects']=={k:t['sha256'] for k,t in targets.items()},'independently retained catalog/object binding differs')
    for key,o in offers.items():
        require(token(key) and isinstance(o['available'],bool) and number(o['bytes']) and number(o['fixed_bytes']) and number(o['wire_cap']) and sha_string(o['sha256']),'bad provider')
        require(len(o['recipients'])==len(set(o['recipients'])) and set(o['recipients'])<=receivers.keys(),'unknown receiver or duplicate provider scope')
        end=0
        for m in sorted(o['members'],key=lambda x:x['offset']):
            require(m['id'] in targets and number(m['offset']) and number(m['length'],1) and m['offset']>=end and m['offset']+m['length']<=o['bytes'],'overlap, unknown member or invalid interval')
            require(sha_string(m['representation_sha256']) and m['codec'] in ('raw','zstd','zstd-dict') and (m['codec']!='zstd-dict' or m['base'] in targets),'unknown representation')
            end=m['offset']+m['length']
    return targets,receivers,offers


def fetch(case, plan, store, destination, exact_minimum, *, local_stream=False):
    started=time.perf_counter_ns();cpu=time.process_time_ns(); store=Path(store);destination=Path(destination)
    targets,receivers,offers=verify_catalog(case,store)
    require(isinstance(plan,dict) and plan.get('status') in ('complete','infeasible'),'unknown plan')
    missing={(rec,i) for rec,r in receivers.items() for i in set(r['want'])-set(r['have'])}
    # The public catalog is independently bound in custody. The receiver always re-hashes its own bytes.
    holdings={};holding_bytes=0; output_bytes=0; retrieved={}
    for receiver,r in receivers.items():
        for obj in r['have']:
            path=store/'holdings'/receiver/obj; payload=path.read_bytes(); t=targets[obj]
            require(len(payload)==t['bytes'] and digest(payload)==t['sha256'],'initial holding is corrupt')
            holdings[receiver,obj]=payload;holding_bytes+=len(payload)
    if plan['status']=='infeasible':
        rows=plan.get('unserved');require(isinstance(rows,list) and len(rows)==len(missing) and all(isinstance(k,dict) and set(k)=={'receiver','target'} for k in rows) and {(k['receiver'],k['target']) for k in rows}==missing,'wrong missing-item inventory')
        require(exact_minimum is None,'feasible service was refused')
        return {'classification':'verified-infeasible','billed_bytes':0,'body_bytes':0,'headers':0,'output_bytes':0,'requests':0,'initial_holding_bytes':holding_bytes,'whole_reference_bytes':0,'cpu_ns':time.process_time_ns()-cpu,'physical_ns':time.perf_counter_ns()-started,'delivery_sha256':digest(canonical(sorted(missing)))}
    require(set(plan)=={'status','requests'} and isinstance(plan['requests'],list) and len(plan['requests'])<=512 and exact_minimum is not None,'false service or malformed request inventory')
    accounts={p:0 for p in offers}; body_bytes=headers=0; traces=[]
    for order in plan['requests']:
        require(set(order)=={'offer','offset','length','recipients'} and order['offer'] in offers,'unbound request')
        provider=offers[order['offer']];offset=order['offset'];length=order['length']; recipients=order['recipients']
        require(provider['available'] and number(offset) and number(length,1) and len(recipients)>0 and len(set(recipients))==len(recipients) and set(recipients)<=set(provider['recipients']),'source unavailable or unauthorized recipients')
        members=provider['members'];stop=offset+length
        require(any(offset==m['offset'] for m in members) and any(stop==m['offset']+m['length'] for m in members),'range splits an authenticated member or is outside source')
        cost=length+provider['fixed_bytes'];accounts[order['offer']]+=cost;body_bytes+=length;headers+=provider['fixed_bytes']
        require(accounts[order['offer']]<=provider['wire_cap'] and body_bytes+headers<=case['budget_bytes'],'range exceeds provider or global byte budget')
        path=store/'packs'/provider['id']; fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
        try: response=os.pread(fd,length,offset)
        finally:os.close(fd)
        require(len(response)==length,'truncated original response')
        trace={'provider':provider['id'],'offset':offset,'body_bytes':length,'fixed_bytes':provider['fixed_bytes'],'recipients':sorted(recipients),'response_sha256':digest(response)}
        if local_stream:
            from .wire import exchange
            response,trace['local_application_stream']=exchange(order,provider['sha256'],response,provider['fixed_bytes'])
        traces.append(trace)
        for m in members:
            if not offset<=m['offset'] or m['offset']+m['length']>stop:continue
            chunk=response[m['offset']-offset:m['offset']-offset+m['length']]
            require(digest(chunk)==m['representation_sha256'],'tampered range representation')
            obj=m['id'];t=targets[obj]
            for rec in recipients:
                if (rec,obj) not in missing or (rec,obj) in retrieved:continue
                if m['codec']=='zstd-dict' and (rec,m['base']) not in holdings:continue
                if m['codec']=='raw':out=chunk
                else:
                    dictionary=zstandard.ZstdCompressionDict(holdings[rec,m['base']],dict_type=zstandard.DICT_TYPE_RAWCONTENT) if m['codec']=='zstd-dict' else None
                    out=zstandard.ZstdDecompressor(dict_data=dictionary).decompress(chunk,max_output_size=t['bytes'])
                require(len(out)==t['bytes'] and digest(out)==t['sha256'],'decoded physical bytes differ from original target')
                retrieved[rec,obj]=out
    require(missing==retrieved.keys(),'incomplete recipient recovery')
    outputs=[]
    for rec,r in receivers.items():
        dest=destination/rec;dest.mkdir(parents=True,exist_ok=True)
        for obj in sorted(r['want']):
            payload=retrieved.get((rec,obj),holdings.get((rec,obj)))
            (dest/obj).write_bytes(payload);require(file_hash(dest/obj)==targets[obj]['sha256'],'written output failed receiver readback')
            output_bytes+=len(payload);outputs.append([rec,obj,len(payload),targets[obj]['sha256']])
    return {'classification':'verified-complete','billed_bytes':body_bytes+headers,'exact_minimum_bytes':exact_minimum,'body_bytes':body_bytes,'headers':headers,'requests':len(traces),'ranges':traces,'output_bytes':output_bytes,'initial_holding_bytes':holding_bytes,'whole_reference_bytes':sum(t['bytes'] for t in targets.values()),'cpu_ns':time.process_time_ns()-cpu,'physical_ns':time.perf_counter_ns()-started,'delivery_sha256':digest(canonical(outputs))}
