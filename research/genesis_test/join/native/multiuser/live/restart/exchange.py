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
                if not (self.out/key).exists():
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
