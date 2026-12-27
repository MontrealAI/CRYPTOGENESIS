"""Separate test for authenticated voter recovery after abrupt guest power loss."""
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
import os,sys,traceback,shutil,secrets,json,time,subprocess
sys.path.insert(0,"/lab")
from driver import halt, launch, read
import quorum as q
import custody as c
import signer as s
ALL=(0,1,2)
PAIRS=((0,1),(0,2),(1,2))

def exercise(root,stack):
    assert not sys.flags.optimize and os.geteuid()!=0
    print("QEMU","KVM" if os.access("/dev/kvm",os.R_OK|os.W_OK) else "TCG")
    disks=[root/("disk"+str(i)) for i in ALL]
    for disk in disks:
        with disk.open('xb') as out:
            out.truncate(48*1024*1024)
        subprocess.run(['/usr/sbin/mkfs.ext4','-F','-q','-E','nodiscard,lazy_itable_init=0,lazy_journal_init=0',str(disk)],check=True)
    votes={}
    ids=set()
    guests={}
    def boot(indices,first=False):
        for i in indices:
            if not first:
                old=guests.pop(i)
                halt(old[0])
                assert old[0].returncode==-9
                old[1].close()
                old[2]['requests'].close()
                votes.pop(i)
        token=len(ids)*10
        for i in indices:
            guests[i]=launch(stack,root,token+i,(),disks[i])
        for i in indices:
            status=read(guests[i][1],130)
            assert status['first']==first and status['boot'] not in ids
            ids.add(status['boot'])
    boot(ALL,True)
    start=root/'worker'
    start.mkdir(mode=0o700)
    key=c.AESGCM.generate_key(bit_length=256)
    c.provision(start,key)
    c.reserve_once(start,key,'source')
    image=q.packet(start)
    scope=c.fingerprint(image['pointer']['anchor']['scope'])
    keys,roster=q.enrolled()
    credentials=[dict(fixture=secrets.token_hex(32),signing=c.wallet.wallet_document(keys[i]),
                      scope=scope,roster=list(roster),seat=i) for i in ALL]
    def connect(indices,initial=None):
        observed={}
        for i in indices:
            param=credentials[i].copy()
            if initial is not None:
                param['origin']=initial
            q.transfer(guests[i][1],param)
        for i in indices:
            observed[i]=read(guests[i][1])
            assert observed[i]['number']==i
            channel=guests[i][2]['requests']
            votes[i]=q.Link(i,scope,channel,channel)
        return observed
    group=lambda pair:[votes[i] for i in pair]
    lanes=lambda pair:q.Quorum(group(pair))
    def rejected(pair):
        try:
            lanes(pair).call('read')
        except q.Hold:
            return True
        return False
    genesis=connect(ALL,image)
    assert all(r['head']==q.head(image) and not r['stopped'] and r['position']==0 for r in genesis.values())
    print('3 attached ext4 filesystems. Persisting first witness checkpoint on AB.')
    head=s.renew(group((0,1)),start,key,q.head(image),'source')
    assert head==q.head(q.packet(start))
    boot((0,1))
    recovered=connect((0,1))
    assert all(row['head']==head and row['position']==1 and not row['held'] for row in recovered.values())
    shutil.rmtree(start)
    del image
    assert lanes(ALL).rejoin()==head
    assert all(q.head(lanes(pair).call("read"))==head for pair in PAIRS)
    end=root/'new'
    moved=s.replace(group((1,2)),end,key,head,'replacement-1')
    assert lanes(ALL).rejoin()==moved
    latest=s.automatic(group(ALL),end,key,moved,'replacement-1',1)
    now=c.observe(end,key,'replacement-1')
    assert now['journal']=={'2':c.REQUEST} and now['generation']==3
    assert len(now['checkpoint']['approvals'])==2
    print('Power-cut AB recovered. C caught up. BC replaced worker. Timer renewed.')
    # Lose the reply immediately after a majority has consumed a claim. No signature follows.
    lanes((0,2)).claim(q.packet(end))
    boot((0,2))
    recovered=connect((0,2))
    assert all(row['head']==latest and row['position']==3 and row['held'] and not row['stopped'] for row in recovered.values())
    assert all(rejected(pair) for pair in PAIRS)
    try:
        lanes(ALL).rejoin()
    except q.Hold:
        pass
    else:
        raise AssertionError("a minority released the unresolved claim")
    assert lanes((1,2)).call('stop') is True
    print('Power-cut AC retained the unresolved claim. BC acknowledged STOP. Cutting all guests.')
    boot(ALL)
    final=connect(ALL)
    assert [final[i]['stopped'] for i in ALL]==[False,True,True]
    assert [final[i]['held'] for i in ALL]==[True,False,True]
    assert all(final[i]['head']==latest and final[i]['position']==3 for i in ALL)
    assert all(rejected(pair) for pair in PAIRS)
    # A new claim is unnecessary. Even an idempotent STOP must see the original durable record.
    assert lanes((1,2)).call('stop') is True
    assert len(ids)==10 and now==c.observe(end,key,'replacement-1')
    print(json.dumps(dict(kernel_boots=len(ids),abrupt_power_cuts=7,ext4_images=3,
        quorum_recovered=True,returning_voter_caught_up=True,replacement=True,renewal=True,
        pending_majority_survived=True,stop_vote_count=2,stop_after_full_restart=True,
        unknown_request_preserved=True,settled_transactions=0,physical_independence=False,
        single_runner=True,unattested_test_only=True),sort_keys=True))

if __name__=='__main__':
    os.umask(0o077)
    with TemporaryDirectory(dir='/tmp') as temp:
        root=Path(temp)
        try:
            with ExitStack() as stack:
                exercise(root,stack)
        except BaseException as ex:
            print("LAB_DRIVER",type(ex).__name__,[(Path(x.filename).name,x.lineno) for x in traceback.extract_tb(ex.__traceback__)])
            for f in sorted(root.glob("console*")):
                for line in f.read_text(errors="replace").splitlines():
                    if line.startswith(("LAB_","insmod:","mount:","/init:","/usr/local/bin/python3:")):
                        print(f.name,line[:300])
            raise SystemExit(1)
