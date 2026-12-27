"""Voter auto-start for an isolated ext4 guest. No live inputs or network."""
from pathlib import Path
import os
import select
import sys
import time
import traceback
sys.path.insert(0,"/lab")

def main():
    os.umask(0o077)
    for _ in range(200):
        ports = {p.read_text().strip():Path('/dev')/p.parent.name
                 for p in Path('/sys/class/virtio-ports').glob('*/name')}
        if set(ports)=={'control','requests'} and all(p.exists() for p in ports.values()):
            break
        time.sleep(.05)
    assert set(ports)=={'control','requests'}
    assert set(x.name for x in Path('/sys/class/net').iterdir())=={'lo'}
    assert any(line.startswith('/dev/vda /votes ext4 rw,') for line in Path('/proc/mounts').read_text().splitlines())
    ctl=open(ports['control'],'r+b',buffering=0)
    lane=open(ports['requests'],'r+b',buffering=0)
    os.setgroups([])
    os.setgid(65534)
    os.setuid(65534)
    assert os.geteuid()!=0 and not sys.flags.optimize
    import custody as c
    import quorum as q
    disk=Path('/votes')
    directory=disk/'voter'
    first=not directory.exists()
    q.transfer(ctl,dict(first=first,boot=Path('/proc/sys/kernel/random/boot_id').read_text().strip()))
    assert select.select([ctl],[],[],120)[0]
    params=q.transfer(ctl)
    assert ('origin' in params)==first
    keys=c.wallet.validate_wallet(params['signing'],c.crypto.OpenSSLCrypto())
    seat=q.Seat(params['seat'],directory,bytes.fromhex(params['fixture']),params['scope'],keys,tuple(params['roster']))
    assert seat.roster[seat.number]=={a:k.public_key for a,k in keys.items()}
    if first:
        image=params['origin']
        directory.mkdir(mode=0o700)
        q.save(directory,seat,dict(image=image,claim=None,ancestors=[]),first=True)
        c.wallet.sync_directory(disk)
    class Ready:
        def set(self):
            state=q.load(directory,seat)
            stop=directory/'STOP'
            stopped=stop.exists()
            if stopped:
                assert c.read(stop)==dict(scope=seat.scope)
            q.transfer(ctl,dict(number=seat.number,position=len(state['ancestors']),
                                head=q.head(state['image']),held=state['claim'] is not None,stopped=stopped))
    q.serve(seat,[(lane,lane)],Ready())
    raise AssertionError("request pipe closed")

if __name__=="__main__":
    try:
        main()
    except BaseException as ex:
        print("LAB_FAULT",type(ex).__name__,[(Path(x.filename).name,x.lineno) for x in traceback.extract_tb(ex.__traceback__)])
        raise SystemExit(1)
