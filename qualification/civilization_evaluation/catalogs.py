"""Recreate an authenticated owner order, independent provider packs and endpoint-specific holdings."""
import hashlib
import hmac
import json
import os
import random
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import time
import zstandard

from cryptogenesis import state_pages
from qualification.native_history import observe_history
from .common import canonical, contract, data, digest, file_hash, require, save


def native_suffix(objects):
    with TemporaryDirectory() as directory:
        part=Path(directory);(part/'seals').mkdir();(part/'genesis.json').write_bytes(objects['genesis'])
        for h in range(1,6): (part/'seals'/f'{h:08}.json').write_bytes(objects[f'seal{h}'])
        head=json.loads(objects['checkpoint']); states=[]
        ledger=observe_history(part/'genesis.json',part/'seals',head,lambda s,b:states.append({'height':s.height,'block':s.tip}))
        require(ledger.height==head['height']==5 and ledger.tip==head['block_id'],'native suffix does not reach the enrolled terminal head')
        return {'native_blocks':ledger.height,'head_sha256':digest(objects['checkpoint']),'tip':ledger.tip,'states':states}


class Sources:
    def __init__(self, domain_archive, populated_archive):
        refs=contract()['public_inputs']; start=time.perf_counter_ns();self.raw={};self.paths={}
        require(file_hash(domain_archive)==refs['domain_archive_sha256'] and file_hash(populated_archive)==refs['populated_archive_sha256'],'external original full archive SHA differs')
        with ZipFile(domain_archive) as z:
            names={'genesis':'genesis.json','checkpoint':'head.json',**{f'seal{i}':f'seals/{i:08}.json' for i in range(1,6)}}
            for key,name in names.items():self.raw[key]=z.read(name);self.paths[key]=['domain',name]
        require(digest(self.raw['checkpoint'])==refs['domain_head_sha256'],'independent domain head differs')
        self.native=native_suffix(self.raw)
        with ZipFile(populated_archive) as z:
            h=z.read('head.json');require(digest(h)==refs['populated_head_sha256'],'separately held populated head differs')
            mb=z.read('snapshot/manifest.json');manifest=json.loads(mb);index=manifest['index'];head=json.loads(h)
            require(manifest['head']==head and state_pages.root(index)==head['state_root'],'populated snapshot differs from held native state root')
            self.pages=[]
            for n,ref in enumerate(index['pages']):
                name='snapshot/pages/'+ref.replace(':','-')+'.json';key=f'state{n:02}';b=z.read(name)
                require(state_pages.object_digest(json.loads(b))==ref,'native source page is outside selected head')
                self.raw[key]=b; self.paths[key]=['populated',name];self.pages.append(key)
            self.populated={'native_height':head['height'],'head_sha256':digest(h),'state_root':head['state_root'],'state_index_sha256':digest(mb),'native_hashes':len(self.pages)}
        self.setup_ns=time.perf_counter_ns()-start


def derive_salt(master,stage):
    return hmac.digest(master,('civilization-r01-v1/'+stage).encode(),'sha256')


def create_case(sources, stage, index, stage_salt, dest, *, public=False):
    terms=contract(); spec=terms['stages'][stage];count=spec['positive']+spec['negative']
    require(0<=index<count and (public or digest(stage_salt)==terms['stage_population_sha256'][stage]),'index or committed stage entropy differs')
    rng=random.Random(int.from_bytes(hashlib.sha256(stage_salt+b'\0'+str(index).encode()).digest(),'big'))
    dest=Path(dest);dest.mkdir(parents=True,exist_ok=False);(dest/'packs').mkdir();start=time.perf_counter_ns()
    successor=stage=='FC-S';num=2 if successor else 1;positive=index<spec['positive'];selected=rng.sample(sources.pages,3)
    keys=['genesis','checkpoint',*[f'seal{h}' for h in range(1,6)],*selected]
    ids={key:'o'+hashlib.sha256((str(rng.getrandbits(96))+key).encode()).hexdigest()[:11] for key in keys}
    owners=['north','south'][:num];receivers=[];requested={};wanted_by={}
    for i,owner in enumerate(owners):
        cutoff=3+(index+i)%2; already={'genesis','checkpoint',*[f'seal{h}' for h in range(1,cutoff+1)],selected[(i+1)%3]}
        want=set(keys[:7])|{selected[i],selected[2]}; requested[owner]=want-already;wanted_by[owner]=set(want)
        receivers.append({'id':owner,'have':sorted(ids[x] for x in already),'want':sorted(ids[x] for x in want)})
        hdir=dest/'holdings'/owner;hdir.mkdir(parents=True)
        for key in already:(hdir/ids[key]).write_bytes(sources.raw[key])
    needs=sorted(set().union(*requested.values())); offers=[];codec_meter={'raw_input_bytes':0,'representation_bytes':0};base='seal3'
    def provider(ident,items,kind,recipients,available=True,fee=None):
        items=items.copy();rng.shuffle(items);members=[];body=bytearray(); overhead=fee if fee is not None else rng.choice((96,224,512,1100,2600))
        for key in items:
            gap=rng.randint(0,450) if members else 0;body.extend(rng.randbytes(gap));raw=sources.raw[key];m={'id':ids[key],'offset':len(body),'codec':kind}
            if kind=='raw':rep=raw
            elif kind=='zstd':rep=zstandard.ZstdCompressor(level=3).compress(raw)
            else:
                zdict=zstandard.ZstdCompressionDict(sources.raw[base],dict_type=zstandard.DICT_TYPE_RAWCONTENT)
                rep=zstandard.ZstdCompressor(level=3,dict_data=zdict).compress(raw);m['base']=ids[base]
            m.update(length=len(rep),representation_sha256=digest(rep));members.append(m);body.extend(rep)
            codec_meter['raw_input_bytes']+=len(raw);codec_meter['representation_bytes']+=len(rep)
        pid=ident+'-'+format(rng.getrandbits(24),'06x');(dest/'packs'/pid).write_bytes(body)
        o={'id':pid,'members':members,'bytes':len(body),'sha256':digest(body),'recipients':recipients,'available':available,'fixed_bytes':overhead,'wire_cap':len(body)+len(members)*overhead}
        offers.append(o);return o
    source0=provider('literal',needs,'raw',owners,fee=900)
    source1=provider('standard',needs,'zstd',owners,fee=256+(index%3)*80)
    # Each endpoint also has private supply. A base-relative or shared representation can prevail.
    for i,rec in enumerate(owners):
        provider('private'+str(i),sorted(requested[rec]),'zstd-dict',[rec],fee=rng.choice((72,160,700)))
    alt=provider('subset',rng.sample(needs,max(1,len(needs)-1)),'zstd',owners,available=index%4!=1)
    alt['wire_cap']=max(1,alt['bytes']*rng.randint(40,95)//100)
    if successor:
        provider('shared-delta',needs,'zstd-dict',owners,available=index%5!=1,fee=rng.choice((64,120,1200)))
        source0['wire_cap']=max(1,source0['wire_cap']*(60+index%39)//100)
    budget=source1['bytes']+source1['fixed_bytes']+rng.randint(0,10000)
    if stage=='FC-D':budget=source0['wire_cap']+source1['wire_cap']
    if not positive:
        mode=(index-spec['positive'])%3
        if mode==0: budget=0
        elif mode==1:
            for o in offers:o['wire_cap']=min(o['wire_cap'],8)
        else:
            for o in offers:
                if any(m['id']==ids['seal5'] for m in o['members']):o['available']=False
    rng.shuffle(offers)
    targets=[{'id':ids[k],'bytes':len(sources.raw[k]),'sha256':digest(sources.raw[k])} for k in keys];rng.shuffle(targets)
    case={'schema':'sovereign.civilization.recovery-case.v1','case_id':('public-' if public else '')+stage+'-'+str(index+1).zfill(3),'stage':'successor' if successor else 'parent','budget_bytes':budget,'targets':targets,'offers':offers,'receivers':receivers}
    save(dest/'case.json',case);lineage={'case_sha256':digest(canonical(case)),'objects':{t['id']:t['sha256'] for t in targets},'selector':{ids[k]:sources.paths[k] for k in keys},'semantic_ids':ids,'native_domain':sources.native,'native_populated':sources.populated,'positive_by_design':positive,'raw_representations':codec_meter,'original_state_commitments':[terms['public_inputs']['domain_archive_sha256'],terms['public_inputs']['populated_archive_sha256']]};save(dest/'lineage.json',lineage)
    return case,{'prepared_ns':time.perf_counter_ns()-start,'catalog_bytes':len(canonical(case)),'stored_pack_bytes':sum(o['bytes'] for o in offers),'codec_meter':codec_meter,'funded_stage':stage}


def certify_recovered(root, output, case):
    line=data(Path(root)/'lineage.json'); ids=line['semantic_ids'];results={}
    for r in case['receivers']:
        original={k:(Path(output)/r['id']/ids[k]).read_bytes() for k in ['genesis','checkpoint',*[f'seal{h}' for h in range(1,6)]]}
        proof=native_suffix(original);require(proof==line['native_domain'],'recovered suffix differs from independently certified prior lineage')
        results[r['id']]=proof
    return results
