#!/usr/bin/env python3
"""Public, exact-version reference history. Offline by default. No operational authority."""
from base64 import b64decode
from datetime import datetime
from hashlib import sha1, sha256
import argparse,json,re,sys
from pathlib import Path
from urllib.request import HTTPRedirectHandler, Request, build_opener
from importlib.util import spec_from_file_location,module_from_spec
HERE=Path(__file__).resolve().parent
LOG=HERE/'history.json'
REPO='MontrealAI/AGI-Alpha-Invention-Flywheel-Lab'
CANONICAL='ee2d08580578eef0b6042d8393e8376df99952f6'
INBOX='publication/frontier-watch-refs.json'
HOLDS='publication/frontier-public-holds.json'
PARSER='scripts/frontier_public_watch.py'
PARSER_HASH='8df81c288e717d12ffc97657001c05e181bdd8f4452992a5666dfa9a553c8513'
HOLDS_HASH='f297845f97eef90f7450a80e855a515d90f50a4112ccebaf2665689f2e3bd72f'
NAMES=('living-possibility-watch','possible-now','verified-invention-watch')
ZERO='0'*64
def require(ok,msg):
    if not ok:raise ValueError(msg)
def digest(raw):return sha256(raw).hexdigest()
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')
def blob(raw):return sha1(f'blob {len(raw)}\0'.encode()+raw,usedforsecurity=False).hexdigest()
def commit(x):return isinstance(x,str) and re.fullmatch('[0-9a-f]{40}',x) is not None
def stamp(v):
    dt=datetime.strptime(v,'%Y-%m-%dT%H:%M:%SZ')
    require(dt.strftime('%Y-%m-%dT%H:%M:%SZ')==v,'invalid observation date')
    return v

# Exact selected declarations from the public parser at CANONICAL, without the publisher.
SCHEMA = 'frontier-omega-alpha/public-watch-references-v1'
HOLD_SCHEMA = 'frontier-omega-alpha/public-reference-holds-v1'
STREAMS = {
    'living-possibility-watch': 'Unseen Advantage Watch',
    'possible-now': 'Possible Now',
    'verified-invention-watch': 'Ω ALPHA — Verified Invention Watch',
    'action-alerts': 'AI Frontier Action Alerts',
    'living-atlas': 'Living Possibility Atlas',
    'opportunity-radar': 'AI Frontier Opportunity Radar',
}
REQUIRED = {'living-possibility-watch', 'possible-now'}
SOURCES = {
    'lean4': 'leanprover/lean4',
    'llama-cpp': 'ggml-org/llama.cpp',
    'vllm': 'vllm-project/vllm',
    'rocm': 'ROCm/rocm-systems',
    'ollama': 'ollama/ollama',
    'scipy': 'scipy/scipy',
}
ARXIV = re.compile(r'(\d{2}(?:0[1-9]|1[0-2])\.\d{4,5})v[1-9]\d{0,2}', re.ASCII)
NUMBER = r'(?:0|[1-9]\d{0,5})'
TAG = re.compile(
    rf'(?:v?|therock-){NUMBER}\.{NUMBER}\.{NUMBER}'
    r'(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?',
    re.ASCII,
)
SHA256 = re.compile(r'[0-9a-f]{64}', re.ASCII)
def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Ambiguous input keys')
        result[key] = value
    return result
def parse_holds(raw):
    if not 0 < len(raw) <= 16_384:
        raise ValueError('Invalid public release hold size')
    value = json.loads(raw, object_pairs_hook=unique_object)
    if (not isinstance(value, dict) or set(value) != {'schema', 'canonical_reference_sha256'}
            or value['schema'] != HOLD_SCHEMA):
        raise ValueError('Unexpected public release hold schema')
    hashes = value['canonical_reference_sha256']
    if (not isinstance(hashes, list) or len(hashes) > 128
            or not all(isinstance(item, str) and SHA256.fullmatch(item) for item in hashes)
            or len(hashes) != len(set(hashes))):
        raise ValueError('Invalid public release hold')
    return frozenset(hashes)
def parse_inbox(raw):
    if not 0 < len(raw) <= 4096:
        raise ValueError('Invalid inbox size')
    value = json.loads(raw, object_pairs_hook=unique_object)
    if (not isinstance(value, dict) or set(value) - {'schema', *STREAMS}
            or not REQUIRED.issubset(value) or value.get('schema') != SCHEMA):
        raise ValueError('Unexpected inbox schema')
    result = {}
    for stream in STREAMS:
        entries = value.get(stream, [])
        if not isinstance(entries, list) or len(entries) > 4:
            raise ValueError('Each monitor may select up to four current references')
        result[stream] = {}
        for item in entries:
            if (not isinstance(item, dict) or set(item) != {'source', 'ref', 'decision'}
                    or not all(isinstance(field, str) for field in item.values())
                    or item['decision'] not in ('test', 'watch')):
                raise ValueError('Unexpected public reference fields')
            source, ref = item['source'], item['ref']
            match = ARXIV.fullmatch(ref) if source == 'arxiv' else None
            if match:
                identity = f'arxiv:{match[1]}'
            elif source in SOURCES and len(ref) <= 64 and TAG.fullmatch(ref):
                identity = f'{source}:{ref}'
            else:
                raise ValueError('Unregistered source or invalid exact version')
            if identity in result[stream]:
                raise ValueError('Repeated reference in the same monitor')
            result[stream][identity] = item
    return result
# End of selected declarations.

def filtered(raw,holds,parser=parse_inbox):
    source=parser(raw);seen=set();streams={k:[] for k in NAMES};decisions={}
    for name in NAMES:
        for identity,item in source[name].items():
            if digest(identity.encode()) in holds or identity in seen:continue
            seen.add(identity)
            # Only exact-version arXiv identifiers are admitted to this paper reader.
            if item['source']!='arxiv':continue
            ref=item['ref']
            streams[name].append(ref)
            decisions[ref]=item['decision']
    return streams,decisions

def record(previous,sha,observed,raw,policy,hold_bytes,parser=None):
    require(commit(sha) and commit(policy),'immutable revision required')
    holds=(parser.parse_holds if parser else parse_holds)(hold_bytes)
    streams,decisions=filtered(raw,holds,parser.parse_inbox if parser else parse_inbox)
    require((streams,decisions)==filtered(raw,parse_holds(hold_bytes)),'parser disagreement')
    row=dict(sha=sha,observed=stamp(observed),previous=previous,source_sha256=digest(raw),blob=blob(raw),
             policy=policy,holds_sha256=digest(hold_bytes),parser_sha256=PARSER_HASH,streams=streams,decisions=decisions)
    row['digest']=digest(canonical(row))
    return row

def staged(folder):
    raw_parser=(folder/PARSER).read_bytes();require(digest(raw_parser)==PARSER_HASH,'parser revision changed')
    spec=spec_from_file_location('frontier_public_watch',folder/PARSER)
    watch=module_from_spec(spec);spec.loader.exec_module(watch)
    holds=(folder/HOLDS).read_bytes()
    require(digest(holds)==HOLDS_HASH,'release holds changed')
    versions=json.loads((folder/'versions.json').read_bytes(),object_pairs_hook=unique_object)
    chain=[]
    for v in sorted(versions,key=lambda x:x['observed']):
        require(set(v)=={'sha','observed','filename'} and re.fullmatch(r'snap[0-9]+\.json',v['filename']),'input map')
        raw=(folder/v['filename']).read_bytes()
        chain.append(record(chain[-1]['digest'] if chain else ZERO,v['sha'],v['observed'],raw,CANONICAL,holds,watch))
    return chain

HEAD='1ad98778e4d71273cca4326973a819b797deda6f92a8d7cbceead2e8fb3c8a47'
FIELDS=set('sha observed previous source_sha256 blob policy holds_sha256 parser_sha256 streams decisions digest'.split())

def validate(rows,head=HEAD,holds=frozenset()):
    require(type(rows) is list and rows,'no observations')
    prior=ZERO;date='';commits=set()
    for row in rows:
        require(type(row) is dict and set(row)==FIELDS,'unexpected record fields')
        require(row['previous']==prior and row['parser_sha256']==PARSER_HASH,'broken link or unknown parser')
        require(commit(row['sha']) and row['sha'] not in commits and commit(row['blob']) and commit(row['policy']),'bad commit or blob')
        require(all(type(row[k]) is str and SHA256.fullmatch(row[k]) for k in ['holds_sha256','source_sha256']),'invalid identity')
        require(date<=stamp(row['observed']),'time reversal')
        require(type(row['streams']) is dict and set(row['streams'])==set(NAMES),'unexpected stream')
        seen=set();refs=set()
        for stream in NAMES:
            names=row['streams'][stream]
            require(type(names) is list and len(names)<=4,'invalid set')
            for ref in names:
                match=ARXIV.fullmatch(ref) if type(ref) is str else None
                require(match,'version required')
                identity='arxiv:'+match[1]
                require(identity not in seen and digest(identity.encode()) not in holds,'duplicate or restricted reference')
                seen.add(identity);refs.add(ref)
        require(type(row['decisions']) is dict and set(row['decisions'])==refs and
                all(x in ('test','watch') for x in row['decisions'].values()),'unknown status')
        prior=digest(canonical({k:v for k,v in row.items() if k!='digest'}))
        require(prior==row['digest'],'invalid digest')
        date=row['observed'];commits.add(row['sha'])
    require(prior==head,'head not pinned')
    return prior

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def read_api(path):
    url='https://api.github.com/repos/'+REPO+'/'+path
    req=Request(url,headers={'User-Agent':'Millennium-Evidence-Reader/1','Accept':'application/vnd.github+json','Cache-Control':'no-cache'})
    with build_opener(NoRedirect()).open(req,timeout=18) as reply:
        require(reply.status==200 and reply.url==url,'unexpected response')
        payload=reply.read(4_194_305)
    require(len(payload)<=4_194_304,'response limit')
    return json.loads(payload,object_pairs_hook=unique_object)

def content(api,revision,path):
    require(commit(revision) and path in (INBOX,HOLDS,PARSER),'unregistered input')
    response=api(f'contents/{path}?ref={revision}')
    require(response['type']=='file' and response['path']==path and response['encoding']=='base64','invalid source response')
    raw=b64decode(''.join(response['content'].splitlines()),validate=True)
    require(type(response['size']) is int and len(raw)==response['size'] and blob(raw)==response['sha'],'blob mismatch')
    return raw

def branch(api,name):
    item=api('branches/'+name)
    require(item['name']==name and commit(item['commit']['sha']),'unexpected branch')
    return item['commit']['sha']

def sync(rows,requested,api=read_api,head=HEAD):
    # A single explicit read of already published records. No credential, job or callback.
    validate(rows,head)
    revision=branch(api,'frontier-watch-public')
    require(requested=='latest' or requested==revision,'requested head differs')
    policy=branch(api,'main')
    require(digest(content(api,policy,PARSER))==PARSER_HASH,'review changed parser before new intake')
    hold_bytes=content(api,policy,HOLDS)
    holds=parse_holds(hold_bytes)
    validate(rows,head,holds)
    # Walk the feed file's commit list back to the trusted predecessor, including unchanged selections.
    latest=rows[-1]['sha'];additions=[];page=1;seen=set()
    while latest not in seen:
        batch=api(f'commits?sha={revision}&path={INBOX}&per_page=30&page={page}')
        require(type(batch) is list and batch,'history not descended from reviewed commit')
        for obj in batch:
            sha=obj['sha']
            require(commit(sha) and sha not in seen,'ambiguous history')
            seen.add(sha)
            if sha==latest:break
            additions.append((sha,stamp(obj['commit']['committer']['date'])))
        page+=1
    candidate=list(rows)
    for sha,observed in reversed(additions):
        raw=content(api,sha,INBOX)
        candidate.append(record(candidate[-1]['digest'],sha,observed,raw,policy,hold_bytes))
    # Detect moved policy or changed file before allowing any export.
    require(branch(api,'main')==policy and branch(api,'frontier-watch-public')==revision,'source changed during read')
    require(blob(content(api,revision,INBOX))==candidate[-1]['blob'],'branch file differs')
    validate(candidate,candidate[-1]['digest'],holds)
    return candidate

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--history',type=Path,default=LOG)
    p.add_argument('--head',default=HEAD,help='independently obtained trusted digest')
    group=p.add_mutually_exclusive_group()
    group.add_argument('--staged',type=Path,help='cross-check local source snapshots under the pinned policy')
    group.add_argument('--sync',nargs='?',const='latest',metavar='SHA',help='one public intake, optionally pin the feed branch tip')
    p.add_argument('--out',type=Path,help='new candidate file only, required with --sync')
    args=p.parse_args()
    require(bool(args.out)==bool(args.sync),'specify --out only with --sync')
    rows=json.loads(args.history.read_bytes(),object_pairs_hook=unique_object)
    validate(rows,args.head)
    if args.staged:require(staged(args.staged)==rows,'staged source mismatch')
    n=len(rows)
    if args.sync:
        rows=sync(rows,args.sync,head=args.head)
        with args.out.open('x',encoding='utf8') as destination:
            destination.write(json.dumps(rows,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(dict(observations=len(rows),appended=len(rows)-n,digest=rows[-1]['digest'],
                          latest=rows[-1]['observed'],references={k:len(v) for k,v in rows[-1]['streams'].items()},
                          live_parameter_changes=0),sort_keys=True))

if __name__=='__main__':
    try:main()
    except Exception:sys.exit('REFUSED · verification, policy, source availability or output path failed')
