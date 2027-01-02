"""Additive keyless TEST cold recovery over explicit loopback/local archive routes.
No wallet, no signing, no public listener or authority. An external exact status
SHA is mandatory: archive validity alone cannot prove freshness after total loss.
"""
import argparse, hashlib, io, json, os, re, stat, sys, urllib.parse, urllib.request, urllib.error, zipfile
from pathlib import Path
class Refuse(ValueError): pass
def need(ok,msg):
    if not ok:raise Refuse(msg)
def sha(raw):return hashlib.sha256(raw).hexdigest()
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**kw):return None
def fetch(src,max_bytes):
    parsed=urllib.parse.urlsplit(src)
    if parsed.scheme=='file':
        need(parsed.netloc=='' and not parsed.query and not parsed.fragment,'local file only')
        p=Path(urllib.request.url2pathname(parsed.path));need(p.is_absolute(),'absolute file path')
        fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        try:
            meta=os.fstat(fd);need(stat.S_ISREG(meta.st_mode) and meta.st_size<=max_bytes,'regular bounded source')
            with os.fdopen(fd,'rb',closefd=False) as f:raw=f.read(max_bytes+1)
        finally:os.close(fd)
    else:
        need(parsed.scheme=='http' and parsed.hostname=='127.0.0.1' and parsed.port is not None
             and parsed.username is None and parsed.password is None and not parsed.fragment and not parsed.query,'isolated loopback source only')
        op=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
        with op.open(src,timeout=3) as f:
            need(f.status==200 and f.headers.get('Content-Encoding') in (None,'identity'),'unexpected response')
            raw=f.read(max_bytes+1)
    need(0<len(raw)<=max_bytes,'source length')
    return raw
def select_status(sources,pin_sha,events):
    need(re.fullmatch(r'[0-9a-f]{64}',pin_sha),'independent status SHA required')
    for i,src in enumerate(sources):
        try:
            raw=fetch(src,8192)
            need(sha(raw)==pin_sha,'wrong or stale status SHA')
            p=json.loads(raw);need(set(p)=={'origin','tip','root','height'} and type(p['height']) is int and p['height']>0,'status schema')
            need(all(re.fullmatch(r'[0-9a-f]{96}:[0-9a-f]{96}',p[k]) for k in ('origin','tip','root')),'status commitment format')
            events.append(dict(stage='status',source=i,result='verified'));return p
        except (OSError,ValueError,TypeError,KeyError,urllib.error.URLError) as exc:
            events.append(dict(stage='status',source=i,result='refused',reason=type(exc).__name__))
    raise Refuse('no independently pinned status available')
def read_archive(raw,pin,max_uncompressed,loads):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        expected={'genesis.json',*[f'{i:03}.json' for i in range(1,pin['height']+1)]}
        info=z.infolist(); actual=[i.filename for i in info]
        need(len(actual)==len(expected) and set(actual)==expected,'pruned/extra/duplicate history')
        need(sum(i.file_size for i in info)<=max_uncompressed and all(not i.is_dir() and not stat.S_ISLNK(i.external_attr>>16) and not i.flag_bits&1 for i in info),'archive bounds/type')
        need(z.testzip() is None,'archive CRC')
        return loads(z.read('genesis.json')),[loads(z.read(f'{i:03}.json')) for i in range(1,pin['height']+1)]
def recover(a):
    # Existing installed NODE/WALLET code performs all actual signature, rule,
    # record and state verification. This module cannot produce signatures.
    from necessity.journal import Journal, Ledger, loads, replay, pin, wallet_sdk
    events=[]
    try:
        expected=select_status(a.status,a.status_sha,events)
        valid=None
        for i,src in enumerate(a.archive):
            try:
                raw=fetch(src,a.max_archive_bytes)
                g,records=read_archive(raw,expected,a.max_uncompressed_bytes,loads)
                verified=replay(g,records,expected)
                receipt=wallet_sdk.certify(records,a.receipt)
                need(receipt is not None and receipt['chain_id']==expected['origin'] and receipt['state']=='verified','historical receipt absent')
                events.append(dict(stage='archive',source=i,result='verified',sha256=sha(raw)))
                valid=g,records,receipt;break
            except (OSError,ValueError,TypeError,KeyError,IndexError,zipfile.BadZipFile,urllib.error.URLError) as exc:
                events.append(dict(stage='archive',source=i,result='refused',reason=type(exc).__name__))
        need(valid is not None,'no valid complete archive available')
        g,records,receipt=valid
        state=Path(a.state)
        # Exclusive, never modify an existing state or historical input.
        state.mkdir(mode=0o700)
        j=Journal(state,g,'replica',Ledger(g).crypto,create=True)
        try:
            for b in records:need(j.commit(b)=='advanced','journal append')
            need(pin(j.l)==expected and j.receipt(a.receipt)==receipt,'journal head or receipt')
            floor=j.floor()
        finally:j.db.close();j.lock.close()
        # Reopen current actual installed journal using separate retained floor.
        j=Journal(state,g,'replica',Ledger(g).crypto,minimum=floor)
        try:
            need(pin(j.l)==expected and j.receipt(a.receipt)==receipt,'cold reopen head or receipt')
        finally:j.db.close();j.lock.close()
        return dict(status='VERIFIED_HISTORICAL_TEST',pin=expected,receipt=receipt,floor=floor,events=events,signing=False,live_service=False)
    except (Refuse,OSError,ValueError,TypeError,KeyError,IndexError) as exc:
        return dict(status='HOLD',reason=type(exc).__name__,events=events,signing=False,live_service=False)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--runtime',required=True)
    p.add_argument('--status',action='append',required=True);p.add_argument('--status-sha',required=True)
    p.add_argument('--archive',action='append',required=True);p.add_argument('--receipt',required=True);p.add_argument('--state',required=True)
    p.add_argument('--max-archive-bytes',type=int,required=True);p.add_argument('--max-uncompressed-bytes',type=int,required=True)
    a=p.parse_args();os.umask(0o077)
    sys.path.insert(0,str(Path(a.runtime).resolve(strict=True)))
    need(a.max_archive_bytes>0 and a.max_uncompressed_bytes>0,'explicit resource budgets')
    out=recover(a);print(json.dumps(out,sort_keys=True));return int(out['status']!='VERIFIED_HISTORICAL_TEST')
if __name__=='__main__':raise SystemExit(main())
