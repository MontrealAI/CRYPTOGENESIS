"""Separate protected local TEST-only strategic approval path.

No browser exposure, arbitrary message signing, production authority or network
submission. Every detached role response is bound to a separately reproduced
unsigned review packet. The ordinary native account wallet remains unchanged.
"""
from copy import deepcopy
from cryptogenesis import strategic_allocation_research as S,ledger as L,wallet
from cryptogenesis.codec import canonical,digest
from qualification import strategic_control_review as R

RECEIPT="sovereign.private-strategic-test-role-approval.v1"

def confirmation(packet):
    return digest("private-strategic-protected-review",packet)

def check_review(reviewed,reproduced,approved):
    R.verify_exact(reviewed,reproduced)
    R.require(approved==confirmation(reproduced),"explicit independently reproduced review commitment required")
    return approved

def prior_roles(genesis,inst):
    roles={inst["founder"]:"founder-strategic-assent",inst["personal"]:"personal-opening-consent",
           inst["operator"]:"executor-opening-consent"}
    for names,purpose in ((inst["reviewers"],"independent-review"),(genesis["validators"],"validator-opening-consent"),
                          ({row["recipient"] for row in inst["opening"]},"opening-recipient-consent")):
        for name in names:
            R.require(name not in roles,"distinct prior role identities")
            roles[name]=purpose
    return roles

def later_roles(ledger,body):
    inst=ledger.genesis[S.FIELD]["instrument"];m=ledger.state[S.FIELD]
    d=body["payload"]["input"]
    roles={inst["operator"]:"operator-execution",inst["founder"]:"founder-strategic-assent",
           d["recipient"]:"recipient-assent",d["payer"]:"funding-assent"}
    for names,purpose in ((inst["reviewers"],"independent-review"),
                          (m["appointed"] if m["retired_at"] is not None else [],"governor-approval")):
        for name in names:
            R.require(name not in roles,"distinct native role identities")
            roles[name]=purpose
    return roles

def _response(*,ledger,roles,role,purpose,review_id,transcript,vault,name,passphrase):
    R.require(roles.get(role)==purpose,"role and purpose not enrolled for this exact TEST decision")
    policy=S._role_policy(ledger.genesis,ledger.state,role)
    keys=vault._unlock(name,passphrase)  # an existing local encrypted vault, never a browser input
    try:
        R.require({k:v.public_key for k,v in keys.items()}==policy["keys"],"vault is not the enrolled role policy")
        signatures=wallet.sign_message(ledger.crypto,keys,transcript,
            retired=ledger.state["retired_families"],policy=policy)
        ledger._authorize(policy,signatures,transcript,ledger.state["retired_families"],all_keys=True)
    finally:
        keys.clear()
    return {"schema":RECEIPT,"review":review_id,"role":role,"purpose":purpose,"signatures":signatures}

def _responses(*,ledger,roles,review_id,transcript,responses):
    R.require(type(responses) is list,"bounded detached responses required")
    records={}
    for r in responses:
        L._object(r,{"schema","review","role","purpose","signatures"},"detached TEST role approval")
        role=r["role"]
        R.require(r["schema"]==RECEIPT and r["review"]==review_id and roles.get(role)==r["purpose"]
            and role not in records,"unexpected, conflicting or duplicate role response")
        policy=S._role_policy(ledger.genesis,ledger.state,role)
        ledger._authorize(policy,r["signatures"],transcript,ledger.state["retired_families"],all_keys=True)
        records[role]=r["signatures"]
    return records

def _prior_policy(genesis,role,crypto):
    policy=(genesis["validators"].get(role) if role in genesis["validators"] else genesis["accounts"].get(role,{}).get("policy"))
    L._object(policy,{"version","threshold","keys"},"prior role policy")
    R.require(policy["version"]==1 and policy["threshold"]==2 and set(policy["keys"])==set(L.PQ_ONLY_ALGORITHMS)
        and all(crypto.validate_public_key(k,v) for k,v in policy["keys"].items()),"invalid prior dual-PQ role policy")
    return policy

def _verify_prior(genesis,role,signatures,transcript,crypto):
    policy=_prior_policy(genesis,role,crypto)
    R.require(type(signatures) is dict and set(signatures)==set(policy["keys"]) and
        all(crypto.verify(k,policy["keys"][k],sig,transcript) for k,sig in signatures.items()),"invalid exact prior signatures")

def sign_opening(reviewed,draft,genesis,roles,rows,*,expected_genesis_sha256,source_pins,
                 approved,role,purpose,vault,name,passphrase,crypto):
    fresh=R.opening(draft,genesis,roles,rows,expected_genesis_sha256=expected_genesis_sha256,source_pins=source_pins)
    review_id=check_review(reviewed,fresh,approved)
    inst=fresh["body"]
    R.require(prior_roles(genesis,inst).get(role)==purpose,"role and purpose not enrolled in prior proposal")
    policy=_prior_policy(genesis,role,crypto)
    all_keys=[(k,v) for who in prior_roles(genesis,inst) for k,v in _prior_policy(genesis,who,crypto)["keys"].items()]
    R.require(len(all_keys)==len(set(all_keys)),"prior role public keys are not distinct")
    keys=vault._unlock(name,passphrase)
    try:
        R.require({k:v.public_key for k,v in keys.items()}==policy["keys"],"vault is not the proposed role policy")
        signatures=wallet.sign_message(crypto,keys,S.prior_message(inst),policy=policy)
        _verify_prior(genesis,role,signatures,S.prior_message(inst),crypto)
    finally:
        keys.clear()
    return {"schema":RECEIPT,"review":review_id,"role":role,"purpose":purpose,"signatures":signatures}

def assemble_opening(reviewed,draft,genesis,roles,rows,*,expected_genesis_sha256,source_pins,approved,responses,crypto):
    from qualification.unified_rules import StandardNativeLedger
    fresh=R.opening(draft,genesis,roles,rows,expected_genesis_sha256=expected_genesis_sha256,source_pins=source_pins)
    review_id=check_review(reviewed,fresh,approved)
    inst=fresh["body"];expected=prior_roles(genesis,inst);signatures={}
    R.require(type(responses) is list,"detached TEST role responses required")
    for r in responses:
        L._object(r,{"schema","review","role","purpose","signatures"},"prior detached TEST role approval")
        role=r["role"]
        R.require(r["schema"]==RECEIPT and r["review"]==review_id and expected.get(role)==r["purpose"]
            and role not in signatures,"unexpected, conflicting or duplicate role response")
        _verify_prior(genesis,role,r["signatures"],S.prior_message(inst),crypto)
        signatures[role]=r["signatures"]
    result=deepcopy(genesis);result[S.FIELD]={"instrument":inst,"signatures":signatures}
    # Do not construct a fake unsigned Ledger: native admission is performed
    # only on this exact complete signed prior instrument.
    StandardNativeLedger(result,crypto)
    return result

def sign_later(reviewed,draft,ledger,terms,*,expected_head,source_pins,approved,
               role,purpose,vault,name,passphrase):
    fresh=R.later(draft,ledger,terms,expected_head=expected_head,source_pins=source_pins)
    review_id=check_review(reviewed,fresh,approved)
    body=fresh["body"]
    return _response(ledger=ledger,roles=later_roles(ledger,body),role=role,purpose=purpose,
        review_id=review_id,transcript=L.tx_message(body),vault=vault,name=name,passphrase=passphrase)

def assemble_later(reviewed,draft,ledger,terms,*,expected_head,source_pins,approved,responses):
    fresh=R.later(draft,ledger,terms,expected_head=expected_head,source_pins=source_pins)
    review_id=check_review(reviewed,fresh,approved);body=fresh["body"]
    signatures=_responses(ledger=ledger,roles=later_roles(ledger,body),review_id=review_id,
        transcript=L.tx_message(body),responses=responses)
    R.require(body["actor"] in signatures,"executor response missing")
    envelope=L.envelope(body,signatures.pop(body["actor"]),approvals=signatures)
    # No submission: native block preparation independently checks approval quorum,
    # canonical request, expiry, exact current tip and policy and all monetary rules.
    before=ledger.state_commitment()
    ledger.prepare_block([envelope])
    R.require(ledger.state_commitment()==before,"native preview mutated state")
    return envelope

def main(argv=None):
    """Local sealed TEST workflow entry point. Passphrase is never accepted as an argument."""
    from argparse import ArgumentParser
    from getpass import getpass
    from pathlib import Path
    import os,stat,sys
    from cryptogenesis.codec import loads,MAX_BYTES
    from cryptogenesis.wallet_sdk import Vault
    from qualification.native_history import NativeHistory
    from qualification.unified_network import StandardCrypto

    def read(path):
        p=Path(path)
        R.require(not p.is_symlink(),"symlink input refused")
        with os.fdopen(os.open(p,os.O_RDONLY|getattr(os,"O_NOFOLLOW",0)|getattr(os,"O_NONBLOCK",0)),"rb") as f:
            info=os.fstat(f.fileno())
            R.require(stat.S_ISREG(info.st_mode) and info.st_size<=MAX_BYTES,"invalid bounded local input")
            return loads(f.read(MAX_BYTES+1))
    def write(path,record):
        p=Path(path);parent=p.parent
        info=parent.stat()
        R.require(parent.resolve()==parent.absolute() and stat.S_ISDIR(info.st_mode) and info.st_uid==os.getuid()
            and not info.st_mode&0o077,"owner-only output directory required")
        # Never overwrite a previous detached role response or native package.
        fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_NOFOLLOW",0),0o600)
        try:
            with os.fdopen(fd,"wb") as f:
                f.write(canonical(record)+b"\n");f.flush();os.fsync(f.fileno())
        except BaseException:
            try:p.unlink()
            except OSError:pass
            raise

    parser=ArgumentParser(description=__doc__)
    parser.add_argument("operation",choices=("inspect","sign","assemble"))
    parser.add_argument("mode",choices=("opening","later"))
    for flag in ("review","draft","genesis","source-pins","terms"):
        parser.add_argument("--"+flag,type=Path,required=True)
    parser.add_argument("--roles",type=Path);parser.add_argument("--genesis-sha256")
    parser.add_argument("--head",type=Path);parser.add_argument("--seals",type=Path)
    parser.add_argument("--role");parser.add_argument("--purpose");parser.add_argument("--vault",type=Path)
    parser.add_argument("--name");parser.add_argument("--approved");parser.add_argument("--output",type=Path)
    parser.add_argument("--responses",type=Path)
    args=parser.parse_args(argv);history=None
    try:
        reviewed,draft,genesis,pins,terms=map(read,(args.review,args.draft,args.genesis,args.source_pins,args.terms))
        crypto=StandardCrypto()
        if args.mode=="opening":
            R.require(args.roles and args.genesis_sha256 and not args.head and not args.seals,"opening context incomplete")
            roles=read(args.roles)
            kwargs=dict(expected_genesis_sha256=args.genesis_sha256,source_pins=pins)
            reproduced=R.opening(draft,genesis,roles,terms,**kwargs)
            approved_roles=prior_roles(genesis,reproduced["body"])
            context=[reviewed,draft,genesis,roles,terms]
            sign_fn=sign_opening;assemble_fn=assemble_opening
            kwargs["crypto"]=crypto
        else:
            R.require(args.head and args.seals and not args.roles and not args.genesis_sha256,"certified head context incomplete")
            head=read(args.head)
            history=NativeHistory(genesis,head["chain_id"],lambda h:read(args.seals/f"seal-{h}.json"),backend=crypto)
            ledger,_=history.advance(head["height"],head["block_id"])
            kwargs=dict(expected_head=head,source_pins=pins)
            reproduced=R.later(draft,ledger,terms,**kwargs)
            approved_roles=later_roles(ledger,reproduced["body"])
            context=[reviewed,draft,ledger,terms];sign_fn=sign_later;assemble_fn=assemble_later
        R.verify_exact(reviewed,reproduced)
        identifier=confirmation(reproduced)
        if args.operation=="inspect":
            # The exact review remains in the local review file. Print only the confirmation commitment.
            print("EXACT TEST REVIEW | unsigned | confirmation "+identifier)
            return 0
        R.require(args.approved==identifier and args.output,"explicit approved exact review and new private output required")
        if args.operation=="sign":
            R.require(args.role and approved_roles.get(args.role)==args.purpose and args.vault and args.name,
                "unqualified local signer role")
            R.require(sys.stdin.isatty() and sys.stderr.isatty(),"protected local interactive terminal required")
            password=getpass("Local encrypted TEST vault passphrase (not recorded): ")
            try:
                receipt=sign_fn(*context,**kwargs,approved=args.approved,role=args.role,purpose=args.purpose,
                    vault=Vault(args.vault,crypto),name=args.name,passphrase=password)
            finally:password=None
            write(args.output,receipt)
            print("TEST ROLE RESPONSE | local detached receipt saved | no submission")
        else:
            R.require(args.responses,"detached responses file required")
            signed=assemble_fn(*context,**kwargs,approved=args.approved,responses=read(args.responses))
            write(args.output,signed)
            print("TEST ASSEMBLY VERIFIED | local exact native package saved | no submission")
        return 0
    except (ValueError,OSError,KeyError,TypeError):
        parser.exit(2,"HOLD | exact review, role, source, authority or local custody rejected\n")
    finally:
        if history is not None:history.close()

if __name__=="__main__":
    main()
