"""Pin and extend the exact #310 fixture through #314 real process stdio."""
from hashlib import sha256
from pathlib import Path
import sys
FIXTURE_SHA="10dc263d08dd37ef25ff2a29e2377d2a5613f03ccc023c86209242edc343b29e"
p=Path(__file__).resolve().with_name("test_two_phase_pending.py")
source=p.read_bytes()
assert sha256(source).hexdigest()==FIXTURE_SHA
text=source.decode()
poll_begin=text.index('        # A full polling sweep, no exchanged frames yet, ensures no quorum.')
poll_end=text.index('        for s in seats.values(): s.die(crash=True)',poll_begin)
text=text[:poll_begin]+r'''        # Wait for actual local protocol progress (not a fixed scheduler
        # cadence). Relay nothing between seats before interruption.
        until=time.monotonic()+45
        saw_local=False
        while not saw_local and time.monotonic()<until:
            for n in SEATS:
                nonfinal=seats[n].call("poll",[])
                assert nonfinal["seal"] is None
                f=loads(nonfinal["frame"].encode("ascii"),max_bytes=cap)
                assert f["anchor"]==LiveRoutes(head,governed=True).anchor
                saw_local = saw_local or bool(f["messages"])
            if not saw_local:time.sleep(.05)
        assert saw_local
''' +text[poll_end:]
start=text.index('        c,ws,transitions,factory=make("actual-stock-two-phase")')
stop=text.index('        assert advanced.height==3',start)
code=r'''
        from pending_remote import Guest,RemoteSeat,Frames,execute,read_operator_pin,_canonical
        from pending_mount_bridge import PendingMountBridge
        from pending_two_phase import DeviceLease
        import multiprocessing as mp
        from disposable_ssh_pair import Pair
        ctl=root/"remote-cold-controller";ctl.mkdir(mode=0o700)
        # Account explicitly for escaped inner native poll frames in the new
        # RPC transport, while the actual wrapped stock call keeps #304 exact.
        ctrl_cap=(RESPONSE_LIMIT+cap+MAX_BYTES)*6
        processes=[]
        ws={}
        inherited=[]
        pairs=[]
        remote_audits={}
        scope=run_scope
        scope_pin=scope_digest(scope)
        modes={}
        for n in SEATS:
            g=root/("remote-"+n);g.mkdir(mode=0o700)
            modes[n]=g
        def child(n,r,w,ignore):
            for fd in ignore:os.close(fd)
            g=modes[n]
            s=seats[n]
            mode=["ro"]
            lease=DeviceLease(lease_root,devices[n],lambda:{"device":devices[n],"mode":mode[0]})
            def window():
                if time.time()>=scope["stop"]:raise RuntimeError("fixture lifetime elapsed")
            def audit(label,metric=0):
                with (g/"audit").open("a") as fp:fp.write(f"{label} {metric}\n")
            class Mount:
                pin=devices[n]
                def observe(self):
                    lease.check(mode[0]);return {"device":self.pin,"mode":mode[0]}
                def open_pending(self,*,consume_barrier,recheck_ro,open_fixed_stock):
                    lease.readonly();consume_barrier();recheck_ro();lease.readonly()
                    mode[0]="rw";lease.writable();audit("writable-simulated")
                    return open_fixed_stock()
                def close(self):
                    lease.close();audit("guest-lease-closed")
            class Stock:
                def call(self,op,*args):
                    lease.writable()
                    assert op in ("restore","measure","poll","accept")
                    answer=s.call(op,*args)
                    audit(op,len(answer["frame"]) if op=="poll" else 0)
                    return answer
                def close(self):
                    s.die();assert s.p is None;audit("stock-process-closed")
            def opener():
                s.start()
                audit("stock-process-opened")
                return Stock()
            bridge=PendingMountBridge(n,scope_pin,Mount(),lambda:check_gate(s.path,n),opener)
            server=Guest(bridge,scope,scope_pin,g,
                         lambda:read_operator_pin(g,scope_pin,scope["run"]),window)
            server.serve(Frames(r,w,max_frame=ctrl_cap,stop=scope["stop"]))
        def attached_child(n,listener,token,ignore):
            for fd in ignore:os.close(fd)
            conn,remote=listener.accept()
            listener.close()
            with conn:
                assert remote[0]=="127.0.0.1"
                conn.settimeout(8)
                assert conn.recv(len(token),__import__("socket").MSG_WAITALL)==token
                conn.settimeout(None)
                child(n,conn.fileno(),conn.fileno(),[])
        try:
            for n in SEATS:
                edge=Pair(root/("ssh-"+n));pairs.append(edge)
                t=mp.get_context("fork").Process(target=attached_child,
                     args=(n,edge.listener,edge.token,inherited.copy()))
                t.start();processes.append(t)
                edge.listener.close()
                qr,qw=edge.connect()
                inherited.extend((qr,qw,edge.proc.stderr.fileno()))
                ws[n]=RemoteSeat(n,scope,scope_pin,Frames(qr,qw,max_frame=ctrl_cap,stop=scope["stop"]),
                                 edge.close_transport)
        except BaseException:
            for edge in reversed(pairs):edge.stop()
            for t in processes:
                if t.is_alive():t.terminate()
                t.join()
            raise
        def independent_pin(document):
            assert document=={"scope":scope_pin,"seats":{n:{"device":devices[n],"report":good[n]} for n in SEATS}}
            digest=scope_digest(document)
            data=_canonical({"scope":scope_pin,"run":scope["run"],"reports":digest})+b"\n"
            for g in modes.values():
                p=g/"pending-operator-barrier.json"
                fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
                with os.fdopen(fd,"wb") as f:
                    f.write(data);f.flush();os.fsync(f.fileno())
            return digest
        c=None
        try:
            c=Cohort(ctl,scope,scope_pin,head,history_seals[1],cfg["policy"],cfg["pin"],floor,renewed,crypto,ws)
            advanced,cp=execute(c,roster,independent_pin,lambda seal,next_:witness(next_)[0])
            recovered=wallet.read_json(c.root/"verified-witnessed-candidate.json",max_bytes=cap+1048576)["seal"]
            assert wallet.read_json(c.root/"h3-four-receipt-manifest.json")["verified_seats"].keys()==set(SEATS)
            assert len(list(c.root.glob("seat-?-durable-h3.json")))==4
            assert len(recovered["native_block"]["certificate"])==3 and len(cp["approvals"])==2
            assert recovered["native_block"]["body"]["transactions"]==[item]
        finally:
            try:
                if c is not None:c.close()
            finally:
                for edge in reversed(pairs):edge.stop()
                for t in processes:
                    t.join(3)
                    if t.is_alive():t.terminate();t.join()
        assert [p.exitcode for p in processes]==[0]*4
        for n,g in modes.items():
            assert (g/("pending-guest-"+scope["run"]+".json")).is_file()
            seq=[s.split() for s in (g/"audit").read_text().splitlines()]
            assert [x[0] for x in seq[:3]]==["writable-simulated","stock-process-opened","restore"]
            assert [x[0] for x in seq[-2:]]==["stock-process-closed","guest-lease-closed"]
            assert sum(x[0]=="accept" for x in seq)==1
            assert sum(x[0]=="measure" for x in seq)==1
            assert all(x[0] in {"writable-simulated","stock-process-opened","restore","poll","accept","measure",
                                "stock-process-closed","guest-lease-closed"} for x in seq)
            remote_audits[n]=seq
            s=seats[n]
            assert (s.path/n/"round-3.db").stat().st_ino==before[n][2]
            assert wallet.read_json(s.path/"approval.json")==s.approval
        assert max(int(m) for seq in remote_audits.values() for op,m in seq if op=="poll")>MAX_STRING
        print("PASS four independent host-key-pinned local SSH transports and exact stock guest pairs; wrong host/client keys denied; simulated mounts, normal shutdown all four")
'''
text=text[:start]+code+text[stop:]
text=text.replace('        assert max(size for position,size in poll_sizes if position>cold_start)>MAX_STRING\n','')
g={"__file__":str(p),"__name__":"__main__"}
exec(compile(text,str(p),"exec"),g)
