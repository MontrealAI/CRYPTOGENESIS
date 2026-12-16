"""Signer side of the private TEST spool. No network listener or custody export."""
import fcntl
import json
import os
from pathlib import Path
import stat
import time
import tempfile

from exercise import raw, sha, cid


class Exchange:
    def __init__(self, path, folder, write):
        self.path=path.resolve()
        self.folder=folder.resolve()
        self.write=write
        if self.path.is_relative_to(self.folder) or self.folder.is_relative_to(self.path):
            raise ValueError('Spool and signing state must be disjoint')
        self.out=self.path/'out'
        self.inbox=self.path/'in'/'offer'
        if not self.inbox.parent.is_dir() or not self.out.is_dir():
            raise ValueError('Missing spool')
        if self.out.is_symlink() or self.out.stat().st_mode & 0o022:
            raise ValueError('Only the publisher may write output')
        self.head=None
        self.pulse=None
        self.publisher=None

    def bind(self):
        # Lock a new generation only after the controller has checked quorum.
        # The generation isn't secret. A new lock must never revive the old feed.
        if self.publisher is not None:
            return self.generation
        owner=os.open(self.out/'owner',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
        try:
            fcntl.flock(owner,fcntl.LOCK_EX|fcntl.LOCK_NB)
            self.generation=os.urandom(16).hex()
            # Never lock the stale publisher inode, even for an instant.
            stamp=tempfile.NamedTemporaryFile(dir=self.out,delete=False)
            try:
                stamp.write(self.generation.encode())
                stamp.flush()
                os.fchmod(stamp.fileno(),0o640)
                fcntl.flock(stamp,fcntl.LOCK_EX|fcntl.LOCK_NB)
                os.replace(stamp.name,self.out/'publisher')
            except BaseException:
                stamp.close()
                Path(stamp.name).unlink(missing_ok=True)
                raise
        except BaseException:
            os.close(owner)
            raise
        self.publisher=stamp
        self.owner=owner
        return self.generation

    def emit(self, name, data):
        p=self.out/name
        self.write(p,data)
        p.chmod(0o640)

    def project(self, saved):
        root=saved['root']
        if root!=self.head:
            doc=saved['doc']
            public=json.loads((self.folder/'reader.json').read_bytes())
            if public['root']!=root or public['pins']!=saved['pins']:
                raise ValueError('Projection mismatch')
            for key,value in public['blocks'].items():
                buf=value.encode()
                if key!=cid(buf):
                    raise ValueError('Invalid object')
                path=self.out/key
                if self.head is None:
                    # A crash can leave the public copy damaged while replay
                    # still has the correct bytes. Do this once per cold boot.
                    try:
                        info=path.lstat()
                    except FileNotFoundError:
                        self.emit(key,buf)
                        continue
                    if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1:
                        raise ValueError('Unexpected projected proof file')
                    if (info.st_size!=len(buf) or stat.S_IMODE(info.st_mode)!=0o640
                            or path.read_bytes()!=buf):
                        self.emit(key,buf)
                elif not path.exists():
                    self.emit(key,buf)
            entries=[]
            for h,seal in enumerate(doc['seals'],1):
                tx=seal['native_block']['body']['transactions'][0]
                m=saved['manifest']
                prefix=dict(m,**{k:m[k][:h] for k in ('seals','receipts','checkpoints')})
                entries.append(dict(height=h,chain=doc['chain'],cid=cid(raw(prefix)),
                                    ids=[sha(raw(tx))],requests=[sha(raw(tx['body']))]))
            if entries[-1]['cid']!=root:
                raise ValueError('Incomplete history')
            self.emit('pins',raw(saved['pins']))
            self.entries=entries
            self.head=root

    def append(self, saved, proofs):
        """Install one verified extension, never the controller or signer state."""
        m=saved['manifest']
        parts=('seals','checkpoints','receipts')
        h=len(self.entries)+1
        if (self.head!=self.entries[-1]['cid'] or self.entries[-1]['height']!=h-1 or
                saved['doc']['chain']!=self.entries[-1]['chain'] or
                any(len(m[k])!=h for k in parts)):
            raise ValueError('Different projected history')
        previous=dict(m,**{k:m[k][:-1] for k in parts})
        root=saved['root']
        if cid(raw(previous))!=self.head or cid(raw(m))!=root:
            raise ValueError('Changed projected prefix')
        keys={root,*(m[k][-1] for k in parts)}
        if set(proofs)!=keys:
            raise ValueError('Unexpected proof objects')
        payload={key:proofs[key].encode() for key in keys}
        if any(cid(buf)!=key for key,buf in payload.items()):
            raise ValueError('Changed proof bytes')
        seal=json.loads(payload[m['seals'][-1]])
        tx,=seal['native_block']['body']['transactions']
        row=dict(chain=saved['doc']['chain'],height=h,cid=root,ids=[sha(raw(tx))],
                 requests=[sha(raw(tx['body']))])
        for key,buf in payload.items():
            path=self.out/key
            if path.is_symlink():
                raise ValueError('Unexpected object link')
            if path.exists():
                if not path.is_file() or path.stat().st_size!=len(buf) or path.read_bytes()!=buf:
                    raise ValueError('Conflicting published object')
            else:
                self.emit(key,buf)
        # The old feed remains immutable until the new closed boundary is durable.
        entries=self.entries+[row]
        pulse=dict(entries=entries,renewal=None,online=0,closed=True,
                   until=0,beat=int(time.time()*1000),pending=None)
        self.emit('certified',raw(pulse))
        self.entries,self.head,self.pulse=entries,root,pulse

    def certified(self, saved):
        # A new verified receipt must survive loss of the next heartbeat.
        # Do not grant write access until its own witness renewal and roster check.
        self.project(saved)
        self.pulse=dict(entries=self.entries,renewal=None,online=0,closed=True,
                        until=0,beat=int(time.time()*1000),pending=None)
        self.emit('certified',raw(self.pulse))

    def ready(self, saved, bundle):
        self.project(saved)
        renewed=raw(bundle)
        key=cid(renewed)
        if not (self.out/key).exists():
            self.emit(key,renewed)
        self.pulse=dict(entries=self.entries,renewal=key,online=3,closed=False,publisher=self.bind(),
                        until=bundle['statement']['valid_until']*1000,
                        beat=int(time.time()*1000),pending=None)
        self.emit('feed',raw(self.pulse))

    def close(self):
        try:
            if self.pulse:
                self.emit('feed',raw(dict(self.pulse,online=0,closed=True,pending=None)))
        finally:
            if self.publisher is not None:
                self.publisher.close()
                os.close(self.owner)
                self.publisher=None

    def take(self):
        if not self.inbox.exists():
            return False
        # Only the relay writes the input slot. Never follow it into signer files.
        fd=os.open(self.inbox,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,'rb') as f:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise ValueError('Expected regular input')
            data=f.read(128001)
        if (self.folder/'inbox').exists():
            raise ValueError('Unresolved prior intent')
        self.write(self.folder/'inbox',data)
        return True

    def respond(self, data):
        self.emit('response',data)
        if self.pulse and json.loads(data).get('status')=='pending':
            self.emit('feed',raw(dict(self.pulse,pending=json.loads(data)['tx'])))
