"""Offline, deterministic private config assembly. No provider, network or native imports."""
import argparse,base64,datetime,decimal,hashlib,json,os,re,stat
from pathlib import Path

SEATS=tuple("seat-"+x for x in "abcd")
RUNTIME="b5209a94c06ecdffb3b46e02cda4b23f089c0a4d79c3eaaa8c77213ce9803984"
ACTION=dict(approve="pending-only-h3",original_write=True,existing_validators=4,fresh_h2_witness=True,
            conditional_h3_witness=True,admit=False,new_payment=False,gateway=False,new_genesis=False,
            public=False,additional_instances=False,incremental_cents=0)
GROUPS={
 "field":set("pending_recovery_guest.py pending_stage_guest.py pending_courier_io.py pending_remote.py pending_mount_bridge.py pending_kernel_mount.py pending_two_phase.py pending_eice_operator.py pending_aws_eice.py exact_id_evidence.py h2_restore_readback.py pending_round_preflight.py pinned_stock_bootstrap.py".split()),
 "controller":set("reconcile_guest.py commission.py field_driver.py".split()),
 "prerequisites":set("plan.json review.zip h1-seal.json h2-seal.json retained.json".split()),
 "proof":set("guarded_h2_round.py reconcile.py".split()),
 "launcher":set("pending-recovery-guest pending-recovery-stage".split()),
}
CONTROLLER={
 "reconcile_guest.py":"064572d2005b31ae401b31b849bae9035f81dc8aa8dd9ea7ec3e532f354d1359",
 "commission.py":"3c14a687ecfffbef035b233d91aa77d9cc2dd1491445a3ee87361a3feea85d6e",
 "field_driver.py":"b322642f20e7187ca1e71dac6dfa82349eac631fb17daafac70ed71c769a9ebe",
}
PROOF={"reconcile.py":"9fd6a38d0be50f5627131a060603cef272e99da3b2680526e679f738ac7ffc70",
       "guarded_h2_round.py":"6372855b982b077719166638d775d659ba49c78c96267298c6fa43c773d83a05"}
MODULES=(GROUPS["field"]-{"pending_stage_guest.py"})|{"trusted_sole_operator.py","pending_mac_native.py"}
SCHEDULE_FIELDS="Name GroupName ScheduleExpression ScheduleExpressionTimezone State Target FlexibleTimeWindow ActionAfterCompletion".split()

def require(v,reason):
    if not v: raise ValueError(reason)
def shape(x,fields):
    require(type(x) is dict and set(x)==set(fields.split() if isinstance(fields,str) else fields),"input-shape")
    return x
def match(s,p):
    require(type(s) is str and re.fullmatch(p,s) is not None,"input-format")
    return s
def pin(x): return match(x,"[0-9a-f]{64}")
def aws(x,k): return match(x,k+"-(?:[0-9a-f]{8}|[0-9a-f]{17})")
def path(s):
    match(s,r"/[A-Za-z0-9_./-]+")
    require(str(Path(s))==s and ".." not in Path(s).parts,"unqualified-location")
    return s
def canon(x): return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def sha(b): return hashlib.sha256(b).hexdigest()
def digest(x): return sha(canon(x))
def doc(x): return canon(x)+b"\n"
def decode(b):
    def pairs(items):
        d={}
        for k,v in items:
            require(k not in d,"duplicate-input-key")
            d[k]=v
        return d
    return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda _:require(False,"invalid-number"))
def fingerprint(key):
    k,b=key.split(" ")
    z=base64.b64decode(b,validate=True)
    require(k=="ssh-ed25519" and len(z)==51 and z[:19]==b"\0\0\0\x0bssh-ed25519\0\0\0\x20","host-key-shape")
    return sha(z)
def epoch(s):
    if type(s) is int:return s
    t=datetime.datetime.fromisoformat(s.replace("Z","+00:00"))
    require(t.tzinfo is not None,"missing-time-zone")
    return int(t.timestamp())
def schedules(awsraw,account,ids,eice,rule,at,begin,end,guest,retained=False):
    result={}
    used=set()
    if retained:require(awsraw["cleanup"]==[],"retained-route-cannot-schedule-revoke")
    jobs=[("stop","stopInstances")]
    if not retained:jobs.append(("cleanup","revokeSecurityGroupEgress"))
    else:result["cleanup"]=[]
    for kind,target_arn in jobs:
        src=awsraw[kind]
        require(type(src) is list and src and (kind=="stop" or len(src)==1),"scheduler-exact-set")
        rows=[]
        covered=set()
        for x in src:
            name,group=(match(x[k],r"[A-Za-z0-9_.-]{1,64}") for k in ("Name","GroupName"))
            require((group,name) not in used,"duplicate-scheduler")
            used.add((group,name))
            sched=match(x["ScheduleExpression"],r"at\([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\)")
            start=epoch(sched[3:-1]+"+00:00")
            require(at<start and begin<start and guest<=start and start+59<=end and x["ScheduleExpressionTimezone"]=="UTC"
                    and x["State"]=="ENABLED" and x["FlexibleTimeWindow"]=={"Mode":"OFF"},"scheduler-window")
            t=x["Target"]
            require(t["Arn"]=="arn:aws:scheduler:::aws-sdk:ec2:"+target_arn
                    and t["RoleArn"].startswith("arn:aws:iam::"+account+":role/"),"scheduler-target")
            p=decode(t["Input"])
            if kind=="stop":
                ii=shape(p,"InstanceIds")["InstanceIds"]
                require(type(ii) is list and ii and len(ii)==len(set(ii)) and not covered.intersection(ii),"stop-target")
                covered.update(ii)
            else:require(p=={"GroupId":eice,"SecurityGroupRuleIds":[rule]},"egress-cleanup-target")
            rows.append(dict(group=group,name=name,pin=digest({k:x[k] for k in SCHEDULE_FIELDS})))
        if kind=="stop":require(covered==ids,"stop-not-exact-four")
        result[kind]=sorted(rows,key=lambda r:(r["group"],r["name"]))
    return result

def assemble(spec, authority=None, authority_sha=None):
    z=shape(spec,"scope aws_raw seats network files host broker_paths")
    s=shape(z["scope"],"run parent pending not_before stop guest_stop observed_at minimum_credit_cents round_envelope_budget")
    for k in ("run","pending"):pin(s[k])
    match(s["parent"],r"[0-9a-f]{96}:[0-9a-f]{96}")
    at,beg,end,guest,credit,budget=(s[k] for k in ("observed_at","not_before","stop","guest_stop","minimum_credit_cents","round_envelope_budget"))
    require(all(type(x) is int for x in (at,beg,end,guest,credit,budget)) and
            0<at<guest<=end and 0<beg<guest and credit>=0 and 0<budget<=(0xffffffff//6-10*1024*1024),"invalid-scope")
    frame=(8*1024*1024+budget+2*1024*1024)*6
    a=shape(z["aws_raw"],"identity instances volumes endpoint free egress ingress stop cleanup")
    retained="retained_ingress_rule" in z["network"]
    net=shape(z["network"],"gateway endpoint vpc eice_group validator_group egress_rule"+
              (" retained_ingress_rule" if retained else ""))
    i0,ep,vpc,eg,vg,rule=(aws(net[k],t) for k,t in zip(("gateway","endpoint","vpc","eice_group","validator_group","egress_rule"),("i","eice","vpc","sg","sg","sgr")))
    require(eg!=vg,"security-group-overlap")
    ac=match(a["identity"]["Account"],r"[0-9]{12}")
    arn=match(a["identity"]["Arn"],r"arn:aws:(?:iam|sts)::"+ac+r":[A-Za-z0-9+=,.@_/-]+")
    endpoints=a["endpoint"]["InstanceConnectEndpoints"]
    require(len(endpoints)==1 and endpoints[0]["InstanceConnectEndpointId"]==ep and endpoints[0]["VpcId"]==vpc
            and endpoints[0]["OwnerId"]==ac and endpoints[0].get("PreserveClientIp",False) is False
            and endpoints[0]["State"]=="create-complete" and endpoints[0]["SecurityGroupIds"]==[eg],"endpoint-mismatch")
    free=a["free"]
    bal=decimal.Decimal(str(free["accountPlanRemainingCredits"]["amount"]))*100
    require(free["accountId"]==ac and free["accountPlanType"]=="FREE" and free["accountPlanStatus"]=="ACTIVE"
            and end<epoch(free["accountPlanExpirationDate"]) and free["accountPlanRemainingCredits"]["unit"]=="USD"
            and bal.is_finite() and bal>=credit,"free-plan-not-covered")
    all_i=[x for r in a["instances"]["Reservations"] for x in r["Instances"] if r["OwnerId"]==ac]
    require(all(r["OwnerId"]==ac for r in a["instances"]["Reservations"]),"wrong-reservation-owner")
    by={x["InstanceId"]:x for x in all_i}
    vol=a["volumes"]["Volumes"]
    vols={x["VolumeId"]:x for x in vol}
    require(len(by)==len(all_i)==5 and i0 in by and len(vols)==len(vol)==4
            and all(x["State"]["Name"]=="stopped" for x in all_i),"existing-stopped-cohort-not-exact")
    def rule_shape(r,group,dst,egress):
        return (r["GroupId"]==group and r["IsEgress"] is egress and r["IpProtocol"]=="tcp"
                and r["FromPort"]==r["ToPort"]==22 and r.get("ReferencedGroupInfo",{}).get("GroupId")==dst
                and not (set(r)&{"CidrIpv4","CidrIpv6","PrefixListId"}))
    er=[r for r in a["egress"]["SecurityGroupRules"] if r["SecurityGroupRuleId"]==rule]
    require(len(er)==1 and rule_shape(er[0],eg,vg,True) and
            any(rule_shape(r,vg,eg,False) for r in a["ingress"]["SecurityGroupRules"]),"private-egress-or-baseline-ingress")
    if retained:
        ir=aws(net["retained_ingress_rule"],"sgr")
        ingress=[r for r in a["ingress"]["SecurityGroupRules"] if r["SecurityGroupRuleId"]==ir]
        require(rule!=ir and len(ingress)==1 and rule_shape(ingress[0],vg,eg,False),"not-exact-retained-ingress")
        def group_sha(kind):
            rows=a[kind]["SecurityGroupRules"]
            require(len(rows)==len({r["SecurityGroupRuleId"] for r in rows}),"duplicate-private-rule")
            return digest(sorted(rows,key=lambda r:r["SecurityGroupRuleId"]))
        retained_route=dict(endpoint=ep,eice_group=eg,validator_group=vg,egress_id=rule,ingress_id=ir,
                            egress_sha=digest(er[0]),ingress_sha=digest(ingress[0]),
                            egress_group_sha=group_sha("egress"),ingress_group_sha=group_sha("ingress"))
    rows={}; ids={}; selected={}; baseline={}; configs={}; roots=set(); state=set(); zones={}
    for n,p in shape(z["seats"],SEATS).items():
        shape(p,"instance volume device_name guest_node host_key host_fingerprint binding journal approval_sha baseline")
        host,v=aws(p["instance"],"i"),aws(p["volume"],"vol")
        x,w=by[host],vols[v]
        require(host!=i0 and host not in ids.values() and v not in state,"nonunique-original-seat")
        ids[n]=host;state.add(v)
        pin(p["approval_sha"])
        key=fingerprint(p["host_key"])
        require(key==pin(p["host_fingerprint"]),"host-key-mismatch")
        rows[n]=dict(host=digest({"host":host}),volume=digest({"volume":v}),host_fingerprint=key,
                     binding=pin(p["binding"]),journal=pin(p["journal"]))
        device=match(p["device_name"],r"/dev/[A-Za-z0-9]{2,24}")
        if p["guest_node"] is not None:match(p["guest_node"],r"/dev/nvme[0-9]+n[0-9]+")
        ng={g["GroupId"] for j in x["NetworkInterfaces"] for g in j["Groups"]}
        require(x["VpcId"]==vpc and vg in ng and eg not in ng and not x.get("PublicIpAddress")
                and all(not j.get("Association",{}).get("PublicIp") for j in x["NetworkInterfaces"]),"original-network-mismatch")
        maps=x["BlockDeviceMappings"]
        require(sum(y["DeviceName"]==device and y["Ebs"]["VolumeId"]==v and
                    y["Ebs"]["DeleteOnTermination"] is False for y in maps)==1,"original-data-device-mismatch")
        root=[y["Ebs"]["VolumeId"] for y in maps if y["DeviceName"]==x["RootDeviceName"]]
        require(x["RootDeviceType"]=="ebs" and len(root)==1 and root[0] not in roots and root[0] not in vols,
                "original-root-device-mismatch")
        roots.add(aws(root[0],"vol"))
        ma=w["Attachments"]
        require(w["Encrypted"] is True and w.get("MultiAttachEnabled",False) is False and w["State"]=="in-use"
                and len(ma)==1 and ma[0]["InstanceId"]==host and ma[0]["Device"]==device and ma[0]["State"]=="attached",
                "original-data-attachment-mismatch")
        selected[n]=dict(image=aws(x["ImageId"],"ami"),root=root[0])
        b=shape(p["baseline"],"image root")
        baseline[n]=dict(image=aws(b["image"],"ami"),root=aws(b["root"],"vol"))
        zones[n]=match(x["Placement"]["AvailabilityZone"],r"us-east-2[a-z]")
        configs[n]=dict(instance=host,volume=v,device_name=device,host_key=p["host_key"])
    require(all(len({r[k] for r in rows.values()})==4 for k in ("binding","host_fingerprint"))
            and len({x["root"] for x in baseline.values()})==4 and not state.intersection(x["root"] for x in baseline.values()),
            "baseline-or-seat-collision")
    sch=schedules(a,ac,set(ids.values()),eg,rule,at,beg,end,guest,retained)
    plan=dict(purpose="resume-original-pending-H2-to-H3-only",run=s["run"],runtime=RUNTIME,parent=s["parent"],pending=s["pending"],
              gateway=digest({"host":i0}),seats=rows,stop_control=digest(sch["stop"]),cleanup_control=None if retained else digest(sch["cleanup"]),
              not_before=beg,latest_stop=end)
    if retained:plan["retained_route"]=digest(retained_route)
    ps=digest(plan)
    if authority is None:return {"plan_sha":ps,"plan":plan}
    require(sha(authority)==pin(authority_sha),"independent-authority-raw-pin")
    auth=shape(decode(authority),"plan_sha approval not_before expires decision")
    require(auth["plan_sha"]==ps and canon(auth["approval"])==canon(ACTION)
            and auth["not_before"]==beg and auth["expires"]==end,"external-authority-does-not-bind-plan")
    pin(auth["decision"])
    f=shape(z["files"],"output package native inventory installed_kit courier claims")
    output=path(f["output"])
    require(output not in ("/","/tmp","/run") and not output.startswith("/run/"),"no-run-staging")
    package=shape(f["package"],"directory sources aws_binary aws_sha")
    path(package["directory"]);path(package["aws_binary"]);pin(package["aws_sha"])
    for v in shape(package["sources"],MODULES).values():pin(v)
    native=shape(f["native"],"kit stock_sources prerequisites controller_dir")
    for v in native.values():path(v)
    inventory=shape(f["inventory"],GROUPS)
    for k,names in GROUPS.items():
        for v in shape(inventory[k],names).values():pin(v)
    require(inventory["controller"]==CONTROLLER and inventory["proof"]==PROOF
            and all(inventory["field"][n]==package["sources"][n] for n in GROUPS["field"] & MODULES),
            "different-pinned-dependency")
    ip=inventory["prerequisites"]
    paths=shape(z["broker_paths"],"client_aws client_hosts host_hosts client_identity_marker host_identity host_public_key host_aws")
    for v in paths.values():path(v)
    require(paths["client_aws"]==package["aws_binary"] and Path(paths["client_aws"]).name=="aws" and
            Path(paths["host_aws"]).name=="aws","broker-binary-disagrees")
    host=shape(z["host"],"host_aws_sha host_public_key_sha peer_uid")
    pin(host["host_aws_sha"]);pin(host["host_public_key_sha"])
    require(type(host["peer_uid"]) is int and host["peer_uid"]>=0,"invalid-broker-uid")
    kh="".join("community-00001-"+n+" "+configs[n]["host_key"]+"\n" for n in SEATS).encode()
    cost=dict(schema="existing-four-Free-Plan-recovery/1",plan_sha=ps,account=ac,max_CAD_cents=0,
              minimum_USD_credit_cents=credit,approved_through=end,existing_validators_only=True,gateway_off=True,no_plan_upgrade=True)
    boot=dict(schema="original-validator-boot-profile/1",plan_sha=ps,baseline=baseline,selected=selected)
    config=dict(account=ac,operator_identity=digest({"operator":arn}),region="us-east-2",profile=None,gateway=i0,seats=configs,
                endpoint=ep,vpc=vpc,eice_group=eg,validator_group=vg,stop=sch["stop"],cleanup=sch["cleanup"],
                rules={} if retained else {eg:{rule:digest(er[0])}},coverage_pin=digest(cost),known_hosts=paths["client_hosts"],
                identity_file=paths["client_identity_marker"])
    if retained:config["retained_route"]=retained_route
    broker=dict(run=s["run"],plan_sha=ps,profile=None,not_before=beg,stop=end,instances=ids,gateway=i0,
                volumes=[configs[n]["volume"] for n in SEATS],endpoint=ep,eice_group=eg,validator_group=vg,
                egress_rule=None if retained else rule,schedules=[{k:r[k] for k in ("group","name")} for group in ("stop","cleanup") for r in sch[group]],
                zones=zones,host_hosts_sha=sha(kh),**paths,**host)
    if retained:broker["retained_route"]=plan["retained_route"]
    docs={"plan":doc(plan),"aws_private":doc(config),"cost":doc(cost),"boot":doc(boot),"authority":authority,
          "host_broker":doc(broker),"known_hosts":kh}
    for n in SEATS:
        o=z["seats"][n]
        # The read-only handoff compares this exact outer deadline with the
        # Founder approval. The shorter native cutoff stays in operator.native.
        seat=dict(seat=n,run=s["run"],identity=rows[n],runtime=RUNTIME,stop=end,frame_bytes=frame,
                  observation_sha=ip["plan.json"],review_sha=ip["review.zip"],approval_sha=o["approval_sha"],
                  provider_plan_sha=ps,node=o["guest_node"],volume=o["volume"],root_volume=selected[n]["root"])
        docs[n+"-install"]=doc(dict(schema="community-00001-root-only-guest-stage/1",case=seat,
                                   installed_kit=path(f["installed_kit"]),inventory=inventory))
    names={k:k+".json" for k in docs if k!="known_hosts"}|{"known_hosts":"known_hosts"}
    operator=dict(schema="community-00001-sole-operator/1",package=package,
                  inputs={k:dict(path=output+"/"+names[k],raw_sha=sha(docs[k])) for k in ("plan","aws_private","cost","boot","authority")},
                  native=dict(**native,stock_source_pins=CONTROLLER,review_sha=ip["review.zip"],
                              observation_sha=ip["plan.json"],guest_stop=guest),
                  courier=path(f["courier"]),claims=path(f["claims"]))
    docs["operator"]=doc(operator);names["operator"]="operator.json"
    files={names[k]:b for k,b in docs.items()}
    files["SHA256SUMS"]="".join(sha(b)+"  "+n+"\n" for n,b in sorted(files.items())).encode()
    return files

def read_private(p,want):
    path(str(p));pin(want)
    require(p.resolve()==p,"symlink-input")
    fd=os.open(p,os.O_RDONLY|os.O_NONBLOCK|os.O_NOFOLLOW)
    try:
        s=os.fstat(fd)
        require(stat.S_ISREG(s.st_mode) and s.st_uid==os.geteuid() and stat.S_IMODE(s.st_mode)==0o600
                and 0<s.st_size<=8*1024*1024,"not-private-input")
        with os.fdopen(os.dup(fd),"rb") as f:b=f.read(s.st_size+1)
        t=lambda v:(v.st_dev,v.st_ino,v.st_size,v.st_mtime_ns)
        require(len(b)==s.st_size and t(s)==t(os.fstat(fd))==t(p.lstat()) and sha(b)==want,"input-pinned-bytes-disagree")
        return b
    finally:os.close(fd)

def emit(output,files):
    p=Path(output);d=p.parent
    s=d.lstat()
    require(d.resolve()==d and s.st_uid==os.geteuid() and stat.S_ISDIR(s.st_mode)
            and stat.S_IMODE(s.st_mode)==0o700,"output-parent-not-private")
    os.mkdir(p,0o700)  # Exclusive; never overwrite. Partial output has no SHA256SUMS.
    root=os.open(p,os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        for n,b in files.items():
            fd=os.open(n,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=root)
            with os.fdopen(fd,"wb") as f:f.write(b);f.flush();os.fsync(f.fileno())
        os.fsync(root)
    finally:os.close(root)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("preview","assemble"))
    p.add_argument("--input",required=True,type=Path);p.add_argument("--input-sha",required=True)
    p.add_argument("--authority",type=Path);p.add_argument("--authority-sha")
    a=p.parse_args()
    try:
        spec=decode(read_private(a.input,a.input_sha))
        if a.mode=="preview":
            require(a.authority is a.authority_sha is None,"preview-needs-no-authority")
            print(assemble(spec)["plan_sha"]);return
        proof=read_private(a.authority,a.authority_sha)
        files=assemble(spec,proof,a.authority_sha)
        emit(spec["files"]["output"],files)
        print(sha(files["operator.json"]))
    except (ValueError,OSError,KeyError,TypeError,AttributeError,decimal.InvalidOperation):
        raise SystemExit("HOLD: private assembly input, authority, or pinned scope did not match") from None
if __name__=="__main__":main()
