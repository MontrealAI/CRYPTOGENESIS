"""Stopped #215 private TEST relay only. Check by default. No service or signer operations."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import stat
import sys

HERE=Path(__file__).resolve().parent
if __name__=='__main__':
    sys.path.insert(0,'/opt/join-test/lib')
sys.path.insert(0,str(HERE.parent/'single_host'))
from edge import linked_front, raw, require, admission
from private_service import private_root, create_file, sync_dir


def extend(state,spool,room,root,old,new,*,apply=False):
    require(re.fullmatch('[0-9a-f]{64}',room) and linked_front.CID.fullmatch(root),'Room and sealed root')
    require(type(old) is int and type(new) is int and 2<=old<new<=32,'Installed range')
    private_root(state)
    directory=state/'directory'
    private_root(directory)
    linked_front.directory(spool)
    out=linked_front.directory(spool/'out')
    linked_front.directory(spool/'in')
    fd=admission.exclusive(spool)
    try:
        def check():
            require(stat.S_ISREG((spool/'PAUSE').lstat().st_mode) and not os.listdir(fd),'Pause and drain')
            require(linked_front.read(spool/'room',128).decode().strip()==room,'Enrollment')
            require(linked_front.read(directory/'policy',4096)==raw(dict(room=room,ceiling=old)),'Prior policy')
            feed=json.loads(linked_front.read(out/'feed'))
            rows=feed['entries']
            require(feed['closed'] is True and feed['online']==0 and feed['pending'] is None,'Not sealed')
            pins=json.loads(linked_front.read(out/'pins',16384))
            require(1<=len(rows)<=old and rows[-1]['cid']==root and rows[0]['cid']==pins['cid']
                    and all(r['height']==i and r['chain']==pins['chain'] for i,r in enumerate(rows,1)),
                    'Unexpected history or tip')
            require(linked_front.cid(linked_front.read(out/root))==root,'Missing certified root')
            if os.path.lexists(out/'certified'):
                other=json.loads(linked_front.read(out/'certified'))['entries']
                require(other==rows[:len(other)],'Inconsistent projection')
            return rows

        rows=check()
        with (out/'publisher').open('rb') as publisher:
            fcntl.flock(publisher,fcntl.LOCK_SH|fcntl.LOCK_NB)
            if apply:
                current=directory/'policy'
                save=directory/('policy.before-'+str(old)+'-'+str(new))
                temp=directory/'policy.next'
                os.link(current,save,follow_symlinks=False)
                sync_dir(directory)
                create_file(temp,raw(dict(room=room,ceiling=new)))
                require(check()==rows,'Boundary moved')
                os.replace(temp,current)
                sync_dir(directory)
                require(linked_front.read(current,4096)==raw(dict(room=room,ceiling=new)),'Readback')
            return dict(applied=apply,height=len(rows),prior=old,proposed=new,paused=True)
    finally:
        os.close(fd)


if __name__=='__main__':
    require(sys.flags.isolated and sys.dont_write_bytecode and __debug__ and os.geteuid()!=0,
            'Run unprivileged with -I -B')
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('room')
    parser.add_argument('verified_sealed_root')
    parser.add_argument('old',type=int)
    parser.add_argument('new',type=int)
    parser.add_argument('--apply-stopped-policy',action='store_true')
    args=parser.parse_args()
    print(json.dumps(extend(Path('/var/lib/join-preview'),Path('/var/lib/join-room'),args.room,
                            args.verified_sealed_root,args.old,args.new,apply=args.apply_stopped_policy)))
