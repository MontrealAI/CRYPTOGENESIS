#!/usr/bin/env python3
"""Local-only supplemental R3.18 role-separation intake check, NOT native enrollment or proof of independence.
Linux /proc memfd, OpenSSL 3.5 with ML-DSA-65 and SLH-DSA-SHA2-128f. No network or file writes.
"""
import argparse, base64, hashlib, json, os, re, subprocess, sys, time

ALGS = {"ML-DSA-65": (1974, 3309), "SLH-DSA-SHA2-128f": (50, 17088)}
ROLES = ("v1","v2","v3","v4","checkpoint1","checkpoint2","checkpoint3")
PROFILE = "R318-role-separation-intake/2:valueless-TEST"
OP_PREFIX = b"SOVEREIGN/Omega/R318/role-separation/operator/v2\0"
REVIEW_PREFIX = b"SOVEREIGN/Omega/R318/role-separation/review/v2\0"
MAX_BYTES = 8*1024*1024

def check(ok, code):
    if not ok: raise ValueError(code)
def obj(x, fields):
    check(type(x) is dict and set(x)==set(fields), "FIELDS")
def hexid(x):
    check(type(x) is str and bool(re.fullmatch(r"[a-f0-9]{64}", x)), "COMMITMENT")
    return x
def canon(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def dg(x):
    return hashlib.sha256(x if isinstance(x,bytes) else canon(x)).hexdigest()
def enc(raw):
    return base64.b64encode(raw).decode("ascii")
def dec(s,n):
    check(type(s) is str and len(s)==4*((n+2)//3), "ENC_LEN")
    try: d=base64.b64decode(s,validate=True)
    except Exception: raise ValueError("ENC")
    check(len(d)==n and enc(d)==s,"ENC_CANON")
    return d
def proc(argv, data=None, fds=()):
    return subprocess.run(["openssl",*argv],input=data,capture_output=True,check=False,
                          timeout=20,pass_fds=tuple(fds))
def filefd(raw):
    n=os.memfd_create("custody-intake",os.MFD_CLOEXEC)
    os.write(n,raw);os.lseek(n,0,0)
    return n
def verify(keys,sigs,message):
    obj(keys,ALGS);obj(sigs,ALGS)
    fps=[]
    for alg,(pubsize,sigsize) in ALGS.items():
        p=dec(keys[alg],pubsize);s=dec(sigs[alg],sigsize)
        v=proc(["pkey","-pubin","-inform","DER","-text_pub","-noout"],p)
        check(v.returncode==0 and v.stdout.splitlines()[0]==(alg+" Public-Key:").encode(),"KEY_ALG")
        p2=proc(["pkey","-pubin","-inform","DER","-pubout","-outform","DER"],p)
        check(p2.returncode==0 and p2.stdout==p,"KEY_DER")
        fds=[]
        try:
            for b in (p,s,message):fds.append(filefd(b))
            a,b,c=(f"/proc/self/fd/{d}" for d in fds)
            v=proc(["pkeyutl","-verify","-rawin","-pubin","-keyform","DER","-inkey",a,"-sigfile",b,"-in",c],fds=fds)
            check(v.returncode==0,"SIGNATURE")
        finally:
            for fd in fds:os.close(fd)
        fps.append(dg(p))
    return fps
def audit(bundle, pinned_challenge, pinned_reviewer, now):
    obj(bundle,("challenge","operator_proofs","review","reviewer_keys","review_signatures"))
    c=bundle["challenge"];obj(c,("profile","source_sha256","origin_commitment","nonce","issued_utc_seconds","expires_utc_seconds"))
    check(c["profile"]==PROFILE,"PROFILE")
    for x in ("source_sha256","origin_commitment","nonce"):hexid(c[x])
    check(type(now) is int and all(type(c[x]) is int for x in ("issued_utc_seconds","expires_utc_seconds")) and c["issued_utc_seconds"]<=now<c["expires_utc_seconds"],"CHALLENGE_TIME")
    cp=hexid(pinned_challenge);check(dg(c)==cp,"CHALLENGE_PIN")
    proofs=bundle["operator_proofs"];check(type(proofs) is list and len(proofs)==7,"ROSTER")
    receipts={}; seen=set()
    for p in proofs:
        obj(p,("statement","public_keys","signatures"));st=p["statement"]
        obj(st,("challenge_sha256","role","public_keys_sha256","acceptance"))
        role=st["role"];check(role in ROLES and role not in receipts,"ROLE")
        check(st["challenge_sha256"]==cp and st["public_keys_sha256"]==dg(p["public_keys"]) and st["acceptance"]=="VOLUNTARY_VALULESS_TEST_CUSTODY","OPERATOR_SCOPE")
        kp=verify(p["public_keys"],p["signatures"],OP_PREFIX+canon(st))
        check(not (seen & set(kp)),"KEY_REUSE")
        seen.update(kp);receipts[role]=dg(p)
    review=bundle["review"];obj(review,("challenge_sha256","assertion_kind","role_records"))
    check(review["challenge_sha256"]==cp,"REVIEW_CHALLENGE")
    check(review["assertion_kind"] in ("SYNTHETIC_FIXTURE","EXTERNALLY_REVIEWED_CLAIM"),"REVIEW_SCOPE")
    rkeys=bundle["reviewer_keys"];check(dg(rkeys)==hexid(pinned_reviewer),"REVIEWER_PIN")
    kp=verify(rkeys,bundle["review_signatures"],REVIEW_PREFIX+canon(review))
    check(not (seen & set(kp)),"REVIEWER_KEY_REUSE")
    rr=review["role_records"];check(type(rr) is list and len(rr)==7,"REVIEW_ROSTER")
    roots={}; principal_ids=set(); store_ids=set(); process_ids=set(); separation_ok=True
    for row in rr:
        obj(row,("role","operator_proof_sha256","canonical_admin_root","canonical_account_root","additional_controlling_roots","evidence_commitment","canonical_actor","runtime_principal","key_store","role_instance","off_role_checks","local_signer_lock_checked"))
        role=row["role"];check(role in receipts and role not in roots and row["operator_proof_sha256"]==receipts[role],"REVIEW_PROOF")
        actor=hexid(row["canonical_actor"])
        # One actor may hold more than one admitted role but is one control cluster.
        extra=row["additional_controlling_roots"]
        check(type(extra) is list and len(extra)<=32 and all(type(x) is str for x in extra),"ROOT_LIST")
        check(extra==sorted(set(extra)),"ROOT_CANON")
        hexid(row["evidence_commitment"])
        principal=hexid(row["runtime_principal"]); store=hexid(row["key_store"]); instance=hexid(row["role_instance"])
        check(principal not in principal_ids and store not in store_ids and instance not in process_ids,"ROLE_RESOURCE_REUSE")
        principal_ids.add(principal);store_ids.add(store);process_ids.add(instance)
        checks=row["off_role_checks"];obj(checks, set(ROLES)-{role})
        for verdict in checks.values():check(verdict in ("DENIED","ALLOWED","NOT_RUN"),"ROLE_CHECK_VERDICT")
        check(type(row["local_signer_lock_checked"]) is bool,"ROLE_LOCK_VERDICT")
        separation_ok &= all(v=="DENIED" for v in checks.values()) and row["local_signer_lock_checked"]
        roots[role]={actor,hexid(row["canonical_admin_root"]),hexid(row["canonical_account_root"]),*map(hexid,extra)}
    cluster=[]
    for role in ROLES:
        group={role}
        overlaps=[g for g in cluster if any(roots[x]&roots[role] for x in g)]
        for g in overlaps:group.update(g);cluster.remove(g)
        cluster.append(group)
    vset=set(ROLES[:4]);wset=set(ROLES[4:])
    cols=[(len(g&vset),len(g&wset)) for g in cluster]
    # Necessary operational risk diagnostics for 3/4 and 2/3 quorum only, NOT a new constitutional gate.
    max_v=max(v for v,w in cols);max_w=max(w for v,w in cols)
    return {"status":"HOLD_NATIVE_FIELD_EVIDENCE",
            "role_operational_structure":"ATTESTED_ROLE_SCOPING_STRUCTURE" if separation_ok else "UNQUALIFIED_ROLE_SCOPING",
            "off_role_attested_denials":sum(v=="DENIED" for row in rr for v in row["off_role_checks"].values()),
            "native_field_lock_and_fencing":"NOT_PROVEN_BY_THIS_INTAKE",
            "assertion_kind":review["assertion_kind"],"operator_possession_receipts":len(receipts),
            "cryptographic_components_verified":2*len(receipts)+2,
            "attested_administrative_clusters":len(cluster),
            "validator_clusters":sum(v>0 for v,w in cols),"witness_clusters":sum(w>0 for v,w in cols),
            "largest_validator_cluster":max_v,"largest_witness_cluster":max_w,
            "single_cluster_can_assemble_quorum":max_v>=3 or max_w>=2,
            "single_cluster_loss_leaves_both_quorums":(4-max_v>=3 and 3-max_w>=2),
            "evidence_truth":"NOT_ESTABLISHED_BY_SIGNATURES",
            "live_network_or_custody_transfer":False}
def load(path):
    def reject_pairs(items):
        out={}
        for k,v in items:
            check(k not in out,"DUPLICATE_JSON_KEY");out[k]=v
        return out
    with open(path,"rb") as f: data=f.read(MAX_BYTES+1)
    check(len(data)<=MAX_BYTES,"INPUT_LIMIT")
    return json.loads(data,object_pairs_hook=reject_pairs,parse_constant=lambda _: (_ for _ in ()).throw(ValueError("JSON_CONSTANT")))

# Fixture helpers create ephemeral TEST keys in process memory, never return or persist private material.
def testkeys():
    priv={};pub={}
    for alg in ALGS:
        k=proc(["genpkey","-algorithm",alg]);check(k.returncode==0,"FIXTURE_KEY")
        priv[alg]=k.stdout
        p=proc(["pkey","-pubout","-outform","DER"],k.stdout);check(p.returncode==0,"FIXTURE_PUBLIC")
        pub[alg]=enc(p.stdout)
    return priv,pub
def sign(keys,msg):
    out={}
    for alg,k in keys.items():
        fs=[]
        try:
            for raw in (k,msg):fs.append(filefd(raw))
            a,b=(f"/proc/self/fd/{x}" for x in fs)
            r=proc(["pkeyutl","-sign","-rawin","-inkey",a,"-in",b],fds=fs)
            check(r.returncode==0,"FIXTURE_SIGN")
            out[alg]=enc(r.stdout)
        finally:
            for f in fs:os.close(f)
    return out
def selftest():
    from copy import deepcopy
    now=int(time.time())
    c={"profile":PROFILE,"source_sha256":dg(b"fixture source"),"origin_commitment":dg(b"fixture origin"),
       "nonce":os.urandom(32).hex(),"issued_utc_seconds":now-1,"expires_utc_seconds":now+120}
    cp=dg(c)
    revpriv,revpub=testkeys()
    bundle={"challenge":c,"reviewer_keys":revpub,"operator_proofs":[]}
    rows=[]
    for role in ROLES:
        private,pub=testkeys()
        st={"challenge_sha256":cp,"role":role,"public_keys_sha256":dg(pub),"acceptance":"VOLUNTARY_VALULESS_TEST_CUSTODY"}
        p={"statement":st,"public_keys":pub,"signatures":sign(private,OP_PREFIX+canon(st))}
        bundle["operator_proofs"].append(p)
        rows.append({"role":role,"operator_proof_sha256":dg(p),"canonical_actor":dg(("actor "+role).encode()),
                     "canonical_admin_root":dg(("admin "+role).encode()),"canonical_account_root":dg(("account "+role).encode()),
                     "additional_controlling_roots":[],"evidence_commitment":dg(("fixture evidence "+role).encode()),"runtime_principal":dg(("runtime principal "+role).encode()),"key_store":dg(("key_store "+role).encode()),"role_instance":dg(("instance "+role).encode()),"off_role_checks":{other:"DENIED" for other in ROLES if other!=role},"local_signer_lock_checked":True})
    def reviewed(b,rr):
        b["review"]={"challenge_sha256":cp,"assertion_kind":"SYNTHETIC_FIXTURE","role_records":rr}
        b["review_signatures"]=sign(revpriv,REVIEW_PREFIX+canon(b["review"]))
        return b
    def run_case(name,b,expected):
        try: r=audit(b,cp,dg(revpub),now)
        except ValueError as e:
            check(str(e)==expected,"UNEXPECTED_REFUSAL_"+name)
            print(json.dumps({"case":name,"result":"expected refusal","reason":str(e)}));return
        check(callable(expected) and expected(r),"UNEXPECTED_ACCEPTANCE_"+name);print(json.dumps({"case":name,**r}))
    baseline=reviewed(deepcopy(bundle),deepcopy(rows))
    run_case("seven_distinct_controls_fixture",baseline,lambda r:r["attested_administrative_clusters"]==7 and r["single_cluster_loss_leaves_both_quorums"] and r["status"].startswith("HOLD"))
    same=deepcopy(rows)
    for row in same:row["canonical_admin_root"]=dg(b"COMMON_CONTROL_ROOT")
    run_case("seven_aliases_one_owner_fixture",reviewed(deepcopy(bundle),same),lambda r:r["attested_administrative_clusters"]==1 and r["single_cluster_can_assemble_quorum"] and r["role_operational_structure"]=="ATTESTED_ROLE_SCOPING_STRUCTURE")
    same=deepcopy(rows)
    for row in same[:3]:row["canonical_account_root"]=dg(b"COMMON_ACCOUNT")
    run_case("three_validators_shared_account",reviewed(deepcopy(bundle),same),lambda r:r["validator_clusters"]==2 and r["largest_validator_cluster"]==3 and r["single_cluster_can_assemble_quorum"])
    same=deepcopy(rows)
    same[0]["additional_controlling_roots"]=[dg(b"shared-recovery-a")]
    same[1]["additional_controlling_roots"]=sorted([dg(b"shared-recovery-a"),dg(b"shared-recovery-b")])
    same[2]["additional_controlling_roots"]=[dg(b"shared-recovery-b")]
    run_case("transitive_recovery_control",reviewed(deepcopy(bundle),same),lambda r:r["largest_validator_cluster"]==3 and r["validator_clusters"]==2)
    same=deepcopy(rows);same[1]["runtime_principal"]=same[0]["runtime_principal"]
    run_case("shared_runtime_principal",reviewed(deepcopy(bundle),same),"ROLE_RESOURCE_REUSE")
    same=deepcopy(rows);same[1]["key_store"]=same[0]["key_store"]
    run_case("shared_key_store",reviewed(deepcopy(bundle),same),"ROLE_RESOURCE_REUSE")
    same=deepcopy(rows);same[0]["off_role_checks"][ROLES[1]]="ALLOWED"
    run_case("off_role_access_allowed",reviewed(deepcopy(bundle),same),lambda r:r["role_operational_structure"]=="UNQUALIFIED_ROLE_SCOPING" and r["off_role_attested_denials"]==41)
    same=deepcopy(rows);same[0]["local_signer_lock_checked"]=False
    run_case("lock_not_tested",reviewed(deepcopy(bundle),same),lambda r:r["role_operational_structure"]=="UNQUALIFIED_ROLE_SCOPING")
    bad=deepcopy(baseline);k=bad["operator_proofs"][0]["signatures"]["ML-DSA-65"];raw=bytearray(base64.b64decode(k));raw[10]^=1;bad["operator_proofs"][0]["signatures"]["ML-DSA-65"]=enc(bytes(raw))
    run_case("altered_operator_signature",bad,"SIGNATURE")
    bad=deepcopy(baseline);bad["review"]["role_records"][0]["canonical_actor"]=dg(b"altered")
    run_case("altered_review",bad,"SIGNATURE")
    bad=deepcopy(baseline);bad["challenge"]["nonce"]=os.urandom(32).hex()
    run_case("replayed_wrong_challenge",bad,"CHALLENGE_PIN")
    try:audit(baseline,cp,dg(revpub),now+121)
    except ValueError as e:check(str(e)=="CHALLENGE_TIME","EXPIRED");print(json.dumps({"case":"expired_challenge","result":"expected refusal","reason":str(e)}))
    else:raise ValueError("EXPIRED_ACCEPTED")
    print("12/12 LOCAL SUPPLEMENTAL FIXTURE CHECKS PASS; NO EXTERNAL INDEPENDENCE OR NATIVE FIELD EXECUTION PROVEN")
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--selftest",action="store_true");p.add_argument("--bundle");p.add_argument("--challenge-sha256");p.add_argument("--reviewer-policy-sha256")
    a=p.parse_args()
    if a.selftest:selftest()
    else:
        try:
            check(a.bundle and a.challenge_sha256 and a.reviewer_policy_sha256,"REQUIRED_INPUTS")
            print(json.dumps(audit(load(a.bundle),a.challenge_sha256,a.reviewer_policy_sha256,int(time.time())),sort_keys=True,indent=2))
        except (ValueError,KeyError,TypeError,IndexError,AttributeError,OverflowError,OSError,subprocess.SubprocessError):
            print(json.dumps({"status":"REFUSED_INTAKE","live_network_or_custody_transfer":False}))
            sys.exit(1)
