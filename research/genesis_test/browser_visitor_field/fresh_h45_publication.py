"""One run over a dedicated, already authenticated controller conduit.
The guest writer runs separately from the read-only browser service.
No listener, remote paths, shell commands or signing material in frames.
"""
import os,re,time,fcntl
from base64 import b32encode
from hashlib import sha256
from fresh_h45_link import need,fingerprint
from fresh_h45_relay import encode,parse


def pin(x):
    return type(x) is str and re.fullmatch('[0-9a-f]{64}',x)


def index(raw,snapshot):
    need(len(raw)<=131072 and fingerprint(raw)==snapshot)
    names={}
    for line in raw.decode('ascii').splitlines():
        h,name=line.split('  ')
        need(pin(h) and name not in names and
             re.fullmatch(r'(feed\.json|pins\.json|objects/b[a-z2-7]{58})',name))
        names[name]=h
    need({'pins.json','feed.json'}<names.keys() and len(names)<=128)
    return names


def validate(meta,manifest,data,now):
    files=index(manifest,meta['snapshot'])
    need(set(files)==set(data))
    for name,h in files.items():
        raw=data[name]
        need(0<len(raw)<=1048576 and fingerprint(raw)==h)
        if name.startswith('objects/'):
            cid=b32encode(bytes.fromhex('01551220')+sha256(raw).digest()).decode().lower().rstrip('=')
            need(name=='objects/b'+cid)
    p=parse(data['pins.json'])
    entry,=parse(data['feed.json'])['entries']
    need(p['fresh'] is True and p['witnessIssuedAt']<=now<min(p['witnessValidUntil'],meta['stop'])
         and p['readerPins']==meta['readerPins'] and p['walletFloor']==meta['walletFloor']
         and p['walletFloor']['height']==3 and p['readerPins']['height']==1
         and p['height']==p['latest']['height']==entry['height']==meta['height']
         and entry['tip']==p['latest']['tip']==meta['tip']
         and entry['chain']==p['readerPins']['chain']==p['latest']['chain']
         and 'objects/'+entry['cid'] in files)
    if meta['height']==3:
        need(p['latest']==p['walletFloor'] and meta['id'] is None and meta['tx'] is None)
    else:
        need(pin(meta['id']) and pin(meta['tx']) and meta['tx'] in entry['ids']
             and (meta['height']==4 or meta['tx']==meta['id']))


def read(path,limit):
    need(path.resolve(strict=True)==path and path.is_file() and path.stat().st_nlink==1
         and 0<path.stat().st_size<=limit)
    return path.read_bytes()


def write(path,raw,mode=0o444):
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fchmod(f.fileno(),mode)
        os.fsync(f.fileno())


def protected(path):
    need(path.stat().st_uid==0 and not path.stat().st_mode&0o022)


def install(root,m,manifest,data,clock=time.time):
    """Root-only proof directory. Status directory is private to the edge."""
    proofs=root/'proofs'
    snaps=proofs/'snapshots'
    status=root/'mailbox'/'status'
    for path in (root,proofs,snaps,status):
        need(path.resolve(strict=True)==path and path.is_dir())
    for path in (root,proofs,snaps):
        protected(path)
    need(root.name==m['run'] and pin(m['run']) and pin(m['snapshot'])
         and m['height'] in (3,4,5))
    validate(m,manifest,data,clock())
    with (proofs/'.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        current=proofs/'current.json'
        if m['height']==3:
            need(m['previous'] is None and not current.exists())
        else:
            prev=m['previous']
            need(pin(prev) and parse(read(current,1024))==dict(snapshot=prev))
            old=snaps/prev
            hashes=index(read(old/'SHA256SUMS',131072),prev)
            raw=read(old/'pins.json',1048576)
            need(fingerprint(raw)==hashes['pins.json'])
            p=parse(raw)
            need(p['height']+1==m['height'] and p['walletFloor']==m['walletFloor']
                 and p['readerPins']==m['readerPins'] and p['latest']['tip']==m['parent'])
        target=snaps/m['snapshot']
        target.mkdir()
        (target/'objects').mkdir()
        for folder in (target,target/'objects'): folder.chmod(0o755)
        for name,value in data.items(): write(target/name,value)
        write(target/'SHA256SUMS',manifest)
        validate(m,read(target/'SHA256SUMS',131072),
                 {n:read(target/n,1048576) for n in data},clock())
        pending=proofs/('.next-'+m['snapshot'])
        pointer=encode(dict(snapshot=m['snapshot']))
        write(pending,pointer)
        need(clock()<min(m['stop'],parse(data['pins.json'])['witnessValidUntil']))
        os.replace(pending,current)
        need(read(current,1024)==pointer)
        if m['height']>3:
            # Open the service-owned directory without following links.
            fd=os.open(status,os.O_DIRECTORY|os.O_NOFOLLOW)
            try:
                name=m['id']+'.json'
                body=encode(dict(id=m['id'],status='Finalized'))
                tmp=proofs/('.status-'+m['snapshot'])
                write(tmp,body)
                need(clock()<min(m['stop'],parse(data['pins.json'])['witnessValidUntil']))
                os.link(tmp,name,dst_dir_fd=fd,follow_symlinks=False)
                tmp.unlink()
                st=os.stat(name,dir_fd=fd,follow_symlinks=False)
                need(st.st_uid==os.geteuid() and st.st_nlink==1 and st.st_size==len(body))
                with os.fdopen(os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd),'rb') as f:
                    need(os.fstat(f.fileno()).st_ino==st.st_ino and f.read(2048)==body)
            finally:
                os.close(fd)


def restore_request(box, raw):
    # Only the authenticated controller conduit can supply this frame.
    # The service account owns the mailbox. Never truncate a browser submission.
    import stat
    need(0 < len(raw) <= 131072 and box.resolve(strict=True)==box)
    doc=parse(raw[:-1] if raw.endswith(b'\n') else raw)
    need(set(doc)=={'body','proof','id'})
    expected=doc.pop('id')
    need(pin(expected) and fingerprint(encode(doc))==expected)
    d=os.open(box,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        st=os.fstat(d)
        need(st.st_uid!=0 and stat.S_IMODE(st.st_mode)==0o700 and
             set(os.listdir(d))=={'status'})
        fd=os.open('grant-request.json',os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=d)
        with os.fdopen(fd,'wb') as f:
            need(f.write(raw)==len(raw))
            f.flush()
            os.fchown(f.fileno(),st.st_uid,st.st_gid)
            os.fsync(f.fileno())
        os.fsync(d)
    finally:
        os.close(d)


def receive(stream,root):
    try:
        for height in (3,4,5):
            raw=stream.read(16384)
            m=parse(raw)
            need(m['run']==root.name and m['height']==height and m['stop']==stream.window.stop)
            manifest=stream.read(131072)
            data={n:stream.read(1048576) for n in index(manifest,m['snapshot'])}
            stream.window.left()
            install(root,m,manifest,data)
            token=fingerprint(raw).encode()
            stream.write(token)
            if height<5:
                ack=stream.read(65)
                if height==3 and ack==b'R'+token:
                    saved=stream.read(131072)
                    stream.window.left()
                    restore_request(root/'mailbox',saved)
                else:
                    need(ack==token)
                name='grant-request.json' if height==3 else 'payment.wire.json'
                stream.write(mail(root/'mailbox',name,stream.window))
    finally:
        stream.close()


class Publisher:
    def __init__(self,stream,run,output):
        self.stream,self.run,self.output=stream,run,output
        self.height,self.previous=3,None

    def push(self,info,ident,receipt,stop):
        from fresh_h45_provider import H3,SEATS
        height,self.height=self.height,None
        need(height in (3,4,5) and height==info['height'] and info['activation'] is False
             and stop==self.stream.window.stop and pin(self.run))
        if height==3:
            need(receipt is None and ident is None)
        else:
            need(receipt['height']==height and receipt['persisted']==list(SEATS)
                 and receipt['native']>=3 and receipt['witnesses']>=2
                 and receipt['supply']==sum(receipt['balances'].values())==10000)
        m=dict(run=self.run,height=height,stop=stop,previous=self.previous,
               snapshot=info['snapshot'],readerPins=info['readerPins'],walletFloor=info['walletFloor'],
               tip=H3 if height==3 else receipt['tip'],parent=None if height==3 else receipt['parent_tip'],
               id=ident,tx=None if height==3 else receipt['id'])
        path=self.output/('proof-'+str(height))
        manifest=read(path/'SHA256SUMS',131072)
        data={n:read(path/n,1048576) for n in index(manifest,m['snapshot'])}
        validate(m,manifest,data,time.time())
        raw=encode(m)
        self.stream.write(raw)
        self.stream.write(manifest)
        for value in data.values(): self.stream.write(value)
        need(self.stream.read(64)==fingerprint(raw).encode())
        self.token=fingerprint(raw).encode()
        self.previous,self.height=m['snapshot'],height+1
        return True


def mail(directory,name,window):
    import stat
    need(directory.resolve(strict=True)==directory and name in ('grant-request.json','payment.wire.json'))
    d=os.open(directory,os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        while True:
            window.left()
            try:
                fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=d)
            except FileNotFoundError:
                time.sleep(min(.2,window.left()))
                continue
            with os.fdopen(fd,'rb') as f:
                st=os.fstat(fd)
                need(stat.S_ISREG(st.st_mode) and st.st_uid==os.fstat(d).st_uid
                     and st.st_nlink==1 and 0<st.st_size<=131072)
                raw=f.read(131073)
                need(len(raw)==st.st_size and os.fstat(fd).st_mtime_ns==st.st_mtime_ns)
                return raw
    finally:
        os.close(d)


class SettlementEdge:
    """Pass as commission(edge=...). Host supplies pinned deploy and HTTPS readback."""
    def __init__(self,page,plan,publisher,deploy,verify_https,shutdown):
        need(page.stop==plan['stop']['at']==publisher.stream.window.stop
             and publisher.run==plan['run'] and fingerprint(page.raw)==plan['gateway_build'])
        self.page,self.plan,self.pub=page,plan,publisher
        self.deploy,self.verify,self.shutdown=deploy,verify_https,shutdown
        self.initial_assets=page.initial_assets
        self.phase='closed'

    def prepare_closed(self,info,stop):
        from fresh_h45_settlement_page import assets
        need(self.phase=='closed' and stop==self.page.stop)
        self.phase='hold'
        actual,expected=self.page.renewed(info,self.plan)
        self.build=fingerprint(actual)
        need(self.deploy(actual,assets(self.page.output/'renewed',actual),stop)==self.build)
        need(self.pub.push(info,None,None,stop))
        self.phase='ready'
        return actual,expected

    def open_once(self,tip,stop):
        from fresh_h45_provider import H3
        need(self.phase=='ready' and tip==H3 and stop==self.page.stop)
        self.phase='hold'
        need(self.verify(self.build,self.pub.previous,stop) is True)
        self.phase='grant-request.json'
        return True

    def read_once(self,name,stop):
        need(self.phase==name and name in ('grant-request.json','payment.wire.json')
             and stop==self.page.stop)
        self.phase='hold'
        saved=getattr(self,'reserved_raw',None) if name=='grant-request.json' else None
        if saved is None:
            self.pub.stream.write(self.pub.token)
        else:
            self.pub.stream.write(b'R'+self.pub.token)
            self.pub.stream.write(saved)
        raw=self.pub.stream.read(131072)
        need(saved is None or raw==saved)
        self.phase=4 if name=='grant-request.json' else 5
        return raw

    def promote(self,info,ident,receipt,stop):
        need(self.phase==info['height'] and self.phase in (4,5) and stop==self.page.stop)
        self.phase='hold'
        need(self.pub.push(info,ident,receipt,stop))
        need(self.verify(self.build,self.pub.previous,stop) is True)
        self.phase='payment.wire.json' if info['height']==4 else 'complete'
        return True

    def close(self):
        self.phase='hold'
        try:
            self.pub.stream.close()
        finally:
            self.shutdown()
