"""Narrow C1-derived sustained native TEST profile; no production or old-origin migration.
Closed SEC/ECO/AB book and approval roles reproduce the finite research assumptions.
"""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from . import ledger as L
from .codec import canonical,digest
from .necessity_decay_policy import atom_floor,verified_progress,screen
FIELD="potential_research"
KIND="potential_test_action"
PROFILE="c1-native-valueless-decay-research-v2"
OVERRIDE_C1="1b4c453e42779427ed5dc53d8b64a652309307175f875827612ba15246de795e"
DECAY_SOURCE="4e2a74fc414ec1ad0fdbbf17cc918f2e1590851f817d199d9211fe47038fb5ee"
DECAY={"optional_refs":["ECO"],"base_atoms":6000,"half_life":1,"designation":"voluntary-optional fixture only; not adopted"}
SOURCE="43df207c62995d425a8c4234cb5db8ed96df7896"
C1="0a6697140fe7b98aae893323f7dea4bdc98753607d1187fb73640bdce9294cbe"
OPEN=52_200_000*10**9
CAP={n:v*10**9 for n,v in zip(["FRONTIER","SECURITY","ECOSYSTEM","TREASURY"],[500_000_000,200_000_000,150_000_000,97_800_000])}
LIMIT=10**18
B_END=13  # Original C1 12 actions plus the native H1 activation; fixture only.
REVIEWERS={"R1","R2","R3","R4"}
ROLES={"F","B","Operator","Supplier","Buyer","Owner","Carrier"}|REVIEWERS
BOOK_SHA="592b48e031a3885d3d6b0282c705841d41aab8021bbd7eb4dd806b36c74f09cb"
BOOK_RAW=b'{"AB": {"delivery": {"differences": [73, 83, 95, 8, 24, 42, 62, 84, 7, 33, 61, 91, 22, 56, 92, 29, 69, 10, 54, 100, 47, 97, 48, 1, 57, 14, 74, 35, 99, 64, 31, 0, 72, 45, 20, 98, 77, 58, 41, 26, 13, 2, 94, 87, 82, 79, 78, 79, 82, 87, 94, 2, 13, 26, 41, 58, 77, 98, 20, 45, 72, 0, 31, 64], "external": "receipt-fixture-AB", "prefix": [73, 156, 251, 259, 283, 325, 387, 471, 478, 511, 572, 663, 685, 741, 833, 862, 931, 941, 995, 1095, 1142, 1239, 1287, 1288, 1345, 1359, 1433, 1468, 1567, 1631, 1662, 1662, 1734, 1779, 1799, 1897, 1974, 2032, 2073, 2099, 2112, 2114, 2208, 2295, 2377, 2456, 2534, 2613, 2695, 2782, 2876, 2878, 2891, 2917, 2958, 3016, 3093, 3191, 3211, 3256, 3328, 3328, 3359, 3423], "ref": "AB", "source": [73, 83, 95, 8, 24, 42, 62, 84, 7, 33, 61, 91, 22, 56, 92, 29, 69, 10, 54, 100, 47, 97, 48, 1, 57, 14, 74, 35, 99, 64, 31, 0, 72, 45, 20, 98, 77, 58, 41, 26, 13, 2, 94, 87, 82, 79, 78, 79, 82, 87, 94, 2, 13, 26, 41, 58, 77, 98, 20, 45, 72, 0, 31, 64]}, "order": {"cofunding": "external-fixture-AB", "consents": "no-related-benefit-no-subdivision", "effect": "de174c9e1d143d016faf860bc166c424f46fb045692f6de5a3c020568bb714009c3969f95f50add2f5cf3d76ac8b44d0:4b1e2058f8515b29e6a381ce5058f0997d5c19e436dc7f2a59e3eed5e55ce6b6efd91d23067cdd08421eab86f1d0e666", "escrow": 0, "fee": 0, "fulfilment": "exact-prefix-and-inverse-with-independent-review", "menu": [{"atoms": 0, "id": "decline", "lower": 0, "upper": 0}, {"atoms": 0, "id": "A_cash", "lower": 95, "upper": 105}, {"atoms": 0, "id": "A_bridge", "lower": -32, "upper": -22}, {"atoms": 10000000, "id": "A_jit", "lower": -9, "upper": 1}, {"atoms": 0, "id": "B_cash", "lower": 105, "upper": 115}, {"atoms": 0, "id": "B_bridge", "lower": -22, "upper": -12}, {"atoms": 10000000, "id": "B_jit", "lower": 1, "upper": 11}, {"atoms": 0, "id": "AB_cash_bridge", "lower": 173, "upper": 183}, {"atoms": 10000000, "id": "AB_cash_jit", "lower": 196, "upper": 206}, {"atoms": 10000000, "id": "AB_bridge_jit", "lower": 69, "upper": 79}, {"atoms": 20000000, "id": "AB_jit_jit", "lower": 112, "upper": 122}], "payee": "Supplier", "payer": "Buyer", "priority": "fully-covered", "purpose": "FRONTIER", "ref": "AB", "remedy": "preserve-priority-article10-review-no-unilateral-repricing", "review": "independent-fixture", "risk": "fixed-atoms-only-no-price-guarantee-fixture-external-costs-funded", "timing": "after-certified-earn-and-current-permission", "winner": {"atoms": 10000000, "id": "AB_cash_jit", "lower": 196, "upper": 206}}, "receipt": {"effect": "de174c9e1d143d016faf860bc166c424f46fb045692f6de5a3c020568bb714009c3969f95f50add2f5cf3d76ac8b44d0:4b1e2058f8515b29e6a381ce5058f0997d5c19e436dc7f2a59e3eed5e55ce6b6efd91d23067cdd08421eab86f1d0e666", "original": "4f37c160be91c3dab4a77b6d22b1e2da4af1758ce447f4f93c35fba334414c308c6318b107508b33083c141114b9d490:0ac3fb14bc17b1abdf061a6b99b2032d416ed0302c55d844befa95e7831cddfb1a161e8e50c071bac8875387e6d0756f", "ref": "AB"}}, "ECO": {"delivery": {"differences": [77, 87, 99, 12, 28, 46, 66, 88, 11, 37, 65, 95, 26, 60, 96, 33, 73, 14, 58, 3, 51, 0, 52, 5], "external": "receipt-fixture-ECO", "prefix": [77, 164, 263, 275, 303, 349, 415, 503, 514, 551, 616, 711, 737, 797, 893, 926, 999, 1013, 1071, 1074, 1125, 1125, 1177, 1182], "ref": "ECO", "source": [77, 87, 99, 12, 28, 46, 66, 88, 11, 37, 65, 95, 26, 60, 96, 33, 73, 14, 58, 3, 51, 0, 52, 5]}, "order": {"cofunding": "external-fixture-ECO", "consents": "no-related-benefit-no-subdivision", "effect": "881fa4274f91494870831423d721c6a4a2275f0fded085b01ebca16713c12266b58798c8215487ef0b447baad1da9abe:313ba4e24c3c8925abfcd921ad49356583352f61e90d9e505ede36c14d695f28b91a4869e68202881f8004f6f917dbbe", "escrow": 50, "fee": 0, "fulfilment": "exact-prefix-and-inverse-with-independent-review", "menu": [{"atoms": 0, "id": "decline", "lower": 0, "upper": 0}, {"atoms": 0, "id": "outside", "lower": 50, "upper": 55}, {"atoms": 3000, "id": "verified", "lower": 66, "upper": 72}, {"atoms": 6000, "id": "larger", "lower": 66, "upper": 72}], "payee": "Supplier", "payer": "Buyer", "priority": "fully-covered", "purpose": "ECOSYSTEM", "ref": "ECO", "remedy": "preserve-priority-article10-review-no-unilateral-repricing", "review": "independent-fixture", "risk": "fixed-atoms-only-no-price-guarantee-fixture-external-costs-funded", "timing": "after-certified-earn-and-current-permission", "winner": {"atoms": 3000, "id": "verified", "lower": 66, "upper": 72}}, "receipt": {"effect": "881fa4274f91494870831423d721c6a4a2275f0fded085b01ebca16713c12266b58798c8215487ef0b447baad1da9abe:313ba4e24c3c8925abfcd921ad49356583352f61e90d9e505ede36c14d695f28b91a4869e68202881f8004f6f917dbbe", "original": "94f735ebef1d104de878665d40ec0effdf80959d743c2aca6ca93cb00120afa93b30ac60e9f5446f69ae70f2768320ed:d2363990771e5a6fb3328150fbd9983ab79c5bfe4063e9fbaa0ab505c6d31244272549b34452343dac9648c03d0a45b3", "ref": "ECO"}}, "SEC": {"delivery": {"differences": [91, 0, 12, 26, 42, 60, 80, 1, 25, 51, 79, 8, 40, 74, 9, 47, 87, 28, 72, 17, 65, 14, 66, 19, 75, 32, 92, 53, 16, 82, 49, 18], "external": "receipt-fixture-SEC", "prefix": [91, 91, 103, 129, 171, 231, 311, 312, 337, 388, 467, 475, 515, 589, 598, 645, 732, 760, 832, 849, 914, 928, 994, 1013, 1088, 1120, 1212, 1265, 1281, 1363, 1412, 1430], "ref": "SEC", "source": [91, 0, 12, 26, 42, 60, 80, 1, 25, 51, 79, 8, 40, 74, 9, 47, 87, 28, 72, 17, 65, 14, 66, 19, 75, 32, 92, 53, 16, 82, 49, 18]}, "order": {"cofunding": "external-fixture-SEC", "consents": "no-related-benefit-no-subdivision", "effect": "e28da3e6b8ba28a89d715cb55a05b03ca97583b7a30b515b01fd2260d329b083209925c6b7fd82d0cce450c7cc0a4476:87609edef82066231a1d728347900da1285774ac0d8540b38cf493253bc2e7fe0b87c82d9d8c380aacdce3522b0f3a9e", "escrow": 0, "fee": 0, "fulfilment": "exact-prefix-and-inverse-with-independent-review", "menu": [{"atoms": 0, "id": "decline", "lower": 0, "upper": 0}, {"atoms": 0, "id": "outside", "lower": 50, "upper": 55}, {"atoms": 4000, "id": "verified", "lower": 66, "upper": 72}, {"atoms": 8000, "id": "larger", "lower": 66, "upper": 72}], "payee": "Supplier", "payer": "Buyer", "priority": "fully-covered", "purpose": "SECURITY", "ref": "SEC", "remedy": "preserve-priority-article10-review-no-unilateral-repricing", "review": "independent-fixture", "risk": "fixed-atoms-only-no-price-guarantee-fixture-external-costs-funded", "timing": "after-certified-earn-and-current-permission", "winner": {"atoms": 4000, "id": "verified", "lower": 66, "upper": 72}}, "receipt": {"effect": "e28da3e6b8ba28a89d715cb55a05b03ca97583b7a30b515b01fd2260d329b083209925c6b7fd82d0cce450c7cc0a4476:87609edef82066231a1d728347900da1285774ac0d8540b38cf493253bc2e7fe0b87c82d9d8c380aacdce3522b0f3a9e", "original": "8aaf83d26de3379b9741bd200d5739af04304b3a0f782be08621d9799cb16dc0b5be7beea6fd8917d805835b6ae9f200:2becfd340179b74a81e53441412158938197f51ae9311807fa9957469b1c0d992fac6c6bddcc4fc8821990fc2b78c7a5", "ref": "SEC"}}}\n'
if sha256(BOOK_RAW).hexdigest()!=BOOK_SHA:
    raise RuntimeError("embedded C1 book digest differs")
BOOK=json.loads(BOOK_RAW)
def require(x,m):
    if not x: raise L.LedgerError(m)
def candidate_hashes():
    site=Path(__file__).resolve().parent.parent
    names=["cryptogenesis/potential_research.py","cryptogenesis/necessity_decay_policy.py","cryptogenesis/ledger.py","cryptogenesis/sdk.py",
           "qualification/checkpoint_sync.py","qualification/live_admission.py","qualification/unified_rules.py"]
    hashes={n:sha256((site/n).read_bytes()).hexdigest() for n in names}
    require(hashes["cryptogenesis/necessity_decay_policy.py"]==DECAY_SOURCE,"decay arithmetic source differs")
    return hashes
def policy():
    return {"profile":PROFILE,"source":SOURCE,"candidate_source_sha256":candidate_hashes(),
            "c1_manifest":C1,"c1_optional_override_manifest":OVERRIDE_C1,"decay_policy":deepcopy(DECAY),"closed_book_sha256":BOOK_SHA,
            "opening_atoms":OPEN,"lifetime_cap_atoms":LIMIT,"purpose_caps":deepcopy(CAP),
            "founding_through_height":B_END,"scope":"synthetic TEST role authority; no external consent"}
def configure(genesis,state,total):
    require(genesis[FIELD]==policy(),"unrecognized necessity research enrollment")
    require(genesis.get("native_asset")=={"symbol":"TEST","decimals":9}
            and genesis.get("round_protocol")==L.SUSTAINED_ROUND_PROFILE
            and genesis.get("launch_profile")==L.PQ_ONLY_LAUNCH_PROFILE
            and "governors" in genesis,"necessity TEST requires sustained valueless native rounds")
    require(not {"financial_authority","test_federation","omega_reserve","omega_treasury","monetary_constitution",
                 "founder_authority","contribution_pool","valueless_profile_progression"}.intersection(genesis),
            "incompatible monetary authority")
    require(ROLES<=set(state["accounts"]) and total==OPEN
            and state["accounts"]["Owner"]["balance"]==OPEN,
            "only the personal 52.2M TEST opening is authorized")
    state[FIELD]={"activated":0,"claims":{},"issued":dict.fromkeys(CAP,0),
                  "reserved":dict.fromkeys(CAP,0),"escrow":{},"progress":None,"progress_height":0,"optional_reapproval":None}
def expected_supply(state):
    """Check exact closed-book claims, purpose/lifetime authorization and escrow."""
    m=state[FIELD]
    L._object(m,{"activated","claims","issued","reserved","escrow","progress","progress_height","optional_reapproval"})
    L._integer(m["activated"],0,B_END,"activation")
    require(m["activated"] or not m["claims"],"unactivated monetary effects")
    issued=dict.fromkeys(CAP,0); reserved=dict.fromkeys(CAP,0); escrow={}
    for ref,c in m["claims"].items():
        require(ref in BOOK,"unknown obligation")
        o=BOOK[ref]["order"]; amount=o["winner"]["atoms"]
        L._object(c,{"status","terms","opened","earned","paid"})
        require(c["terms"]==BOOK[ref]["receipt"]["original"],"obligation terms differ")
        L._integer(c["opened"],m["activated"]+1,B_END,"opening height")
        if c["status"]=="paid":
            L._integer(c["earned"],c["opened"]+1,B_END,"earned height")
            L._integer(c["paid"],c["earned"]+1,B_END,"paid height")
            issued[o["purpose"]]+=amount
        else:
            require(c["status"] in ("open","earned") and c["paid"]==0,"invalid obligation status")
            if c["status"]=="earned": L._integer(c["earned"],c["opened"]+1,B_END,"earned height")
            else: require(c["earned"]==0,"unearned claim")
            reserved[o["purpose"]]+=amount
            if o["escrow"]:escrow[ref]=o["escrow"]
    require(m["progress"] is None or (m["progress"]==measure() and m["claims"].get("AB",{}).get("status") in ("earned","paid")),"progress is not an earned exact benchmark")
    if m["progress"] is None:
        require(m["progress_height"]==0 and m["optional_reapproval"] is None,"unproved progress or fallback")
    else:
        ab=m["claims"]["AB"]
        L._integer(m["progress_height"],ab["earned"]+1,B_END,"benchmark certification height")
        if ab["paid"]:require(m["progress_height"]<ab["paid"],"benchmark after final settlement")
        marker=m["optional_reapproval"]; eco=m["claims"].get("ECO")
        if marker is not None:
            L._object(marker,{"at","scope","consumed"})
            L._integer(marker["at"],m["progress_height"]+1,B_END,"reapproval height")
            require(type(marker["consumed"]) is bool and marker["scope"]==reapproval_terms(m["progress"]),"fallback scope differs")
            require(not marker["consumed"] and eco is None or marker["consumed"] and eco is not None and eco["opened"]==marker["at"]+1,"fallback consumption differs")
        if eco and eco["opened"]>m["progress_height"] and BOOK["ECO"]["order"]["winner"]["atoms"]>optional_cap(m["progress"]):
            require(marker and marker["consumed"],"late optional order lacks exact fallback")
    require(issued==m["issued"] and reserved==m["reserved"] and escrow==m["escrow"],"monetary reconciliation differs")
    for p in CAP:
        require(issued[p]+reserved[p]<=CAP[p],"purpose ceiling")
    require(OPEN+sum(issued.values())+sum(reserved.values())<=LIMIT,"lifetime ceiling")
    return OPEN+sum(issued.values())-sum(escrow.values())
def chosen(rows):
    free=[r["upper"] for r in rows if not r["atoms"]]
    require(len(set(r["id"] for r in rows))==len(rows) and free,"incomplete offers")
    top=min(rows,key=lambda r:(-r["lower"],r["atoms"],r["id"]))
    require(top["atoms"]>0 and top["lower"]>max(free),"necessity not proved against outside option")
    return top
def delivery(ref):
    o=BOOK[ref]["delivery"]
    n={"SEC":32,"ECO":24,"AB":64}[ref]
    seq=[(i*i+7*i+ord(ref[0]))%101 for i in range(1,n+1)]
    prefix=[sum(seq[:i]) for i in range(1,n+1)]
    require(o==dict(ref=ref,source=seq,prefix=prefix,differences=seq,external="receipt-fixture-"+ref),"delivery fixture differs")
    return deepcopy(o)
def measure():
    d=delivery("AB"); n=len(d["source"]); before=sum(range(1,n+1))
    return dict(ref="AB",base=before,new=n,doublings=5,proof=digest("benchmark",d))
def optional_cap(progress):
    return atom_floor(DECAY["base_atoms"],verified_progress(progress,delivery("AB")),DECAY["half_life"])
def reapproval_terms(progress):
    return dict(ref="ECO",terms=BOOK["ECO"]["receipt"]["original"],benchmark=digest("benchmark-record",progress),
                disposition="ordinary-procurement-fallback-TEST-only")
def apply(chain,state,item,height):
    require(FIELD in chain._genesis,"necessity profile not enrolled")
    m=state[FIELD]; b=item["body"]; p=b["payload"]
    L._object(p,{"action","parent","height","input"})
    require(p["parent"]==chain.tip and type(p["height"]) is int and p["height"]==height,
            "wrong certified predecessor")
    require(height<=B_END,"synthetic founding mandate expired; earned obligation retained")
    require(b["actor"]=="Operator" and not item["proof"],"unrecognized execution actor or proof")
    acc=state["accounts"]["Operator"]
    require(b["nonce"]==acc["nonce"] and b["policy_version"]==acc["policy"]["version"],"stale executor")
    # Original synthetic authority policies are bound at native genesis. An
    # unrelated native wallet rotation does not silently reassign these roles.
    message=L.tx_message(b)
    policies=chain._genesis["accounts"]
    require(acc["policy"]==policies["Operator"]["policy"],"operator mandate credential changed")
    chain._authorize(acc["policy"],item["signatures"],message,state["retired_families"],all_keys=True)
    action=p["action"]; data=p["input"]; approvals=item["approvals"]
    names=set(approvals)
    require(names & REVIEWERS and len(names & REVIEWERS)>=3,"review quorum absent")
    if action=="activate":
        require(not m["activated"] and data==dict(profile=PROFILE,book=BOOK_SHA),"activation differs")
        required={"F","B","Buyer","Supplier"}
        g=set(names)&set(state["governors"])
        require(len(g)>=chain.quorum,"activation governor quorum absent")
        allowed=required|REVIEWERS|set(state["governors"])
    else:
        require(m["activated"] and type(data) is dict and data.get("ref") in BOOK,"no activated obligation")
        ref=data["ref"]; o=BOOK[ref]["order"]; c=m["claims"].get(ref); amount=o["winner"]["atoms"]; purpose=o["purpose"]
        if action in ("reserve","optional-reapproval"):
            required={"F","B","Buyer","Supplier"}; allowed=required|REVIEWERS
        elif action=="earn":
            required={"Buyer","Supplier"}; allowed=required|REVIEWERS
        elif action in ("settle","measure"):
            required=set(); allowed=REVIEWERS
        else:raise L.LedgerError("unrecognized necessity action")
    require(required<=names<=allowed,"missing or unexpected distinct role approval")
    for n,s in approvals.items():
        pol=state["governors"][n] if n in state["governors"] else policies[n]["policy"]
        chain._authorize(pol,s,message,state["retired_families"],all_keys=True)
    if action=="activate": m["activated"]=height
    elif action=="reserve":
        require(c is None and data==o and chosen(o["menu"])==o["winner"],"order or necessity differs")
        require(m["reserved"][purpose]+m["issued"][purpose]+amount<=CAP[purpose],"purpose ceiling")
        require(OPEN+sum(m["issued"].values())+sum(m["reserved"].values())+amount<=LIMIT,"lifetime ceiling")
        if o["escrow"]:
            payer=state["accounts"][o["payer"]]
            require(payer["balance"]>=o["escrow"],"co-funding missing")
        # All baseline authority, order, competitive alternative, funding and caps
        # already checked.  The optional screen only vetoes NEW optional work.
        verdict,cap=screen(amount=amount,purpose=purpose,
            classification="voluntary-optional" if ref in DECAY["optional_refs"] else "mandatory-or-unclassified",
            progress=verified_progress(m["progress"],delivery("AB")),base=DECAY["base_atoms"],half_life=DECAY["half_life"],
            issued=m["issued"][purpose],reserved=m["reserved"][purpose],purpose_cap=CAP[purpose],
            lifetime_used=OPEN+sum(m["issued"].values())+sum(m["reserved"].values()),lifetime_cap=LIMIT,
            baseline_valid=True,secured=True)
        if verdict=="optional-stand-down":
            marker=m["optional_reapproval"]
            require(marker and not marker["consumed"] and marker["at"]==height-1
                    and marker["scope"]==reapproval_terms(m["progress"]),"TEST optional prospective ceiling")
            marker["consumed"]=True
        else: require(verdict=="baseline-governed","baseline funding or cap hold")
        m["claims"][ref]=dict(status="open",terms=BOOK[ref]["receipt"]["original"],opened=height,earned=0,paid=0)
        m["reserved"][purpose]+=amount
        if o["escrow"]:
            payer["balance"]-=o["escrow"];payer["nonce"]+=1
            m["escrow"][ref]=o["escrow"]
    elif action=="optional-reapproval":
        require(ref=="ECO" and c is None and m["progress"] is not None,"no eligible optional reapproval")
        require(data==reapproval_terms(m["progress"]),"incorrect reapproval scope")
        require(verified_progress(m["progress"],delivery("AB"))>0 and amount>optional_cap(m["progress"]),"not a cap exception")
        require(m["optional_reapproval"] is None,"one fixture reapproval only")
        # Marker waives only the experimental veto on the immediate next
        # ordinary reserve; it issues/reserves/pays nothing, creates no claim.
        m["optional_reapproval"]=dict(at=height,scope=deepcopy(data),consumed=False)
    elif action=="earn":
        require(c and c["status"]=="open" and data==delivery(ref),"performance unproved or already earned")
        c.update(status="earned",earned=height)
    elif action=="measure":
        require(ref=="AB" and c and c["status"]=="earned" and m["progress"] is None and data==measure(),"unproved progress")
        m["progress"]=deepcopy(data);m["progress_height"]=height
    elif action=="settle":
        require(c and c["status"]=="earned" and data==BOOK[ref]["receipt"],"settlement refused")
        require(m["reserved"][purpose]>=amount and m["escrow"].get(ref,0)==o["escrow"],"funding or reservation differs")
        m["reserved"][purpose]-=amount;m["issued"][purpose]+=amount
        state["accounts"][o["payee"]]["balance"]+=amount+m["escrow"].pop(ref,0)
        c.update(status="paid",paid=height)
    acc["nonce"]+=1
    expected_supply(state)
