"""Local synthetic host-boundary tests. No native runtime or AWS is needed."""
import array,copy,os,socket,subprocess,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch
import cloudshell_host_bridge as b

NOW=1_800_000_000
PUBLIC=b"ssh-ed25519 "+b"A"*68+b" fixture\n"
rid=lambda k,n:f"{k}-{n:017x}"
def cfg():
    return dict(run="a"*64,plan_sha="b"*64,profile=None,not_before=NOW-5,stop=NOW+100,
                instances={n:rid("i",i) for i,n in enumerate(("seat-a","seat-b","seat-c","seat-d"),1)},
                gateway=rid("i",22),volumes=[rid("vol",i) for i in range(1,5)],
                endpoint=rid("eice",1),eice_group=rid("sg",1),validator_group=rid("sg",2),
                egress_rule=rid("sgr",1),schedules=[dict(group="temp",name="stop"),dict(group="temp",name="close")],
                client_aws="/bridge/aws",host_aws="/host/aws",host_aws_sha="c"*64,
                client_hosts="/bridge/known-hosts",host_hosts="/host/known-hosts",host_hosts_sha="e"*64,
                host_public_key="/host/approved-ephemeral.pub",host_public_key_sha=b.h(PUBLIC),
                zones={n:"us-east-2a" for n in ("seat-a","seat-b","seat-c","seat-d")},
                client_identity_marker="/bridge/non-secret-id-marker",host_identity="/host/private-existing-identity",
                peer_uid=os.geteuid())
def authority(c):
    return dict(plan_sha=c["plan_sha"],not_before=c["not_before"],expires=c["stop"],decision="d"*64,
                approval={"approve":"pending-only-h3","original_write":True,"existing_validators":4,
                    "fresh_h2_witness":True,"conditional_h3_witness":True,"admit":False,"new_payment":False,
                    "gateway":False,"new_genesis":False,"public":False,"additional_instances":False,"incremental_cents":0})
def packet(c,kind,args):
    return {"run":c["run"],"kind":kind,"args":args}

class Case(unittest.TestCase):
    def test_default_no_profile_and_only_scoped_authenticated_reads(self):
        c=cfg();p=b.Scope(c,clock=lambda:NOW)
        a=p.aws_request("us-east-2","sts","get-caller-identity")
        self.assertNotIn("--profile",a)
        self.assertEqual(p.select(packet(c,"aws",a)),("read",["/host/aws",*a]))
        for bad in (p.start,p.stop,p.clean,a+["--no-verify-ssl"],["configure","export-credentials"]):
            with self.assertRaises(b.Hold):p.select(packet(c,"aws",bad))
    def test_exact_mutation_targets_and_current_authority(self):
        c=cfg();p=b.Scope(c,authority(c),clock=lambda:NOW)
        for op in (p.start,p.stop,p.clean):self.assertEqual(p.select(packet(c,"aws",op))[1],["/host/aws",*op])
        for bad in (p.start+[c["gateway"]],p.clean+[rid("sgr",5)],p.clean[:-1]+[rid("sgr",5)],
                    [s.replace("egress","ingress") for s in p.clean]):
            with self.assertRaises(b.Hold):p.select(packet(c,"aws",bad))
        q=b.Scope(c,authority(c),clock=lambda:c["stop"])
        with self.assertRaises(b.Hold):q.select(packet(c,"aws",q.start))
        self.assertEqual(q.select(packet(c,"aws",q.stop))[0],"cleanup")
    def test_exact_host_SSH_stage_and_bootstrap_reconstructed(self):
        c=cfg();p=b.Scope(c,authority(c),clock=lambda:NOW)
        for fixed in (b.GUEST,b.STAGE):
            argv=p.ssh("seat-c",fixed,85,False)
            mode,actual=p.select(packet(c,"ssh",argv))
            self.assertEqual(mode,"ssh")
            self.assertIn(c["host_identity"],actual)
            self.assertNotIn(c["client_identity_marker"],actual)
            self.assertIn("StrictHostKeyChecking=yes",actual)
            self.assertIn("HostKeyAlias=community-00001-seat-c",actual)
            self.assertEqual(actual[-1],fixed)
            clipped=p.select(packet(c,"ssh",p.ssh("seat-c",fixed,101,False)))[1]
            self.assertIn("--max-tunnel-duration 100",next(x for x in clipped if x.startswith("ProxyCommand=")))
            for bad in (argv[:-1]+["/bin/sh"],argv+["arg"],p.ssh("seat-c",fixed,3601,False),
                        [a.replace("StrictHostKeyChecking=yes","StrictHostKeyChecking=no") for a in argv]):
                with self.assertRaises(b.Hold):p.select(packet(c,"ssh",bad))
    def test_ephemeral_EIC_is_exact_key_user_seat_and_never_direct_client_API(self):
        c=cfg();s=b.Scope(c,authority(c),clock=lambda:NOW)
        argv=s.select(packet(c,"ssh",s.ssh("seat-b",b.GUEST,50,False)))[1]
        eic=s.eic_argv(argv,PUBLIC)
        self.assertEqual(eic[eic.index("--instance-id")+1],c["instances"]["seat-b"])
        self.assertEqual(eic[eic.index("--instance-os-user")+1],"ubuntu")
        self.assertEqual(eic[eic.index("--availability-zone")+1],"us-east-2a")
        self.assertIn(PUBLIC.decode().strip(),eic)
        with self.assertRaises(b.Hold):s.eic_argv(argv,b"ssh-ed25519 "+b"B"*68)
        with self.assertRaises(b.Hold):s.select(packet(c,"aws",eic[1:]))
        with tempfile.TemporaryDirectory(prefix="fake-approved-eic-") as d:
            pub=Path(d)/"approved.pub";pub.write_bytes(PUBLIC);pub.chmod(0o600)
            c["host_public_key"]=str(pub)
            fake=__import__("unittest").mock.Mock(return_value=__import__("types").SimpleNamespace(stdout=b'{"Success":true}'))
            with self.assertRaises((b.Hold,FileNotFoundError)):
                b.eic_ephemeral_only(s,argv,{},Path(d),fake)
            b.start_claim(Path(d),s)
            b.eic_ephemeral_only(s,argv,{},Path(d),fake)
            fake.assert_called_once()
            fake.return_value.stdout=b'{"Success":false}'
            with self.assertRaises(b.Hold):b.eic_ephemeral_only(s,argv,{},Path(d),fake)

    def test_durable_start_claim_cannot_be_reopened(self):
        with tempfile.TemporaryDirectory(prefix="fake-host-claims-") as d:
            c=cfg();s=b.Scope(c,authority(c),clock=lambda:NOW)
            b.start_claim(Path(d),s)
            with self.assertRaises(FileExistsError):b.start_claim(Path(d),s)
    def test_same_host_binary_stream_only_through_passed_pipes(self):
        c=cfg();s=b.Scope(c,authority(c),clock=lambda:NOW)
        io=os.pipe();out=os.pipe()
        pa,pb=socket.socketpair(socket.AF_UNIX,socket.SOCK_SEQPACKET)
        a=s.ssh("seat-a",b.GUEST,80,False)
        seen=[]
        def fake_auth(scope,argv,env,claims):
            seen.append(("ephemeral","seat-a"))
        def fake_spawn(argv,**kw):
            seen.append(("spawn",argv))
            return subprocess.Popen(["/bin/cat"],**kw)
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for seat in c["instances"]:
            path=Path(tmp.name)/("cloudshell-staged-"+c["run"]+"-"+seat)
            path.write_bytes(b.canonical(dict(mode="root-only-staged",seat=seat,stock_inventory=1448,
                              original_mutation=False,AWS=False,activation=False))+b"\n")
            path.chmod(0o600)
        thread=threading.Thread(target=b.serve_connection,args=(pa,s,Path(tmp.name),fake_spawn,fake_auth))
        thread.start()
        null=os.open("/dev/null",os.O_WRONLY)
        try:
            data=bytes(range(256))*16
            pb.sendmsg([b.canonical(packet(c,"ssh",a))],[(socket.SOL_SOCKET,socket.SCM_RIGHTS,
                                                       array.array("i",[io[0],out[1],null]))])
            os.close(io[0]);os.close(out[1])
            os.write(io[1],data);os.close(io[1])
            wire=bytearray()
            while True:
                p=os.read(out[0],8192)
                if not p:break
                wire.extend(p)
            self.assertEqual(bytes(wire),data)
            self.assertEqual(pb.recv(8),b"0")
            self.assertEqual(seen[0],("ephemeral","seat-a"))
            self.assertEqual(seen[1][1][0],"/usr/bin/ssh")
        finally:
            pb.close();os.close(out[0]);os.close(null)
            thread.join(5)
        self.assertFalse(thread.is_alive())
if __name__=="__main__":unittest.main()
