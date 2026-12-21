import copy,json,os,shlex,subprocess,tempfile,unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from test_pending_config_assembly import fixture,authority
import pending_config_assembly as asm
import cloudshell_host_bridge as host
import pending_eice_operator as op
import pending_boot_host_pack as pack

class Test(unittest.TestCase):
    def test_one_start_boot_barrier_then_restore_and_cleanup(self):
        q=fixture("/private/out")
        approval=authority(q)
        plan=asm.assemble(q)["plan"]
        expected=lambda n:dict(mode="root-only-staged",seat=n,stock_inventory=1448,original_mutation=False,AWS=False,activation=False)
        for mode in ("ok","missing","failed","bad-reply","unbound"):
            seen=[]
            provider=SimpleNamespace(start_existing_exact=lambda p:seen.append("Start"),
                                     stop_existing_exact_and_cleanup=lambda p:seen.append("STOP"))
            @contextmanager
            def session(p,n,w):
                seen.append(n);yield SimpleNamespace(identity=p["seats"][n])
            def stage(p,w):
                self.assertEqual(seen[-1],"started");seen.append("boot")
                if mode=="failed":raise RuntimeError("injected")
                rows={n:expected(n) for n in op.SEATS}
                if mode=="missing":del rows["seat-d"]
                if mode=="bad-reply":rows["seat-d"]["activation"]=True
                return rows
            def renew(*_):seen.append("witness");return b"proof"
            def finish(*_):return dict(height=3,parent=plan["parent"],pending=plan["pending"],
               receipt_pins={n:asm.sha(n.encode()) for n in op.SEATS},checkpoint_pin="a"*64,seal_pin="b"*64)
            original=op._read
            op._read=lambda a,b,c,phase,clock:seen.append(phase) or {}
            try:
                args=dict(verify_authority=json.loads,provider=provider,verify_provider=None,open_fenced_ro=session,
                          renew_h2_once=renew,finish_exact=finish,claim_once=lambda *_:seen.append("claim"),
                          stage_boot_only=None if mode=="unbound" else stage,clock=lambda:1950)
                if mode=="ok":op.active(plan,approval,**args)
                else:
                    with self.assertRaises(RuntimeError):op.active(plan,approval,**args)
            finally:op._read=original
            if mode=="unbound":self.assertEqual(seen,[])
            else:
                self.assertEqual(seen.count("Start"),1)
                self.assertEqual(seen[-2:],["STOP","closed"])
                self.assertEqual("witness" in seen,mode=="ok")
                self.assertEqual("seat-a" in seen,mode=="ok")
    def test_host_owns_archive_bytes_fixed_command_and_one_use(self):
        q=fixture("/private/out")
        a=authority(q)
        payloads={f"bundle/{g}/{n}":(g+n).encode() for g,names in host.BOOT_PATHS.items() for n in names}
        q["files"]["inventory"]["field"]={n:asm.sha(payloads["bundle/field/"+n]) for n in host.BOOT_PATHS["field"]}
        q["files"]["package"]["sources"].update({n:p for n,p in q["files"]["inventory"]["field"].items() if n in asm.MODULES})
        r=asm.assemble(q,a,asm.sha(a))
        scope=host.Scope(asm.decode(r["host_broker.json"]),asm.decode(a),clock=lambda:1950)
        manifest=asm.decode(r["seat-a-install.json"])
        manifest["inventory"]={g:{n:asm.sha(payloads[f"bundle/{g}/{n}"]) for n in names} for g,names in host.BOOT_PATHS.items()}
        data=pack.make_tar(dict(payloads,**{"pending_boot_installer.py":b"mock reviewed installer","install.json":asm.doc(manifest)}))
        ins=asm.sha(b"mock reviewed installer")
        dep,ms=host.boot_archive(data,scope,"seat-a",ins)
        for offset in (-120,120):
            wrong=copy.deepcopy(manifest)
            wrong["case"]["stop"]+=offset
            altered=pack.make_tar(dict(payloads,**{"pending_boot_installer.py":b"mock reviewed installer","install.json":asm.doc(wrong)}))
            with self.assertRaises(host.Hold):
                host.boot_archive(altered,scope,"seat-a",ins)
        with self.assertRaises(host.Hold):host.boot_archive(data,scope,"seat-b",ins)
        with self.assertRaises(host.Hold):host.boot_archive(pack.make_tar({"../../wrong":b"x"}),scope,"seat-a",ins)
        scope.boot={"seat-a":(data,dep,ms)}
        statuses=[dict(mode=n,seat="seat-a",stock_inventory=1448,original_mutation=False,AWS=False,activation=False)
                  for n in ("read-only-preview","root-only-staged")]
        actions=[]
        def authorize(s,argv,env,d):
            self.assertEqual(argv[-1],host.GUEST);actions.append("EIC")
        def run(argv,**k):
            c=shlex.split(argv[-1])
            self.assertEqual(c[:7],["sudo","-n","--","/usr/bin/python3","-ISB","-c",c[6]])
            compile(c[6],"remote-fixed","exec")
            self.assertIn("for mode in (\"preflight\",\"stage\")",c[6])
            self.assertEqual(c[7],"/run/omega-pending-boot-"+scope.c["run"]+"-seat-a")
            self.assertEqual(c[8:11],[dep,ms,asm.sha(data)])
            self.assertEqual(k["input"],data)
            actions.append("fixed-transfer")
            return SimpleNamespace(stdout=b"".join(asm.doc(x) for x in statuses))
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(asm.decode(host.boot_on_fixed_seat(scope,"seat-a",d,{},run=run,authorize=authorize)),statuses[-1])
            with self.assertRaises(FileExistsError):
                host.boot_on_fixed_seat(scope,"seat-a",d,{},run=run,authorize=authorize)
        self.assertEqual(actions,["EIC","fixed-transfer"])

if __name__=="__main__":unittest.main(verbosity=2)
