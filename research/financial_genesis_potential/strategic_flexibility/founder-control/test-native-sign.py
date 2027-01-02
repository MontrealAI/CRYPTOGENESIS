"""Disposable encrypted-vault TEST multi-role approvals; no real credentials or network."""
import importlib.util,sys
from pathlib import Path
from tempfile import TemporaryDirectory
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
