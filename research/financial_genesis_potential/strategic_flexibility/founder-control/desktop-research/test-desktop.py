"""Independent desktop entry-point qualification layered on the retained native synthetic TEST fixture."""
import importlib.util,sys,os
from pathlib import Path
from tempfile import TemporaryDirectory
DESKTOP=str(Path(__file__).resolve().parent/"qualification/strategic_control_desktop.py")
BROWSER=os.environ.get("CHROMIUM_BIN")
from copy import deepcopy
from hashlib import sha256
import secrets
from cryptogenesis import ledger as L,wallet,backup,strategic_allocation_research as S,custody
from cryptogenesis.codec import canonical,digest
from cryptogenesis.wallet_sdk import Vault
from qualification.unified_network import StandardCrypto
from qualification.unified_rules import StandardNativeLedger
from qualification.wallet_journey import SealingFixture
from qualification.native_history import NativeHistory
from qualification.checkpoint_sync import state_head

def load(module):
    name="qualification."+module
    spec=importlib.util.spec_from_file_location(name,Path(__file__).parent/"qualification"/(module+".py"))
    m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m);return m
R=load("strategic_control_review");P=load("strategic_control_sign")
crypto=StandardCrypto(memory_library="/lib/x86_64-linux-gnu/libcrypto.so.3")
FOUNDER="test-strategy";PERSONAL="test-personal";OP="test-executor";PAYER="test-payer";PAYEE="test-payee"
reviewers=[f"test-review-{i}" for i in range(4)]
candidates=[f"test-governor-{i}" for i in range(4)]
validators=tuple(f"test-validator-{i}" for i in range(4))
names=[FOUNDER,PERSONAL,OP,PAYER,PAYEE,*reviewers,*candidates,*validators]
keys={n:wallet.new_keys(crypto,L.PQ_ONLY_ALGORITHMS) for n in names}
policy=lambda n:L.make_policy(keys[n].values())
balances={n:0 for n in names if n not in validators};balances[PERSONAL]=S.OPEN;balances[PAYER]=700
base=L.make_genesis({n:{"balance":b,"policy":policy(n)} for n,b in balances.items()},
    {n:policy(n) for n in validators},"Private strategic TEST fixture",pq_only=True,
    validator_replacement=True,native_rounds=True,sustained_rounds=True,
    native_asset={"symbol":"TEST","decimals":9})
roles=dict(founder=FOUNDER,personal=PERSONAL,operator=OP,reviewers=reviewers,candidates=candidates,through=30)
evidence=digest("synthetic-private-review","test evidence")
rows=[dict(lot="test-opening",purpose="ECOSYSTEM",recipient=PAYER,atoms=700,justification="reviewed-opening-TEST-only",evidence=evidence)]
pins=S.pins();pin=sha256(canonical(base)).hexdigest()
def draft(timing,lot,amount):
    return dict(schema=R.DRAFT,authority="none",network="synthetic-TEST-only",editor_source_revision=R.BASE,
        constitutional_basis="separate-unadopted-research-alternative",timing=timing,purpose_reference="ECOSYSTEM",
        scope_reference=lot,evidence_reference=evidence,optional_atoms=str(amount),fixed_personal_atoms=str(S.OPEN),
        lifetime_ceiling_atoms=str(S.LIMIT),rights="unverified",funding=dict(status="unverified",no_service_or_procurement_promised=timing=="award"),
        native_request=False,production_activation=False)
refusals=[]
def refuse(label,fn):
    try:fn()
    except (ValueError,L.LedgerError,KeyError,TypeError):refusals.append(label);return
    raise AssertionError("unsafe input accepted: "+label)
with TemporaryDirectory() as temp:
    vault=Vault(Path(temp),crypto);password=secrets.token_urlsafe(32)
    for role in [FOUNDER,PERSONAL,OP,PAYER,PAYEE,*reviewers[:3],*validators]:
        vault._save(role,keys[role],backup._seal(canonical(wallet.wallet_document(keys[role])),password))
    opening_draft=draft("opening","test-opening",700)
    review=R.opening(opening_draft,base,roles,rows,expected_genesis_sha256=pin,source_pins=pins)
    approved=P.confirmation(review);rmap=P.prior_roles(base,review["body"])
    def sign_open(role,purpose=None,name=None,approval=approved):
        return P.sign_opening(review,opening_draft,base,roles,rows,expected_genesis_sha256=pin,source_pins=pins,
            approved=approval,role=role,purpose=purpose or rmap[role],vault=vault,name=name or role,passphrase=password,crypto=crypto)
    prior=[FOUNDER,PERSONAL,OP,PAYER,*reviewers[:3],*validators]
    refuse("wrong-protected-review",lambda:sign_open(FOUNDER,approval="0"*193))
    refuse("wrong-role-purpose",lambda:sign_open(FOUNDER,"operator-execution"))
    refuse("wrong-role-vault",lambda:sign_open(FOUNDER,name=PERSONAL))
    responses=[sign_open(role) for role in prior]
    def assemble_open(responses):
        return P.assemble_opening(review,opening_draft,base,roles,rows,expected_genesis_sha256=pin,source_pins=pins,
            approved=approved,responses=responses,crypto=crypto)
    refuse("missing-personal-consent",lambda:assemble_open([r for r in responses if r["role"]!=PERSONAL]))
    refuse("duplicate-role",lambda:assemble_open(responses+[responses[0]]))
    genesis=assemble_open(responses)
    local=Path(temp)/"review-inputs";local.mkdir(mode=0o700)
    for field,record in (("review",review),("draft",opening_draft),("genesis",base),("source-pins",pins),("terms",rows),("roles",roles),("responses",responses)):
        (local/f"{field}.json").write_bytes(canonical(record))
    cli=["opening"]
    for field in ("review","draft","genesis","source-pins","terms","roles"):
        cli.extend(["--"+field,str(local/f"{field}.json")])
    cli.extend(["--genesis-sha256",pin])
    assert P.main(["inspect",*cli])==0
    signed_path=local/"assembled.json"
    assert P.main(["assemble",*cli,"--approved",approved,"--responses",str(local/"responses.json"),"--output",str(signed_path)])==0
    from cryptogenesis.codec import loads
    assert loads(signed_path.read_bytes())==genesis and signed_path.stat().st_mode&0o777==0o600
    import os, json, select, time, pty, signal, subprocess
    spec=importlib.util.spec_from_file_location("qualification.strategic_control_desktop",DESKTOP)
    D=importlib.util.module_from_spec(spec);sys.modules[spec.name]=D;spec.loader.exec_module(D)
    case=local/"case.json"
    m=dict(schema=D.SCHEMA,mode="opening",genesis_sha256=pin)
    for k in ("review","draft","genesis","source_pins","terms","roles"):
        m[k]=str(local/(k.replace("_","-")+".json"))
    case.write_bytes(canonical(m))
    extra=[]
    def reject(label,fn):
        try:fn()
        except (ValueError,L.LedgerError,KeyError,TypeError,OSError):extra.append(label);return
        raise AssertionError("unsafe launcher accepted "+label)
    en,fr=local/"review-en.html",local/"review-fr.html"
    assert D.main(["--case",str(case),"--lang","en","--action","card","--output",str(en)])==0
    assert D.main(["--case",str(case),"--lang","fr","--action","card","--output",str(fr)])==0
    assert en.stat().st_mode&0o777==0o600 and fr.stat().st_mode&0o777==0o600
    assert approved in en.read_text() and approved in fr.read_text()
    assert password not in en.read_text() and password not in fr.read_text()
    # Private owner-only export and exact independent reconstruction.
    with D.verified_case(case,crypto) as session:
        assert session.approved==approved and session.role_map==P.prior_roles(base,review["body"])
        reject("unexpected-role",lambda:D.protected_arguments(session,"sign",FOUNDER,"operator-execution",Path(temp),FOUNDER,None,local/"x.json"))
        reject("wrong-public-vault-metadata",lambda:D.protected_arguments(session,"sign",FOUNDER,rmap[FOUNDER],Path(temp),PERSONAL,None,local/"x.json"))
        reject("overwrite-existing-output",lambda:D.protected_arguments(session,"assemble",None,None,None,None,local/"responses.json",signed_path))
    reject("wrong-approval",lambda:D.execute_approved(case,"0"*193,"assemble",None,None,None,None,local/"responses.json",local/"wrong.json",crypto=crypto))
    # Test actual protected assembly and cryptographic readback; no submission.
    assembled=local/"desktop-assembled.json";receipt=local/"desktop-receipt-fr.html"
    assert D.execute_approved(case,approved,"assemble",None,None,None,None,local/"responses.json",assembled,crypto=crypto,receipt_card=receipt,lang="fr")
    assert loads(assembled.read_bytes())==genesis and assembled.stat().st_mode&0o777==0o600
    assert approved in receipt.read_text() and password not in receipt.read_text()
    recovered_card=local/"recovered.html"
    assert D.main(["--case",str(case),"--lang","en","--action","readback","--readback-kind","assemble","--responses",str(local/"responses.json"),"--output",str(assembled),"--receipt-card",str(recovered_card)])==0
    assert approved in recovered_card.read_text() and password not in recovered_card.read_text()
    bad=local/"bad.json";bad.write_bytes(canonical({**m,"command":"ignored"}))
    reject("manifest-command",lambda:D.case_manifest(bad))
    link=local/"link.json";link.symlink_to(local/"review.json")
    reject("symlink-input",lambda:D.read(link))
    changed=deepcopy(review);changed["authority"]="authorized";(local/"review.json").write_bytes(canonical(changed))
    reject("altered-after-review",lambda:D.execute_approved(case,approved,"assemble",None,None,None,None,local/"responses.json",local/"changed.json",crypto=crypto))
    (local/"review.json").write_bytes(canonical(review))
    # Actual TTY signer path using only generated disposable fixture credentials.
    signedrole=local/"desktop-role.json"
    pid,fd=pty.fork()
    if pid==0:
        try:
            ok=D.execute_approved(case,approved,"sign",FOUNDER,rmap[FOUNDER],Path(temp),FOUNDER,None,signedrole,crypto=crypto)
            os._exit(0 if ok else 2)
        except BaseException:os._exit(2)
    received=b"";sent=False;deadline=time.monotonic()+120
    try:
        while time.monotonic()<deadline:
            ready,_,_=select.select([fd],[],[],0.5)
            if ready:
                try: chunk=os.read(fd,65536)
                except OSError:break
                if not chunk:break
                received+=chunk
                if not sent and b"vault passphrase" in received:
                    os.write(fd,password.encode()+b"\n");sent=True
            done,status=os.waitpid(pid,os.WNOHANG)
            if done:break
        else:
            os.kill(pid,signal.SIGKILL);raise AssertionError("protected TTY did not complete")
        try:done,status=os.waitpid(pid,0)
        except ChildProcessError:pass
    finally:os.close(fd)
    assert sent and os.WIFEXITED(status) and os.WEXITSTATUS(status)==0
    assert password.encode() not in received and signedrole.stat().st_mode&0o777==0o600
    with D.verified_case(case,crypto) as session:
        assert D.verify_output(session,"sign",signedrole,FOUNDER,rmap[FOUNDER],None)
        corrupt=loads(signedrole.read_bytes());corrupt["purpose"]="funding-assent"
        tampered=local/"tampered-output.json";D.write_private(tampered,canonical(corrupt))
        reject("tampered-readback",lambda:D.verify_output(session,"sign",tampered,FOUNDER,rmap[FOUNDER],None))
    # Actual browser reads read-only owner-local review and receipt; no scripts, forms or network.
    assert BROWSER, "CHROMIUM_BIN must identify independently authenticated Chrome"
    from playwright.sync_api import sync_playwright
    with sync_playwright() as playwright:
        browser=playwright.chromium.launch(executable_path=BROWSER,args=["--no-sandbox"])
        page=browser.new_page(viewport={"width":390,"height":844})
        requests=[];page.on("request",lambda req:requests.append(req.url))
        for path,lang,copy in ((en,"en","Exact native review independently reproduced locally"),(fr,"fr","Demande native exacte reproduite"),(receipt,"fr","Sortie locale détachée vérifiée")):
            page.goto(path.as_uri())
            assert page.locator("html").get_attribute("lang")==lang
            assert copy in page.locator("body").inner_text()
            assert page.locator("form,button,script,input,iframe").count()==0
            assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        assert all(url.startswith("file:") for url in requests)
        print("Actual Chrome "+browser.version+" · bilingual graphical review + verified receipt, mobile layout, zero nonlocal requests PASS")
        browser.close()
    assert len(extra)==8,extra
    print("PASS: owner-only graphical cards, exact native assembly readback, actual protected TTY role signing with disposable vault, "+str(len(extra))+" additional refusal controls. No network/submission.")
    seal=SealingFixture(StandardNativeLedger(genesis,crypto),validators,keys)
    ledger=seal.ledger;head=state_head(ledger)
    terms=dict(lot="test-award",purpose="ECOSYSTEM",recipient=PAYEE,payer=PAYER,gross=1000,max_residual=300,
        evidence=evidence,basis="independently-justified-discretionary-TEST-award",necessity=digest("synthetic-necessity","test only"))
    award_draft=draft("award","test-award",1000)
    review=R.later(award_draft,ledger,terms,expected_head=head,source_pins=pins);approved=P.confirmation(review)
    rmap=P.later_roles(ledger,review["body"])
    def sign(role,*,purpose=None):
        return P.sign_later(review,award_draft,seal.ledger,terms,expected_head=head,source_pins=pins,approved=approved,
            role=role,purpose=purpose or rmap[role],vault=vault,name=role,passphrase=password)
    roles2=[OP,FOUNDER,PAYER,PAYEE,*reviewers[:3]]
    responses=[sign(role) for role in roles2]
    def assemble(responses):
        return P.assemble_later(review,award_draft,seal.ledger,terms,expected_head=head,source_pins=pins,approved=approved,responses=responses)
    refuse("missing-founder-assent",lambda:assemble([r for r in responses if r["role"]!=FOUNDER]))
    refuse("missing-review",lambda:assemble([r for r in responses if r["role"]!=reviewers[0]]))
    changed=deepcopy(responses);changed[0]["review"]="0"*193;refuse("altered-review-receipt",lambda:assemble(changed))
    changed=deepcopy(responses);name=next(iter(changed[0]["signatures"]));v=changed[0]["signatures"][name]
    changed[0]["signatures"][name]=("A" if v[0]!="A" else "B")+v[1:];refuse("invalid-crypto",lambda:assemble(changed))
    item=assemble(responses)
    # Separate existing-chain award review: exact H0 readback and detached responses.
    laterdir=local/"later";laterdir.mkdir(mode=0o700)
    seals=laterdir/"seals";seals.mkdir(mode=0o700)
    for name,record in (("review",review),("draft",award_draft),("genesis",genesis),("source-pins",pins),("terms",terms),("head",head),("responses",responses)):
        (laterdir/f"{name}.json").write_bytes(canonical(record))
    latercase=laterdir/"case.json"
    lm=dict(schema=D.SCHEMA,mode="later",seals=str(seals))
    for f in ("review","draft","genesis","source_pins","terms","head"):lm[f]=str(laterdir/(f.replace("_","-")+".json"))
    latercase.write_bytes(canonical(lm))
    latercard=laterdir/"readback-en.html"
    assert D.main(["--case",str(latercase),"--lang","en","--action","card","--output",str(latercard)])==0
    assert "Discretionary TEST award" in latercard.read_text() and approved in latercard.read_text()
    laterout=laterdir/"assembled.json"
    assert D.execute_approved(latercase,approved,"assemble",None,None,None,None,laterdir/"responses.json",laterout,crypto=crypto)
    assert loads(laterout.read_bytes())==item
    item=loads(laterout.read_bytes())
    print("PASS: existing-chain graphical award review and exact protected native assembly; next H1 independently certified readback follows.")
    refuse("ordinary-wallet-kind-refused",lambda:custody.prepare_request(ledger,S.KIND,OP,item["body"]["payload"],valid_for=1))
    seal.include(item)
    refuse("expired-or-stale-request",lambda:sign(FOUNDER))
    refuse("duplicate-submission-preview",lambda:seal.ledger.prepare_block([item]))
    current=state_head(seal.ledger);expected=seal.ledger.state[S.FIELD]["awards"]["test-award"]
    assert expected["matched"]==700 and expected["net"]==300
    assert seal.ledger.state["accounts"][PAYEE]["balance"]==1000
    assert seal.ledger.state["accounts"][PERSONAL]["balance"]==S.OPEN
    history=NativeHistory(genesis,current["chain_id"],lambda h:seal.seals[h-1])
    try:
        replay,_=history.advance(current["height"],current["block_id"]);assert state_head(replay)==current
        assert replay.state[S.FIELD]["awards"]==seal.ledger.state[S.FIELD]["awards"]
    finally:history.close()
print("PASS: encrypted local distinct TEST vaults, exact reviewed prior opening, native award approval and independent certified H1 replay, 12 refusal controls, ordinary wallet refusal preserved. Local CLI inspect and owner-only assembly readback PASS. No secrets exported.")
assert len(refusals)==12, len(refusals)
