"""Extra disposable Linux TEST exercises. Supply desktop source path, then extracted run."""
from pathlib import Path
import json,os,sys,shutil,tempfile,time,sqlite3,base64,hashlib
sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
from qualify import opened, send, TX, SIZE, closed, elapsed, replay
run=Path(sys.argv[2]).resolve()
assert __debug__ and sys.flags.isolated and os.getuid()!=0
def finish(api,action,**kw):
    t=time.monotonic()
    v=api(action,**kw)
    while v['state']=='checking':
        assert elapsed(t)<130
        time.sleep(.1)
        v=api()
    return v,elapsed(t)
def record(**data):
    print(json.dumps(data),flush=True)
def digest(p):
    return replay.sha(p.read_bytes())
def blocks(profile):
    return list((profile/'proofs/blocks').rglob('*.data'))
def reusable(profile):
    # Helia 7.2.1 pins.isPinned checks a base36 multihash marker.
    # A .data file can reach disk before the pin commit. Count only intact
    # bytes with matching SQLite metadata and the same pin the app requires.
    directory=profile/'proofs'
    with sqlite3.connect((directory/'custody.sqlite').as_uri()+'?mode=ro',uri=True) as db:
        sizes=dict(db.execute('SELECT k,size FROM objects'))
    distinct=set()
    for p in blocks(profile):
        data=p.read_bytes()
        mh=bytes.fromhex('1220')+hashlib.sha256(data).digest()
        cid='b'+base64.b32encode(bytes([1,85])+mh).decode().lower().rstrip('=')
        key=int.from_bytes(mh,'big')
        digits=''
        while key:
            key,digit=divmod(key,36)
            digits='0123456789abcdefghijklmnopqrstuvwxyz'[digit]+digits
        marker=directory/'pins/pinned-block'/('k'+digits+'.data')
        if sizes.get(cid)==len(data) and marker.is_file():
            distinct.add(cid)
    return len(distinct)

with tempfile.TemporaryDirectory() as folder:
    root=Path(folder).resolve()
    # A Stop while checking must survive a fresh process and rule out Resume.
    with opened(run,root/'interrupted') as (_,api):
        api('preserve',limitMiB=16,consent=True,local=True)
        t=time.monotonic()
        while not blocks(root/'interrupted'):
            time.sleep(.025)
            assert elapsed(t)<75
        v=api('stop')
        assert v['sharing']=='off' and v['port'] is None
    with opened(run,root/'interrupted') as (_,api):
        assert api()['sharing']=='off' and not api()['port']
        api('resume',409)
        record(stop_mid_check=True)
    sender=root/'profile'
    with opened(run,sender) as (_,api):
        api('preserve',limitMiB=16,consent=True,local=True)
        t=time.monotonic()
        while len(blocks(sender))<6:
            time.sleep(.02)
            assert elapsed(t)<75
        assert api('pause')['sharing']=='paused'
        n=reusable(sender)
        assert 0<n<46 and not api()['port']
        record(paused_mid_ingest=n,files=len(blocks(sender)))
    with opened(run,sender) as (_,api):
        assert api()['sharing']=='paused' and not api()['port']
        v,s=finish(api,'resume')
        assert v['verified'] and v['port'] and n+v['sourceReads']==46,v
        record(restarted_s=s,new_reads=v['sourceReads'])
        port=v['port']
        # Keep a proof response open with no receiver acknowledgement.
        import socket
        with socket.socket() as client:
            client.setsockopt(socket.SOL_SOCKET,socket.SO_RCVBUF,1024)
            client.settimeout(20)
            client.connect(('127.0.0.1',port))
            client.sendall(f'GET /proof/{TX} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n\r\n'.encode())
            assert client.recv(64).startswith(b'HTTP/1.1 200')
            v=api('stop')
            assert not v['port'] and v['deliveries']==0 and v['used']==SIZE
            closed(port)
            record(stop_during_send=True,charged=SIZE)

    damaged=max(blocks(sender),key=lambda p:p.stat().st_size)
    expect=digest(damaged)
    damaged.write_bytes(b'corrupt')
    with opened(run,sender) as (_,api):
        v,s=finish(api,'preserve',consent=True,local=True,limitMiB=16)
        assert v['verified'] and v['sourceReads']==1 and digest(damaged)==expect,v
        record(one_block_repaired_s=s)
        port=v['port']
        t=time.monotonic()
        code,challenge,data=send(port,'/proof/'+TX)
        assert code==200 and len(data)==SIZE
        assert send(port,'/proof/'+TX)[0]==403
        assert api()['sharing']=='draining' and api()['deliveries']==0
        while api()['sharing']=='draining':
            assert elapsed(t)<70
            time.sleep(.25)
        v=api()
        assert v['sharing']=='limit' and v['used']==2*SIZE and v['deliveries']==0
        closed(port)
        record(unacknowledged_charge=v['used'],closed_s=elapsed(t),count=v['deliveries'])
    with opened(run,sender) as (_,api):
        assert api()['sharing']=='limit' and not api()['port']
        api('stop')
    # Only alter the head metadata on a disposable copy of the store.
    clone=root/'incompatible'
    shutil.copytree(sender,clone)
    db=sqlite3.connect(clone/'proofs/custody.sqlite')
    head=json.loads(db.execute('SELECT target FROM head').fetchone()[0])
    head['height']=12
    db.execute('UPDATE head SET target=?',(json.dumps(head),))
    db.commit()
    db.close()
    with opened(run,clone) as (_,api):
        v,s=finish(api,'preserve',consent=True,local=True,limitMiB=64)
        assert v['state']=='error' and not v['verified'] and not v['port']
        v,s=finish(api,'verify')
        assert v['verified'] and not v['port']
        record(inconsistent_head_refused=True,ephemeral_verification_s=s)
        api('stop')
    assert digest(damaged)==expect
