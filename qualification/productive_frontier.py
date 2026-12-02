"""Replay a public FRONTIER opportunity through two scientific instruments and retained local verification."""
from argparse import ArgumentParser
from csv import DictReader
from hashlib import sha256
from io import BytesIO, StringIO
import gzip
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from cryptogenesis import frontier_adapter, wallet
from cryptogenesis.codec import canonical, digest
from cryptogenesis.frontier_research import read_bounded
from sovereign_compute import frontier, omega_assets, productive_meter, productive_peak

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT/'qualification'/'productive_meter_inputs'
PLAN = '96e5e21944fafea1f47368563a8553996cbb82501ea8848a7794eafa14800e5d'
PINS = '865dd72341338d11fedd484d1ffd24684021ec84dc1f428ca108346c79934d54'
SIGNAL = 'f748c93c40efad5a14baea1fd575d5e825492c184ffda5d75d999fb5f320d85b'
OPPORTUNITY = 'construction:economy-flexible-compute'
CAPS = {'meter':'measure-quarter-energy','peak':'measure-rolling-hour'}
MODULES = {'meter':productive_meter,'peak':productive_peak}


def hash_record(value):
    return sha256(canonical(value)).hexdigest()


def pinned(name, expected):
    data = read_bounded(INPUT/name, 128*1024)
    if sha256(data).hexdigest()!=expected:
        raise ValueError(f'public input checksum differs for {name}')
    return json.loads(data)


def terms(stage):
    if stage not in MODULES:
        raise ValueError('unknown public research stage')
    study = pinned('study.json',PLAN); pins = pinned('source-pins.json',PINS)
    day = study['training_date' if stage=='meter' else 'held_out_date']
    subject = {'measurement':CAPS[stage],'source_doi':study['upstream_doi'],'date':day,'input_sha256':pins[day]}
    criteria = {'subject':subject,'acceptance':study[stage],'study_sha256':PLAN, 'opportunity_sha256':SIGNAL,
                'harness_revision':frontier_adapter.UPSTREAM_COMMIT,
                'source_sha256':{key:sha256(Path(MODULES[key].__file__).read_bytes()).hexdigest() for key in (('meter',) if stage=='meter' else ('meter','peak'))}}
    return {'work_id':hash_record(subject),'criteria_sha256':hash_record(criteria),'criteria':criteria}


def raw_day(stage):
    subject=terms(stage)['criteria']['subject']; date=subject['date']
    with gzip.GzipFile(fileobj=BytesIO(read_bounded(INPUT/(date.replace('/','-')+'.csv.gz'),64*1024))) as stream:
        data=stream.read(128*1024+1)
    if sha256(data).hexdigest()!=subject['input_sha256']:
        raise ValueError('day differs from the public source and prospectively named date')
    return date,data


def conventional(data):
    """Independently bucket the unrounded source minutes using SQLite window and aggregate queries."""
    reader=DictReader(StringIO(data.decode('ascii')), delimiter=';')
    db=sqlite3.connect(':memory:')
    try:
        db.execute('create table sample(minute integer primary key,kw text not null)')
        db.executemany('insert into sample values(?,?)',((i,r['Global_active_power']) for i,r in enumerate(reader)))
        watts='cast(round(cast(kw as real)*1000) as integer)'
        quarters=[r[0] for r in db.execute(f'select sum({watts}) from sample group by minute/15 order by minute/15')]
        hourly=list(db.execute(f'''with windows as (select minute, sum({watts}) over(order by minute rows between
             current row and 59 following) total from sample) select minute,total from windows
             where minute%15=0 and minute<=1380 order by minute'''))
        return quarters,hourly
    finally:
        db.close()


def _stage(stage, connected, directory, parent=None):
    terms_doc=terms(stage); date,data=raw_day(stage); capability=CAPS[stage]
    if parent:
        candidate=connected.retention.retrieve(directory/'flywheel',{'schema_version':1,'conditions':{'operation':CAPS['meter']}},ROOT)
        if [entry['id'] for entry in candidate['records']]!=[parent['retained']]:
            raise ValueError('held-out successor lacks its authenticated retained meter')
    try:
        result = productive_meter.measure(data,date) if stage=='meter' else productive_peak.peaks(data,date)
    except ValueError as error:
        raise ValueError(f'qualification refused for incomplete fixed day {date}; no replacement sample') from error
    quarters,hours=conventional(data)
    if stage=='meter':
        matches=result['quarters_watt_minutes']==quarters and result['daily_watt_minutes']==sum(quarters)
    else:
        maximum=max(total for _,total in hours)
        matches=(result['windows_watt_minutes']==[total for _,total in hours] and result['maximum_watt_minutes']==maximum
                 and result['start_minutes_after_midnight']==[minute for minute,total in hours if total==maximum])
    if not matches:
        raise ValueError('candidate and public-source SQL comparator disagree')
    outcome=hash_record(result)
    specimen={'id':stage,'priority':1,'dependencies':{'criteria':terms_doc['criteria_sha256'],'input':terms_doc['criteria']['subject']['input_sha256']},
              'spec':{'expected':outcome}}
    def adjudicate(spec):
        return {'accepted':matches and spec['expected']==outcome,'outcome_sha256':outcome}
    har=connected.successor_select(connected.evidence_index(capability),[specimen],1,adjudicate)
    if har['unresolved'] or har['verification_calls']!=1 or not har['outcomes'][0]['accepted']:
        raise ValueError('incomplete HARNESS evaluation')
    module=Path(MODULES[stage].__file__)
    implementation={'path':str(module.relative_to(ROOT)),'sha256':sha256(module.read_bytes()).hexdigest()}
    signal=pinned('opportunity.json',SIGNAL)
    graph=connected.graph({'objective':'Measure historical site demand from complete public observations',
         'workshop':{'uncertainty':'How much was used in a measured interval?', 'routes':['reuse meter','check against SQLite'],
                     'sources':[{'title':signal['title']},{'title':'UCI 235 public electricity observations'}],'case_ids':[stage]},
         'artifacts':{stage:implementation},'verification':{'checks':[{'passed':matches}]},'spec':{'inherited_capability':parent['retained'] if parent else None}},
         {'status':'locally-verified'},[])
    evidence={'criteria_sha256':terms_doc['criteria_sha256'],'outcome_sha256':outcome,'upstream':connected.provenance(),
              'public_opportunity_sha256':SIGNAL,'harness':har,'graph_sha256':sha256(json.dumps(graph,sort_keys=True,ensure_ascii=True).encode()).hexdigest(),
              'comparator':'SQLite across raw minute readings','parent':parent['retained'] if parent else None}
    evidence_hash=hash_record(evidence)
    record={'instrument':implementation,'applicability':{'schema_version':1,'conditions':{'operation':capability},
            'assumptions':['1,440 consecutive whole-watt minute observations'],'uncertainty':'historical measurement of one household', 'failures':[]},
            'generative_operator':{'language':'Python','program':{'module':MODULES[stage].__name__}},'provenance':connected.provenance(),
            'verification':{'status':'verified-in-scope','receipt_sha256':evidence_hash},'costs':{},'exposure':[],'supersedes':[]}
    retained=connected.retention.store(directory/'flywheel',record)
    recovered=connected.retention.retrieve(directory/'flywheel',{'schema_version':1,'conditions':{'operation':capability}},ROOT)
    if [entry['id'] for entry in recovered['records']]!=[retained]:
        raise ValueError('qualified capability cannot be recovered')
    artifact={'schema':omega_assets.SCHEMA,'type':'meter-instrument','version':'v1','implementation':omega_assets.artifact_commitment(module),
              'rights':digest('public-meter-study-rights-v1','local digital computation'), 'capabilities':[capability],
              'provenance':[digest('public-meter-study-evidence-v1',evidence_hash)]}
    if parent: artifact['requirements']=[CAPS['meter']]
    omega_assets.metadata_commitment(artifact)
    receipt={**terms_doc,'outcome_sha256':outcome,'evidence_sha256':evidence_hash,'artifact':artifact,'retained':retained}
    wallet.write_json(directory/(stage+'-receipt.json'), receipt)
    wallet.write_json(directory/(stage+'-result.json'), result)
    wallet.write_json(directory/(stage+'-evidence.json'), evidence)
    (directory/(stage+'-graph.json')).write_text(json.dumps(graph,sort_keys=True,ensure_ascii=True)+'\n')
    return receipt


def _produce(output,harness,*,last="peak"):
    output.mkdir()
    connected=frontier_adapter.connect(harness)
    meter=_stage('meter',connected,output)
    receipts={'meter':meter}
    if last=='peak':
        receipts['peak']=_stage('peak',connected,output,meter)
    return receipts


def build(output,harness,catalogue=None,*,last="peak"):
    if last not in MODULES: raise ValueError("unknown terminal productive stage")
    output=Path(output)
    with TemporaryDirectory(dir=output.parent) as temp:
        root=Path(temp)
        if catalogue is not None:
            captured=frontier.capture_public(catalogue,root/'record.json',opportunity=OPPORTUNITY)
            if captured['upstream_sha256']!=SIGNAL: raise ValueError('public catalogue record differs')
        packets=_produce(root/'packet',harness,last=last)
        if output.exists() or output.is_symlink(): raise FileExistsError(output)
        (root/'packet').rename(output)
    return packets


def verify(output,harness,*,last="peak"):
    if last not in MODULES: raise ValueError("unknown terminal productive stage")
    output=Path(output)
    with TemporaryDirectory() as temporary:
        reference=Path(temporary)/'packet'; receipts=_produce(reference,harness,last=last)
        expected={p.relative_to(reference) for p in reference.rglob('*') if p.is_file()}
        actual={p.relative_to(output) for p in output.rglob('*') if p.is_file() or p.is_symlink()}
        if output.is_symlink() or expected!=actual or any(read_bounded(output/p,1024*1024)!=(reference/p).read_bytes() for p in expected):
            raise ValueError('stored productive evidence differs from the public-source reconstruction')
        return receipts


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__);parser.add_argument('action',choices=['build','verify']);parser.add_argument('output',type=Path)
    parser.add_argument('--harness',type=Path,required=True);parser.add_argument('--catalogue',type=Path)
    parser.add_argument('--last',choices=('meter','peak'),default='peak');args=parser.parse_args()
    result=build(args.output,args.harness,args.catalogue,last=args.last) if args.action=='build' else verify(args.output,args.harness,last=args.last)
    print(json.dumps({k:{key:r[key] for key in ('work_id','outcome_sha256','evidence_sha256')} for k,r in result.items()}))
