"""Build one standalone, disposable TEST distribution with an embedded review target."""
from pathlib import Path
from hashlib import sha256
from base64 import urlsafe_b64encode
import json, re, sys, tempfile, zipfile, subprocess
here=Path(__file__).resolve().parent
edition311 = sys.argv[1:2] == ["--review311"]
edition310 = sys.argv[1:2] == ["--review310"]
edition38 = sys.argv[1:2] == ["--review38"]
evolution = edition38 or edition310 or edition311
edition37 = sys.argv[1:2] == ["--review37"]
edition36 = sys.argv[1:2] in (["--review36"], ["--forward36"])
edition35 = sys.argv[1:2] in (["--review35"], ["--forward35"])
edition34 = sys.argv[1:2] in (['--review34'], ['--forward34'])
forward = sys.argv[1:2] == ["--forward36"] or sys.argv[1:2] == ["--forward35"] or sys.argv[1:2] == ['--forward34'] or sys.argv[1:2] == ['--forward32']
review = evolution or edition37 or edition36 or edition35 or edition34 or forward or sys.argv[1:2] == ['--review32']
if review:
    if edition311:
        from bind311 import qualify
    elif edition310:
        from bind310 import qualify
    elif edition38:
        from bind38 import qualify
    elif edition37:
        from bind37 import qualify
    elif edition36:
        from bind36 import qualify
    elif edition35:
        from bind35 import qualify
    elif edition34:
        from bind34 import qualify
    else:
        from bind32 import qualify
    base, patch, archive, dest = map(Path, sys.argv[2:6])
    expected, = sys.argv[6:]
    pins = qualify(archive, expected)
else:
    base,patch,target,dest=map(Path,sys.argv[1:])
    pins=json.loads(target.read_text())
def check(ok):
    if not ok: raise ValueError('input mismatch')
distribution = sha256(base.read_bytes()).hexdigest()
check(distribution == "785925266c7e47f359e506531ecd0d9a6faed6cf8995e5cb2e149cbc4dd3ceaa")
check(sha256(patch.read_bytes()).hexdigest() == '8c98e934976bfee6cbb80d39881f45d50fe35319166fe85bb4c20aedaeb60717')
extra = {'sources','manifest','predecessor','schedules'} if review else set()
check(set(pins)==extra | set('package pdf constitution charter assurance supplement register scope cases minimum'.split()))
for k,v in pins.items():
    check(re.fullmatch('[a-f0-9]{96}:[a-f0-9]{96}' if k in ('constitution','charter','assurance') else '[a-f0-9]{64}',v))
pins['distribution']=distribution
dest.mkdir(exist_ok=True)
version='8.8.8rc9+r32.test1' if review else '8.8.8rc9+r31.test3'
if forward:
    version='8.8.8rc9+r32.forward1'
if edition34 or edition35 or edition36 or edition37 or evolution:
    suffix = sys.argv[1].removeprefix("--review").removeprefix("--forward")
    version=version.replace('r32','r'+suffix)
if not (edition35 or edition36 or edition37 or evolution): version += '.kit413'
stem='cryptogenesis_omega_constitutional_test-'+version
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    with zipfile.ZipFile(base) as z:z.extractall(root)
    subprocess.run(['git','apply','--no-index','--whitespace=error','-'],input=patch.read_bytes(),check=True,cwd=root)
    app=root/'cryptogenesis'
    def edit(name,a,b):
        p=app/(name+'.py')
        s=p.read_text()
        check(s.count(a)==1)
        p.write_text(s.replace(a,b))
    cp=app/'chartered_procedure.py'
    for k in ('constitution','charter'):
        a=re.search(r'^V333_'+k.upper()+r' = .*$',cp.read_text(),re.M)[0]
        edit('chartered_procedure',a,a.split('=')[0]+'= '+repr(pins[k]))
    edit('constitutional_test','def740e24e9a6b931e27adee577171ef89b075af8cf63b48bf9889b5e370fe81',pins['register'])
    edit('constitutional_test','disposable rehearsal','R3.1 isolated experiment')
    r='opening_restoration'
    s=(app/(r+'.py')).read_text()
    edit(r,s[s.index('PROFILE ='):s.index('BODIES =')],'PROFILE = "sovereign.r31.isolated.test.1"\nPINS = '+repr(dict(sorted(pins.items())))+'\n')
    edit(r,'R2 opening','R3.1 opening')
    edit(r,'R2 TEST origin','R3.1 TEST origin')
    edit(r,'pinned R2','pinned R3.1')
    edit(r,'"alternates", *panel.BODIES','"alternates", "custody", "identity", "experiment", *panel.BODIES')
    edit(r,'    fc._evidence(r["terms"])','    fc._evidence(r["terms"])\n    fc._evidence(r["experiment"])')
    edit(r,'    panel._distinct(chain, state, rosters)','    rosters.update(custody=r["custody"], identity=r["identity"])\n    panel._distinct(chain, state, rosters)')
    edit(r,'            fc._authorize(chain, state, state["accounts"][name]["policy"], group[name],','''            if name == "founder" and body["payload"]["decision"] == panel.INSTALL:
                from .r31 import wallet_consent
                wallet_consent(chain, state, body, group[name])
                continue
            fc._authorize(chain, state, state["accounts"][name]["policy"], group[name],''')
    edit('ledger','        institutional = False\n        if kind == FOUNDER_DECISION:', '''        if "constitutional_test" in self._genesis and "opening_continuity" in self._genesis:
            from . import r31
            if r31.admit(self, state, item, height):
                return
        institutional = False
        if kind == FOUNDER_DECISION:''')
    edit("ledger","        if type(transactions) is not list or len(transactions) > MAX_TRANSACTIONS:", """        if self._state.get("r31",{}).get("stopped"):
            raise LedgerError("retired TEST experiment")
        if type(transactions) is not list or len(transactions) > MAX_TRANSACTIONS:""")
    if review:
        edit('constitutional_test','R3.1 isolated experiment','R3.2 isolated experiment')
        edit(r,'sovereign.r31.isolated.test.1','sovereign.r32.isolated.test.1')
        for label in ('opening','TEST origin','TEST instruments'):
            edit(r,'R3.1 '+label,'R3.2 '+label)
    edit(r,'_object(proof, {"restore", "reviewers", "reserve", "operators", "owners"})','_object(proof, {"restore", "reviewers", "reserve", "operators", "owners", "wallet_mandate"})\n        fc._authorize(chain, state, state["accounts"]["founder"]["policy"], proof["wallet_mandate"], panel.message(body, "personal-custody-and-appointment-only"), possession=True)')
    live=root/"qualification"/"live_admission.py"
    text=live.read_text()
    marker='("amend_continuity", "enroll_panel_plan"' 
    check(text.count(marker)==1)
    live.write_text(text.replace(marker,'("r31-finding", "r31-wallet", "r31-support", "r31-stop", "r31-petition", '+marker[1:]))
    (app/'r31.py').write_bytes((here/'r31.py').read_bytes())
    if evolution:
        (app/"evolution38.py").write_bytes((here/"evolution38.py").read_bytes())
    if edition37 or evolution:
        (app/"founding37.py").write_bytes((here/"founding37.py").read_bytes())
    if evolution:
        edit("wallet_sdk", '            payload = tx["payload"]',
             '            if tx["kind"] in ("a27", "a28"):\n                continue\n            payload = tx["payload"]')
        edit("founding37", "r37-disposable-test-1", f"r{suffix}-disposable-test-1")
        edit("founding37", "reserve-test-service-only", f"service-and-prospective-contest-test-{suffix}")
        if edition310 or edition311:
            edit("evolution38", "r38-disposable-test-1", f"r{suffix}-disposable-test-1")
            edit("evolution38", "sovereign.r38.isolated.test.1", f"sovereign.r{suffix}.isolated.test.1")
    if forward:
        edit(r,'sovereign.r32.isolated.test.1','sovereign.r32.forward.test.1')
        edit('ledger','            if r31.admit(self, state, item, height):',
             '''            from . import forward_review
            if forward_review.admit(self, state, item, height):
                return
            if r31.admit(self, state, item, height):''')
        (app/'forward_review.py').write_bytes((here/'forward_review.py').read_bytes())
        live.write_text(live.read_text().replace('("r31-finding",', '("forward-review", "r31-finding",'))
    if edition34 or edition35 or edition36 or edition37 or evolution:
        # R3.5 shipped with a double-digit label. Keep its exact historical bytes.
        minor = '35' if edition35 else suffix[1:]
        edit('constitutional_test','R3.2 isolated experiment','R3.'+minor+' isolated experiment')
        profile = 'forward' if forward else 'isolated'
        edit(r,'sovereign.r32.'+profile,'sovereign.r'+suffix+'.'+profile)
        for label in ('opening','TEST origin','TEST instruments'):
            edit(r,'R3.2 '+label,'R3.'+minor+' '+label)
    # Keep provenance, licence and key-derivation identifiers intact.
    for name,old in [('cryptogenesis/operator_web/index.html','MONTREAL.AI'),
                     ('cryptogenesis/dashboard.html','MONTREAL.AI · CRYPTOGENESIS Ω'),
                     ('qualification/genesis_web/index.html','MONTREAL.AI × QUÉBEC.AI')]:
        page=root/name
        source=page.read_text()
        check(source.count(old)==1)
        page.write_text(source.replace(old,'SOVEREIGN Ω · TEST'))
    info=root/(stem+'.dist-info')
    next(root.glob('*.dist-info')).rename(info)
    meta=info/'METADATA'
    meta.write_text(meta.read_text().replace('Version: 8.8.8rc9\n','Version: '+version+'\n'))
    record=info/'RECORD'
    record.unlink()
    out=dest/(stem+'-py3-none-any.whl')
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_DEFLATED) as z:
        records=[]
        def add(n,b):
            entry=zipfile.ZipInfo(n)
            entry.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(entry,b)
        for f in sorted(root.rglob('*')):
            if not f.is_file():continue
            n=f.relative_to(root).as_posix()
            b=f.read_bytes()
            add(n,b)
            records.append(n+',sha256='+urlsafe_b64encode(sha256(b).digest()).decode().strip('=')+','+str(len(b)))
        n=record.relative_to(root).as_posix()
        add(n,('\n'.join(records+[n+',,'])+'\n').encode())
    print(sha256(out.read_bytes()).hexdigest(),out.name)
