"""Local-only, opt-in replacement for the guest's TEST relay. No validator credentials."""
import argparse
import asyncio
from contextlib import AsyncExitStack
import json
import os
from pathlib import Path
import signal
import stat
import sys
import time

HERE = Path(__file__).resolve().parent
KIT = Path('/opt/join-test')
SPOOL = Path('/var/lib/join-room')
STATE = Path('/var/lib/join-preview')
APP = Path('/opt/join-preview')
if __name__ == '__main__':
    if not sys.flags.isolated or not sys.dont_write_bytecode or not __debug__ or os.geteuid()==0:
        raise SystemExit('Use the unprivileged relay account and /usr/bin/python3 -I -B')
    sys.path[:0] = [str(HERE), str(KIT/'lib')]

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from edge import Directory, ORIGINS, digest, entrance, linked_front, raw, require


def private_root(state):
    linked_front.directory(state)
    info=state.stat()
    require(info.st_uid==os.geteuid() and stat.S_IMODE(info.st_mode)==0o700, 'Private route directory required')


def sync_dir(path):
    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def create_file(path, contents):
    with path.open('xb') as f:
        f.write(contents)
        f.flush()
        os.fsync(f.fileno())


class LocalDirectory(Directory):
    """Renew on demand with the same trust root across relay process lifetimes."""
    def __init__(self, session, key, path):
        super().__init__(session,key)
        self.path=path
        saved=json.loads(linked_front.read(path/'floor',4096))
        require(saved['room']==self.room and type(saved['version']) is int and
                0<=saved['version']<2**53-1 and type(saved['issued']) is int, 'Route floor')
        self.version=saved['version']
        self.floor=saved['issued']
        self.failed=False

    def routes(self, now):
        require(not self.failed and now>=self.floor, 'Route clock or persistence failure')
        previous=self.version
        data=super().routes(now)
        if self.version!=previous:
            self.failed=True
            temp=self.path/'next'
            create_file(temp,raw(dict(room=self.room,version=self.version,issued=self.issued)))
            os.replace(temp,self.path/'floor')
            sync_dir(self.path)
            self.failed=False
        return data


def enroll(state, session, room, ceiling):
    private_root(state)
    require(type(ceiling) is int and 2<=ceiling<=32, 'Select a private block ceiling between 2 and 32')
    require(digest(raw(session))==room and session['purpose']=='continuous-test' and
            session['providers']==session['relays']==['https://localhost:8765'], 'Local TEST only')
    # Separate route identity created once on the intended guest. Fail closed on partial creation.
    root=state/'directory'
    root.mkdir(mode=0o700)
    d=Directory(session)
    create_file(root/'route',d.key.private_bytes_raw())
    create_file(root/'policy',raw(dict(room=room,ceiling=ceiling)))
    create_file(root/'floor',raw(dict(room=room,version=0,issued=0)))
    sync_dir(root)
    sync_dir(state)
    return digest(d.trust)


class Binding:
    def __init__(self, state, spool, pin):
        private_root(state)
        self.path=state/'directory'
        private_root(self.path)
        self.spool=spool
        self.pin=pin

    def open(self,session):
        spec=json.loads(linked_front.read(self.path/'policy',4096))
        self.ceiling=spec['ceiling']
        require(type(self.ceiling) is int and 2<=self.ceiling<=32, 'Invalid limit')
        key=Ed25519PrivateKey.from_private_bytes(linked_front.read(self.path/'route',32))
        d=LocalDirectory(session,key,self.path)
        require(d.room==spec['room'] and digest(d.trust)==self.pin, 'Wrong local route authority')
        d.routes(time.time_ns()//1000000)
        return d


async def serve(pin):
    event=asyncio.Event()
    for sig in (signal.SIGTERM,signal.SIGINT):
        asyncio.get_running_loop().add_signal_handler(sig,event.set)
    async with AsyncExitStack() as stack:
        binding=Binding(STATE,SPOOL,pin)
        await entrance(stack,KIT,APP/'fronts',APP/'candidate/web',STATE,installed=binding)
        await event.wait()


def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='mode',required=True)
    init=commands.add_parser('enroll-local')
    init.add_argument('room')
    init.add_argument('ceiling',type=int)
    commands.add_parser('serve-local').add_argument('pin')
    args=parser.parse_args()
    for name in ('site','origin'):
        require((SPOOL/name).read_text().strip()=='https://localhost:8765', 'Wrong local enrollment')
    if args.mode=='serve-local':
        asyncio.run(serve(args.pin))
        return
    live=KIT/'repo/research/genesis_test/join/native/multiuser/live'
    sys.path[:0]=[str(live),str(live/'continuous'),str(KIT/'repo')]
    import gateway
    feed=json.loads(linked_front.read(SPOOL/'out/feed'))
    require(feed['closed'] is True and feed['online']==0 and feed['pending'] is None
            and not os.listdir(SPOOL/'in') and len(feed['entries'])==1, 'Fresh sealed demo only')
    require((SPOOL/'room').read_text().strip()==args.room, 'Check the original room')
    pins=json.loads(linked_front.read(SPOOL/'out/pins',16384))
    session=json.loads(gateway.descriptor(pins,'https://localhost:8765'))
    print(enroll(STATE,session,args.room,args.ceiling))


if __name__=='__main__':
    main()
