"""Private unsigned TEST native review adapter; never signs or submits.

Input state and source must be independently pinned. The generated packet is
not a native wallet signing request or an authorization. No proof of legal
authority or production activation is represented.
"""
from hashlib import sha256
from copy import deepcopy
from cryptogenesis.codec import canonical, digest
from cryptogenesis import ledger as L
from cryptogenesis import strategic_allocation_research as S

DRAFT="sovereign.private-strategic-research-draft.v1"
REVIEW="sovereign.private-strategic-native-review.v1"
BASE="28dfd9c3105380e664f02aea4174e08075b7a060"

def require(value,message):
    if not value:
        raise ValueError(message)

def exact(draft):
    L._object(draft,{"schema","authority","network","editor_source_revision","constitutional_basis",
        "timing","purpose_reference","scope_reference","evidence_reference","optional_atoms",
        "fixed_personal_atoms","lifetime_ceiling_atoms","rights","funding","native_request","production_activation"},
        "private unsigned research draft")
    require(draft["schema"]==DRAFT and draft["authority"]=="none" and draft["network"]=="synthetic-TEST-only"
        and draft["editor_source_revision"]==BASE and draft["constitutional_basis"]=="separate-unadopted-research-alternative"
        and draft["rights"]=="unverified" and draft["native_request"] is False and draft["production_activation"] is False,
        "draft is outside the unadopted TEST profile")
    require(draft["fixed_personal_atoms"]==str(S.OPEN) and draft["lifetime_ceiling_atoms"]==str(S.LIMIT),
        "protected numerical invariant differs")
    require(type(draft["optional_atoms"]) is str and draft["optional_atoms"].isascii()
        and draft["optional_atoms"].isdecimal() and len(draft["optional_atoms"])<=19,
        "invalid exact atoms")
    amount=int(draft["optional_atoms"])
    require(str(amount)==draft["optional_atoms"] and 0<=amount<=S.LIMIT-S.OPEN,"illustrative ceiling exceeded")
    L._identifier(draft["purpose_reference"],"eligible purpose")
    L._identifier(draft["scope_reference"],"exact lot")
    S._commit(draft["evidence_reference"])
    require(draft["timing"] in ("opening","service","award"),"unknown draft timing")
    require(draft["purpose_reference"] in S.CAP,"purpose not in candidate instrument")
    return amount

def pinned_sources(source_pins):
    require(type(source_pins) is dict and source_pins==S.pins(),"candidate source is not independently pinned")

def packet(draft,body,transcript,source_pins,context):
    return {"schema":REVIEW,"authority":"none","status":"unsigned-body-reviewed-not-authorized",
        "native_wallet_signing":False,"production_activation":False,"draft_commitment":digest("private-strategic-draft",draft),
        "source_pins":source_pins,"context":context,"body":body,
        "native_transcript_sha256":sha256(transcript).hexdigest()}

def opening(draft,genesis,roles,rows,*,expected_genesis_sha256,source_pins):
    """Prepare exact native prior instrument only, with no signatures or state writes."""
    amount=exact(draft);pinned_sources(source_pins)
    require(draft["timing"]=="opening" and S.FIELD not in genesis,"new unsigned TEST opening candidate required")
    require(sha256(canonical(genesis)).hexdigest()==expected_genesis_sha256,"independent base Genesis pin mismatch")
    require(genesis.get("native_asset")=={"symbol":"TEST","decimals":9}
        and genesis.get("round_protocol")==L.SUSTAINED_ROUND_PROFILE
        and genesis.get("launch_profile")==L.PQ_ONLY_LAUNCH_PROFILE,
        "native sustained dual-PQ valueless TEST required")
    require(not {"financial_authority","founder_authority","potential_research","test_federation","omega_reserve",
        "omega_treasury","monetary_constitution","governors","native_compute","valueless_profile_progression",
        "continuity_test","opening_continuity"}.intersection(genesis),"conflicting opening profile")
    L._object(roles,{"founder","personal","operator","reviewers","candidates","through"},"separately supplied role inputs")
    L._integer(roles["through"],1,label="proposed prior mandate expiry")
    names=[roles["founder"],roles["personal"],roles["operator"],*roles["reviewers"],*roles["candidates"]]
    require(len(roles["reviewers"]) in (4,7) and len(roles["candidates"]) in (4,7)
        and len(set(names))==len(names) and set(names)<=genesis["accounts"].keys()
        and not set(names)&genesis["validators"].keys(),"distinct qualified role shape")
    require(type(rows) is list and len(rows)==(1 if amount else 0),"draft only represents one optional opening line")
    funded={roles["personal"]:S.OPEN}
    for row in rows:
        L._object(row,{"lot","purpose","recipient","atoms","justification","evidence"},"exact opening row")
        require(row["lot"]==draft["scope_reference"] and row["purpose"]==draft["purpose_reference"]
            and row["evidence"]==draft["evidence_reference"] and row["atoms"]==amount
            and row["justification"]=="reviewed-opening-TEST-only","native row differs from reviewed draft")
        require(row["recipient"] in genesis["accounts"] and row["recipient"] not in names
            and row["recipient"] not in genesis["validators"],"ineligible opening role")
        require(amount<=S.CAP[row["purpose"]],"purpose ceiling exceeded")
        funded[row["recipient"]]=amount
    require({k:v["balance"] for k,v in genesis["accounts"].items() if v["balance"]}==funded,
        "actual proposed balances differ from exact reviewed amount")
    inst=S.opening_record(genesis,opening=rows,**roles)
    return packet(draft,inst,S.prior_message(inst),source_pins,
        {"kind":"proposed-opening","genesis_sha256":expected_genesis_sha256,"prior_signed":False,
         "opening_rows":len(rows),"native_validation":"unsigned prior instrument; native consensus approvals not supplied"})

def later(draft,ledger,terms,*,expected_head,source_pins):
    """Review service or award against already independently replayed TEST state."""
    amount=exact(draft);pinned_sources(source_pins)
    from qualification.checkpoint_sync import state_head
    require(state_head(ledger)==expected_head,"independent certified head mismatch")
    require(ledger.genesis.get("native_asset")=={"symbol":"TEST","decimals":9}
        and S.FIELD in ledger.genesis and ledger.genesis[S.FIELD]["instrument"]["source_sha256"]==source_pins,
        "verified strategic TEST instrument required")
    inst=ledger.genesis[S.FIELD]["instrument"];m=ledger.state[S.FIELD]
    action={"service":"reserve","award":"award"}.get(draft["timing"]);require(action is not None,"not a post-Genesis draft")
    fields={"lot","purpose","recipient","payer","gross","max_residual","evidence"}
    fields|={"menu"} if action=="reserve" else {"basis","necessity"}
    L._object(terms,fields,"exact native proposal terms")
    require(type(terms["gross"]) is int and terms["gross"]>0 and terms["gross"]==amount
        and terms["lot"]==draft["scope_reference"] and terms["purpose"]==draft["purpose_reference"]
        and terms["evidence"]==draft["evidence_reference"],"native terms differ from reviewed draft")
    if action=="reserve":
        L._object(draft["funding"],{"source_reference","illustrative_matched_atoms","illustrative_unmatched_max_atoms"},
            "service funding preview")
        menu=S._terms(terms)
    else:
        require(terms["basis"]=="independently-justified-discretionary-TEST-award","not exact award basis")
        S._commit(terms["necessity"])
        # A source without native award transition must fail closed.
        require(callable(getattr(S,"_award_terms",None)),"native award profile not implemented")
        S._award_terms(terms)
    require(terms["lot"] not in m["claims"] and terms["lot"] not in m.get("awards",{}) and terms["lot"] not in {x["lot"] for x in m["opening"]},"lot already used")
    payee,payer=terms["recipient"],terms["payer"]
    restricted={inst["founder"],inst["personal"],inst["operator"],*inst["reviewers"],*inst["candidates"]}
    require(payee in ledger.state["accounts"] and payer in ledger.state["accounts"] and payee!=payer
        and not {payer,payee}&restricted,"recipient or source role is ineligible")
    gross=terms["gross"];matched=min(gross,ledger.state["accounts"][payer]["balance"]);net=gross-matched
    L._integer(terms["max_residual"],0,gross,"maximum residual")
    require(net<=terms["max_residual"],"residual exceeds proposed maximum")
    if action=="reserve":
        require(draft["funding"]["source_reference"]==payer and draft["funding"]["illustrative_matched_atoms"]==str(matched)
            and draft["funding"]["illustrative_unmatched_max_atoms"]==str(net),"illustrative funding differs from actual pinned state")
        best=min(menu.values(),key=lambda x:(-x["lower"],x["atoms"],x["id"]))
        require(best["atoms"]==net and (not net or best["lower"]>max(x["upper"] for x in menu.values() if not x["atoms"])),
            "native service necessity comparison not established")
    p=terms["purpose"]
    require(m["issued"][p]+m["reserved"][p]+net<=S.CAP[p] and m["exposure"][p]+gross<=S.CAP[p]
        and S.OPEN+sum(m["issued"].values())+sum(m["reserved"].values())+net<=S.LIMIT,"purpose or lifetime ceiling")
    height=ledger.height+1
    if m["retired_at"] is None:
        require(height<=inst["through"] and len(m["appointed"])<S.quorum(inst["candidates"]),"founding mandate ended")
        authority_stage="prior-mandate-boundary-only"
    else:
        require(len(m["appointed"])>=S.quorum(inst["candidates"]),"operative Governor quorum absent")
        authority_stage="ordinary-quorum-required"
    body=ledger.transaction(S.KIND,inst["operator"],{"action":action,"parent":ledger.tip,"height":height,"input":deepcopy(terms)},valid_for=1)
    return packet(draft,body,L.tx_message(body),source_pins,
        {"kind":action,"head":expected_head,"matched_atoms":str(matched),"residual_atoms":str(net),
         "authority_stage":authority_stage,"approvals_verified":False,
         "native_validation":"exact unsigned body; all native approval signatures and independent verification remain required"})

def verify_exact(expected,reproduced):
    """Compare two independently reproduced local review packets; no signature check."""
    require(canonical(expected)==canonical(reproduced),"review packet or exact unsigned transcript differs")
    return {"match":True,"authority":"none","signed":False,"activation":False}

def main(argv=None):
    """Operator-side local readback; never prompts the Founder for keys."""
    import argparse
    import os
    import stat
    from pathlib import Path
    from cryptogenesis.codec import loads, MAX_BYTES
    from qualification.native_history import NativeHistory

    def read(path):
        path=Path(path)
        # Do not follow symlinks or accept devices/pipes. Only exact bounded source bytes.
        with os.fdopen(os.open(path,os.O_RDONLY|getattr(os,"O_NOFOLLOW",0)|getattr(os,"O_NONBLOCK",0)),"rb") as handle:
            info=os.fstat(handle.fileno())
            require(stat.S_ISREG(info.st_mode) and not path.is_symlink() and info.st_size<=MAX_BYTES,
                    "invalid bounded public-evidence input")
            return loads(handle.read(MAX_BYTES+1))
    def write(path,record):
        path=Path(path);parent=path.parent
        info=parent.stat()
        require(parent.resolve()==parent.absolute() and stat.S_ISDIR(info.st_mode)
            and info.st_uid==os.getuid() and not info.st_mode&0o077,"use an owner-only output directory")
        flags=os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,"O_NOFOLLOW",0)
        fd=os.open(path,flags,0o600)
        try:
            with os.fdopen(fd,"wb") as handle:
                handle.write(canonical(record)+b"\n")
                handle.flush();os.fsync(handle.fileno())
        except BaseException:
            try:path.unlink()
            except OSError:pass
            raise

    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=("opening","later"))
    for name in ("draft","source-pins","genesis","terms"):
        parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--roles",type=Path)
    parser.add_argument("--genesis-sha256")
    parser.add_argument("--head",type=Path,help="independently retained certified head")
    parser.add_argument("--seals",type=Path,help="directory of exact seal-HEIGHT.json records")
    result=parser.add_mutually_exclusive_group(required=True)
    result.add_argument("--output",type=Path)
    result.add_argument("--verify-expected",type=Path)
    a=parser.parse_args(argv)
    try:
        draft,pins,genesis,terms=map(read,(a.draft,a.source_pins,a.genesis,a.terms))
        if a.mode=="opening":
            require(a.roles and a.genesis_sha256 and not a.head and not a.seals,"opening requires exact base pin and roles")
            record=opening(draft,genesis,read(a.roles),terms,expected_genesis_sha256=a.genesis_sha256,source_pins=pins)
        else:
            require(a.head and a.seals and not a.roles and not a.genesis_sha256,"later requires exact certified head and sealed history")
            head=read(a.head)
            history=NativeHistory(genesis,head["chain_id"],lambda h:read(a.seals/f"seal-{h}.json"))
            try:
                l,_=history.advance(head["height"],head["block_id"])
                record=later(draft,l,terms,expected_head=head,source_pins=pins)
            finally:history.close()
        if a.verify_expected:
            verify_exact(read(a.verify_expected),record)
            print("MATCH | unsigned native review only | no authorization")
        else:
            write(a.output,record)
            print("REVIEW | unsigned native body only | no authorization")
        return 0
    except (ValueError,OSError,KeyError,TypeError):
        # Avoid echoing private proposal fields or user paths into console logs.
        parser.exit(2,"HOLD | review inputs, independent pins, or source rejected\n")

if __name__=="__main__":
    main()
