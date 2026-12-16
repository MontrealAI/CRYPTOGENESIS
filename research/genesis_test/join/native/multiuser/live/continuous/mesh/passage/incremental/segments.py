"""Portable, incremental backup of a verified TEST follower. No network or signing API."""
import argparse
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

PARTS = ('checkpoints', 'receipts', 'seals')
LIMIT = 1 << 20
GROUP = 32
RAW = re.compile('bafkrei[a-z2-7]{52}')
HASH = re.compile('[0-9a-f]{64}')
DUAL = re.compile('[0-9a-f]{96}:[0-9a-f]{96}')
FORMAT = 'sovereign-test-ipfs-backup-1'


def need(ok):
    if not ok:
        raise ValueError('Invalid or incomplete TEST backup')


def raw(x):
    return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()


def cid(b):
    return 'b'+base64.b32encode(bytes([1,85,18,32])+sha256(b).digest()).decode().lower().rstrip('=')


def read(path,limit=LIMIT):
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as f:
        st=os.fstat(f.fileno())
        need(stat.S_ISREG(st.st_mode) and 0<st.st_size<=limit)
        b=f.read(limit+1)
        need(len(b)==st.st_size)
        return b


def target(t):
    need(set(t)=={'schema','height','tip','chain','first','root'} and
         t['schema']=='node-native-target-1' and type(t['height']) is int and 0<t['height']<2**53 and
         RAW.fullmatch(t['root']) and RAW.fullmatch(t['first']) and
         DUAL.fullmatch(t['chain']) and DUAL.fullmatch(t['tip']))
    return t


def verify_link(blob,h,profile=None):
    v=json.loads(blob)
    need(len(blob)<=4096 and raw(v)==blob and set(v)=={'schema','height','profile','previous',*PARTS}
         and v['schema']=='node-native-chunk-1' and type(v['height']) is int and v['height']==h
         and (v['previous'] is None if h==1 else RAW.fullmatch(v['previous']))
         and all(RAW.fullmatch(v[k]) for k in (*PARTS,'profile'))
         and (profile is None or profile==v['profile']))
    return v


def put(path,data):
    if path.exists():
        need(read(path,len(data))==data)
        return
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
            os.link(tmp,path)
        finally:
            tmp.unlink(missing_ok=True)


def flush(directory):
    fd=os.open(directory,os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def inspect_segment(path,digest):
    need(HASH.fullmatch(digest))
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as f:
        statinfo=os.fstat(f.fileno())
        need(stat.S_ISREG(statinfo.st_mode) and 0<statinfo.st_size<=(GROUP*4+4)*LIMIT)
        checksum=sha256()
        while data:=f.read(262144):
            checksum.update(data)
        need(checksum.hexdigest()==digest)
        f.seek(0)
        with ZipFile(f) as z:
            names=z.namelist()
            need(1<len(names)<=GROUP*4+3 and len(names)==len(set(names)) and names[0]=='range.json')
            need(all(RAW.fullmatch(k) for k in names[1:]))
            need(all(0<i.file_size<=LIMIT and i.compress_type==ZIP_DEFLATED for i in z.infolist()))
            need(z.getinfo('range.json').file_size<=4096)
            v=json.loads(z.read('range.json'))
            need(set(v)=={'schema','target','previous','from','profile'} and v['schema']==FORMAT
                 and RAW.fullmatch(v['profile']))
            t=target(v['target'])
            need(type(v['from']) is int and 1<=v['from']<=t['height']<v['from']+GROUP)
            if v['from']==1:
                need(v['previous'] is None)
            else:
                need(HASH.fullmatch(v['previous']))
            return v,statinfo.st_size


def ranges(source,t,old):
    last=old['target']['height'] if old else 0
    if old:
        need(t['first']==old['target']['first'] and t['chain']==old['target']['chain'] and
             t['height']>=last and (t['height']!=last or t==old['target']))
    with tempfile.TemporaryFile() as index:
        key=t['root']
        profile=old['profile'] if old else None
        for h in range(t['height'],last,-1):
            b=read(source/key,4096)
            need(cid(b)==key)
            row=verify_link(b,h,profile)
            profile=row['profile']
            index.write(key.encode())
            key=row['previous']
        need(key==(old['target']['root'] if old else None))
        for start in range(last+1,t['height']+1,GROUP):
            end=min(start+GROUP-1,t['height'])
            index.seek((t['height']-end)*59)
            keys=[index.read(59).decode() for _ in range(end-start+1)]
            yield start,end,profile,keys


def objects(keys,end,profile,fetch,first,chain):
    used=set()
    def get(key):
        need(RAW.fullmatch(key))
        b=fetch(key,key not in used)
        need(0<len(b)<=LIMIT and cid(b)==key)
        used.add(key)
        return b
    key=keys[0]
    tip=None
    for h,expected in zip(range(end,end-len(keys),-1),keys,strict=True):
        need(expected==key)
        row=verify_link(get(key),h,profile)
        for part in PARTS:
            b=get(row[part])
            if part=='checkpoints':
                s=json.loads(b)['statement']
                need(s['chain_id']==chain and s['height']==h)
                if h==end:
                    tip=s['block_id']
        if h==1:
            m=dict(schema='join-native-history-1',profile=profile,**{k:[row[k]] for k in PARTS})
            need(get(first)==raw(m) and json.loads(get(profile))['chain']==chain)
        key=row['previous']
    return tip,key,used


def pack(source,folder,t,previous=None,*,files,capacity):
    """Caller must retain the prior segment hash independently. Never rewrite a segment."""
    target(t)
    need(files>0 and capacity>0)
    # Local final-payload allowance only. Count earlier segments, including partial batches.
    for item in folder.iterdir():
        need(item.is_file() and not item.is_symlink() and item.suffix=='.zip' and HASH.fullmatch(item.stem))
        files-=1
        capacity-=item.stat().st_size
    need(files>=0 and capacity>=0)
    old=None
    if previous is not None:
        need(HASH.fullmatch(previous))
        old,_=inspect_segment(folder/(previous+'.zip'),previous)
    count=written=0
    for start,end,profile,keys in ranges(source,t,old):
        cp=json.loads(read(source/keys[0],4096))['checkpoints']
        need(RAW.fullmatch(cp))
        tip=json.loads(read(source/cp))['statement']['block_id']
        edge=target(dict(t,height=end,root=keys[0],tip=tip))
        need(end<t['height'] or edge==t)
        record={'schema':FORMAT,'target':edge,'profile':profile,'from':start,'previous':previous}
        with tempfile.NamedTemporaryFile(dir=folder) as tmp:
            with ZipFile(tmp,'w') as z:
                def add(name,data):
                    info=ZipInfo(name)
                    info.external_attr=0o600<<16
                    z.writestr(info,data,compress_type=ZIP_DEFLATED,compresslevel=1)
                add('range.json',raw(record))
                def fetch(k,new):
                    b=read(source/k)
                    if new:
                        add(k,b)
                    return b
                actual,prior,_=objects(keys,end,profile,fetch,t['first'],t['chain'])
                need(actual==tip and prior==(old['target']['root'] if old else None))
            tmp.flush()
            os.fsync(tmp.fileno())
            size=tmp.tell()
            tmp.seek(0)
            digest=sha256()
            while chunk:=tmp.read(262144):
                digest.update(chunk)
            previous=digest.hexdigest()
            path=folder/(previous+'.zip')
            if path.exists():
                inspect_segment(path,previous)
            else:
                need(files>0 and capacity>=size)
                os.link(tmp.name,path)
                files-=1
                capacity-=size
                flush(folder)
                count+=1
                written+=size
            old=record
    return dict(head=previous,created=count,bytes=written,height=t['height'])


def restore(folder,dest,t,head):
    """Validate from an independent head down to the first CID. Never import a marker."""
    expected=t['height']
    key=t['root']
    parts=0
    reused=0
    count=0
    profile=None
    while head is not None:
        need(HASH.fullmatch(head))
        path=folder/(head+'.zip')
        meta,_=inspect_segment(path,head)
        edge=meta['target']
        need(edge==dict(t,height=expected,root=key,tip=edge['tip']) and
             (expected!=t['height'] or edge==t) and (not profile or profile==meta['profile']))
        profile=meta['profile']
        with ZipFile(path) as z:
            keys=[]
            for h in range(expected,meta['from']-1,-1):
                keys.append(key)
                key=verify_link(z.read(key),h,profile)['previous']
            def fetch(k,new):
                nonlocal reused,count
                b=z.read(k)
                need(cid(b)==k)
                if new:
                    reused+=int((dest/k).exists())
                    put(dest/k,b)
                    count+=1
                return b
            actual,parent,seen=objects(keys,expected,profile,fetch,t['first'],t['chain'])
            need(parent==key and actual==edge['tip'] and set(z.namelist())==seen|{'range.json'})
        parts+=1
        head=meta['previous']
        expected=meta['from']-1
    need(expected==0 and key is None)
    flush(dest)
    return dict(height=t['height'],segments=parts,objects=count,reused=reused,verified_balance=None,writes=False)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=('pack','restore'))
    p.add_argument('source',type=Path)
    p.add_argument('dest',type=Path)
    p.add_argument('target',type=Path)
    p.add_argument('sha256')
    p.add_argument('--head')
    p.add_argument('--files',type=int)
    p.add_argument('--bytes',type=int)
    a=p.parse_args()
    for d in (a.source,a.dest):
        need(d.is_dir() and d.resolve()==d)
    need(not a.source.is_relative_to(a.dest) and not a.dest.is_relative_to(a.source))
    need(a.dest.stat().st_uid==os.getuid() and not a.dest.stat().st_mode&0o077)
    b=read(a.target,4096)
    need(sha256(b).hexdigest()==a.sha256)
    t=target(json.loads(b))
    if a.action=='restore':
        need(a.head and all(RAW.fullmatch(f.name) and not f.is_symlink() and f.is_file() for f in a.dest.iterdir()))
        result=restore(a.source,a.dest,t,a.head)
    else:
        need(a.files and a.bytes)
        result=pack(a.source,a.dest,t,a.head,files=a.files,capacity=a.bytes)
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':
    os.umask(0o077)
    main()
