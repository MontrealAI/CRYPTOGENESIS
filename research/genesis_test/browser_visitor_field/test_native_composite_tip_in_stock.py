"""Pin and extend the exact #310 fixture through #314 real process stdio."""
from hashlib import sha256
from pathlib import Path
import sys
FIXTURE_SHA="cc28926d8b445c755a1824d125c2ea472a80aa8059d49badc825002b177d7a33"
p=Path(__file__).resolve().with_name("test_two_phase_pending.py")
source=p.read_bytes()
assert sha256(source).hexdigest()==FIXTURE_SHA
text=source.decode()
when=text.count('        txid=submission.transaction_id(item)\n')
assert when==1
text=text.replace('        txid=submission.transaction_id(item)\n',r'''        txid=submission.transaction_id(item)
        from pending_eice_operator import inspect_plan,native_tip,Hold
        cpins={n:dict(host=H(n.encode()),volume=H((n+"data").encode()),host_fingerprint=H((n+"ssh").encode()),
                     binding=H((n+"binding").encode()),journal=H((n+"journal").encode())) for n in SEATS}
        exact_test_plan=dict(purpose="resume-original-pending-H2-to-H3-only",run=H(b"run"),
          runtime=reconcile_guest.RUNTIME,parent=head.tip,pending=txid,gateway=H(b"gateway"),seats=cpins,
          stop_control=H(b"stop"),cleanup_control=H(b"cleanup"),not_before=1,latest_stop=2)
        assert native_tip(head.tip) and len(txid)==64
        assert inspect_plan(exact_test_plan)["seats"]==4
        for invalid in (H(head.tip.encode()),head.tip.replace(":",""),head.tip.upper(),head.tip+":"):
            try:inspect_plan(dict(exact_test_plan,parent=invalid))
            except Hold:pass
            else:raise AssertionError("malformed native H2 tip accepted")
        print("PASS genuine disposable native H2 composite tip accepted unchanged; SHA substitution and malformed tips refused")
''')
start=text.index('        c,ws,transitions,factory=make("actual-stock-two-phase")')
stop=text.index('        assert advanced.height==3',start)
code=r'''
        from pending_remote import Guest,RemoteSeat,Frames,execute,read_operator_pin,_canonical
        from pending_mount_bridge import PendingMountBridge
        from pending_two_phase import DeviceLease
        import multiprocessing as mp
        ctl=root/"remote-cold-controller";ctl.mkdir(mode=0o700)
        # Account explicitly for escaped inner native poll frames in the new
        # RPC transport, while the actual wrapped stock call keeps #304 exact.
        ctrl_cap=(RESPONSE_LIMIT+cap+MAX_BYTES)*6
        processes=[]
        ws={}
        inherited=[]
        remote_audits={}
        scope=run_scope
        modes={}
        for n in SEATS:
            g=root/("remote-"+n);g.mkdir(mode=0o700)
            modes[n]=g
        from test_pending_config_assembly import fixture,authority
        import pending_config_assembly as asm
        import pending_courier_io as courier
        from pending_recovery_guest import read_scoped_stage
        from pending_mac_native import exact_current_report_pin
        q=fixture("/private/out")
        now=int(time.time())
        q["scope"].update(run=scope["run"],parent=head.tip,pending=txid,guest_stop=scope["stop"],
                          stop=scope["stop"]+120,not_before=now-10,observed_at=now,round_envelope_budget=cap)
        q["aws_raw"]["free"]["accountPlanExpirationDate"]=now+5000
        for kind in ("stop","cleanup"):
            q["aws_raw"][kind][0]["ScheduleExpression"]=time.strftime("at(%Y-%m-%dT%H:%M:%S)",time.gmtime(scope["stop"]+30))
        for n in SEATS:
            q["seats"][n].update(binding=ref["bindings"][n],journal=good[n]["commitment"])
        auth=authority(q)
        docs=asm.assemble(q,auth,asm.sha(auth))
        plan=asm.decode(docs["plan.json"])
        devices={n:plan["seats"][n]["volume"] for n in SEATS}
        scope["devices"]=devices
        scope_pin=scope_digest(scope)
        bare=canonical(renewed)+b"\n"
        cases={n:asm.decode(docs[n+"-install.json"])["case"] for n in SEATS}
        for n,case in cases.items():
            raw=courier.scope_packet(plan,n,asm.decode(auth),scope,bare)
            courier.accept_packet(raw,case,modes[n])
            observed,proof=read_scoped_stage(modes[n],case["run"],case["provider_plan_sha"],case["stop"],-1,lambda s,b:(s,b))
            assert observed==scope and proof==bare and observed["stop"]+120==case["stop"]==plan["latest_stop"]
        print("PASS signed H2 through assembled scope, courier and all four guest readers with separate deadlines")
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
        for n in SEATS:
            qr,gw=os.pipe();gr,qw=os.pipe()
            t=mp.get_context("fork").Process(target=child,args=(n,gr,gw,[qr,qw,*inherited]))
            t.start();processes.append(t)
            os.close(gr);os.close(gw)
            inherited.extend((qr,qw))
            def close_transport(a=qr,b=qw):
                os.close(a);os.close(b)
            ws[n]=RemoteSeat(n,scope,scope_pin,Frames(qr,qw,max_frame=ctrl_cap,stop=scope["stop"]),close_transport)
        def independent_pin(document):
            assert document=={"scope":scope_pin,"seats":{n:{"device":devices[n],"report":good[n]} for n in SEATS}}
            digest=exact_current_report_pin(plan,scope,document)
            for n in SEATS:
                courier.accept_packet(courier.barrier_packet(plan,n,scope,document,digest),cases[n],modes[n])
            return digest
        def witness_checked(seal,nxt):
            raw,request,tip=courier.make_h3_request(plan,seal,head,canonical,submission.transaction_id,verify_certified)
            assert tip==nxt.tip and request["txid"]==txid
            return witness(nxt)[0]
        c=Cohort(ctl,scope,scope_pin,head,history_seals[1],cfg["policy"],cfg["pin"],floor,renewed,crypto,ws)
        try:
            advanced,cp=execute(c,roster,independent_pin,witness_checked)
            recovered=wallet.read_json(c.root/"verified-witnessed-candidate.json",max_bytes=cap+1048576)["seal"]
            assert wallet.read_json(c.root/"h3-four-receipt-manifest.json")["verified_seats"].keys()==set(SEATS)
            assert len(list(c.root.glob("seat-?-durable-h3.json")))==4
            assert len(recovered["native_block"]["certificate"])==3 and len(cp["approvals"])==2
            assert recovered["native_block"]["body"]["transactions"]==[item]
        finally:
            c.close()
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
        print("PASS four persistent guest stdio processes over dedicated OS pipes, each with actual pinned stock subprocess; independent fixture pin, fsynced guest claims, simulated mount, normal shutdown all four")
'''
text=text[:start]+code+text[stop:]
text=text.replace('        assert max(size for position,size in poll_sizes if position>cold_start)>MAX_STRING\n','')
g={"__file__":str(p),"__name__":"__main__"}
exec(compile(text,str(p),"exec"),g)
