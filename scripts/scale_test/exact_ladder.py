"""Single-host, valueless TEST geometry and admission. Never launch from a projection."""
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
POLICY = json.loads((HERE / "exact-policy.json").read_bytes())
SCHEMA = "docket-184-exact-v2"
FIRST = dict(n=250,run=49015875901,source="09bb59d284a8f2a72590a03607644802d57d142d",
             tree="599bb3a310fc1d939534b5defa34926d25db9fac",
             host_pin="d31023b3d912c9c6d7387bd35639866a5063c5e797702fb0236524486bce7008")


# Historical readers still need the original branch. It is never a live input.
RECOVERY_REF = "research/docket-184-exact-250-a3"
# Set the fresh ref only in the reviewed, remeasured producer registration.
# Bind the separate result only after authenticating both successful jobs.
LIVE_250_REF = None
QUALIFIED_250 = None
# Immutable historical plans remain readable. A sealed adverse inventory
# cannot become a predecessor through a newly supplied verified-250.json.
FAILED_250 = frozenset({FIRST["run"],49029348953,49030351092})


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def recovery_basis():
    raw = (HERE/"recovery-basis.json").read_bytes()
    require(sha256(raw).hexdigest() == "1fd6178d634bc3be3c5a29f8d06dd3834c7a3a61b8a243f920787330176ac712",
            "changed original pair or failed trace")
    return json.loads(raw)


def recovery_ref(branch, run):
    match = re.fullmatch(r"research/docket-184-exact-250-a([1-9][0-9]*)", branch or "")
    require(match and int(match[1]) > 3 and branch == LIVE_250_REF
            and type(run) is int and run > 0 and run not in FAILED_250,
            "wrong registered recovery or failed 250 run")


def require_qualified_250(previous, branch):
    recovery_ref(branch, previous["run"])
    require(QUALIFIED_250 is not None and QUALIFIED_250["branch"] == branch
            and previous == QUALIFIED_250["previous"] and previous["n"] == 250,
            "missing or different qualified 250 receipt")


def check_250_route(previous, record):
    require_qualified_250(previous, LIVE_250_REF)
    for field, actual in (("draw_sha256", record.get("participation",{}).get("draw_sha256")),
                          ("route_pin", record.get("route_pin"))):
        require(isinstance(actual,str) and re.fullmatch("[0-9a-f]{64}",actual)
                and actual == QUALIFIED_250[field], "unbound 250 " + field)
    require(record.get("previous") == previous, "different grouped 250 predecessor")


def live_request(req):
    stage = registration(req)
    if req["target"] == 250:
        require(LIVE_250_REF is not None and QUALIFIED_250 is None,
                "no outstanding fresh 250 registration")
    if req["target"] == 256:
        require(req["previous"]["run"] not in FAILED_250,"failed 250 has no live successor")
        require_qualified_250(req["previous"], LIVE_250_REF)
    return stage


def successor(previous):
    require(type(previous) is int and (previous == 250 or previous >= 256 and
            previous & (previous - 1) == 0), "wrong predecessor")
    return 256 if previous == 250 else previous * 2


def geometry(n, policy=POLICY):
    p = policy["rotations"]
    f, b, d = (p[k] for k in ("founding","fault","duty"))
    require(type(n) is int and (n == 250 or n >= 256 and n & (n-1) == 0) and policy["asset"] == "TEST"
            and policy["topology"] == POLICY["topology"] and p["coverage_first"] is True
            and p["disjoint"] is True, "unregistered rung or topology")
    require(all(type(k) is int for k in (f,b,d,p["minimum_epochs"])) and (f,b) == (4,5)
            and 4 <= d <= b and p["minimum_epochs"] >= 160, "incompatible certified fault policy")
    # Epoch two's incoming seats sign the first post-fault pair. The final
    # incoming committee has no outgoing duties in the observation interval.
    epochs = max(p["minimum_epochs"], 3 + (n-f+d-1)//d)
    sizes = [b,f] + [d]*(epochs-2)
    last = 2*n+2*(epochs-2)
    return dict(operators=n,epochs=epochs,first=2*n+1,last=last,terminal=last+3,
                handoff=2*n-3,settlement=2*n-2,retirement=last+1,rotation=last+2,
                duties=2*sum(sizes[1:-1]),founding=f,election_sizes=sizes,
                quorum_by_size={str(k): 2*k//3+1 for k in set(sizes)},coverage_first=True,disjoint=True)


def registration(request):
    previous = request["previous"]
    n = request["target"]
    require(set(request) == {"target","policy","previous"} and request["policy"] == POLICY
            and type(n) is int and (previous == recovery_basis()["previous"] if n == 250
                                    else n == successor(previous["n"])) and type(previous["run"]) is int and previous["run"] > 0,
            "stage, policy or predecessor mismatch")
    require(set(previous) == set(FIRST) | {"inventory_pin","verified_pin"}, "unexpected predecessor input")
    for k in ("source","tree","inventory_pin","verified_pin","host_pin"):
        require(re.fullmatch("[0-9a-f]{%d}" % (40 if k in ("source","tree") else 64), previous[k]),
                "noncanonical external pin")
    if previous["n"] == 250 and previous["run"] != FIRST["run"]:
        # Committed in the next registration only after grouped_history.check.
        external = HERE/"verified-250.json"
        require(previous["run"] not in FAILED_250 and external.is_file()
                and previous == json.loads(external.read_bytes())
                and all(previous[k] != FIRST[k] for k in ("source","tree","host_pin")),
                "unregistered 250 recovery")
    elif previous["n"] == 250:
        # Preserve historical read-only fixtures. Live admission refuses this run.
        require(all(previous[k] == v for k,v in FIRST.items()), "250 run, source or admission changed")
    return geometry(n,request["policy"])


def remaining(plan, free_bytes, available_kib):
    """Recheck real needs after publication. Slack is usable, not a second reservation."""
    p = plan["projection"]
    storage = plan["storage"]
    need = p["working_bytes"] + storage["staging_replay"] + storage["os_floor"]
    ram = p["peak_pss_kib"] + plan["os_reserve_kib"]
    return dict(expected_working_bytes=p["working_bytes"], staging_bytes=storage["staging_replay"],
                floor_bytes=storage["os_floor"], expected_pss_kib=p["peak_pss_kib"],
                reserve_kib=plan["os_reserve_kib"], free_bytes=free_bytes, available_kib=available_kib,
                missing_bytes=max(0,need-free_bytes), missing_kib=max(0,ram-available_kib))


def assess(projection, host, seconds):
    rule = POLICY["capacity"]
    n = projection["target"]
    free, memory, cpu = host["free_bytes"], host["available_kib"], host["effective_cores"]
    keep = ceil(memory*rule["ram_headroom_percent"]/100)
    floor = ceil(free*rule["storage_headroom_percent"]/100)
    reserve = projection["staging_replay_bytes"]
    if n >= 256:
        package = host.get("route",{}).get("package_space",0)
        # Calibrated package space excludes the export it is reading.
        reserve = max(reserve,projection["producer_overlap"]["terminal_export"]+package)
    pss, working = memory-keep, free-floor-reserve
    # Price the complete projection first. Allocate only the part of the
    # surplus that still fits with the registered uncertainty margin.
    # Keep the immutable 250 envelope byte-compatible.
    unallocated = 0
    if n >= 256:
        slack = max(0,working-projection["working_bytes"])
        unallocated = slack - slack*100//(100+rule["projection_margin_percent"])
        working -= unallocated
    proof = max(0, working-projection["working_bytes"]+projection["proof_bytes"])
    require(cpu > 0 and 0 <= host["busy_fraction"] <= 1, "invalid CPU measurement")
    needed = max(projection["comparable_host_seconds"],ceil(projection["projected_cpu_seconds"]/cpu))
    deficits = dict(additional_workspace_bytes=max(0,projection["working_bytes"]-working),
                    additional_pss_kib=max(0,projection["peak_pss_kib"]-pss),
                    additional_campaign_seconds=max(0,needed-seconds),
                    additional_inodes=max(0,3*n*projection["geometry"]["terminal"]+100*n-host["free_inodes"]),
                    additional_descriptors=max(0,n+100-host["fd_soft"]),
                    additional_tasks=0 if host["spare_tasks"] is None else max(0,4*n+50-host["spare_tasks"]))
    deficits.update(host.get("route_deficits",{}))
    holds = [k for k,v in deficits.items() if v]
    if host["busy_fraction"]*100 > rule["max_busy_percent"]:
        holds.append("competing CPU load")
    return dict(hold=holds, deficits=deficits, proof=proof, pss=pss, keep=keep,
                unallocated=unallocated, reserve=reserve,
                floor=floor, working=working, projected_seconds=needed)


def before_workers(plan, host):
    """Recheck consumable resources using the already committed OS reserves."""
    original = plan["host"]
    require(all(host[k] == original[k] for k in ("run","attempt","effective_cores","affinity"))
            and original.get("cpu_max") == host.get("cpu_max")
            and original["sampled_at"] < host["sampled_at"], "changed host or stale sample")
    require(0 <= host["busy_fraction"] <= 1, "invalid CPU load")
    left = original["stop_at"]-host["sampled_at"]
    fresh = assess(plan["projection"], host, left)
    delta = remaining(plan,host["free_bytes"],host["available_kib"])
    deficits = fresh["deficits"]
    # Never shrink or raise reserves in response to ordinary drift.
    deficits.update(additional_workspace_bytes=delta["missing_bytes"],
                    additional_pss_kib=delta["missing_kib"])
    delta.update(deficits=deficits, busy_fraction=host["busy_fraction"],
                 hold=any(deficits.values()) or "competing CPU load" in fresh["hold"]
                 or left <= plan["projected_seconds"])
    return delta


def budget(request, projection, host, source, tree):
    if __package__:
        from . import host_ladder as ladder, successor_capacity as sc
    else:
        import host_ladder as ladder, successor_capacity as sc
    stage = registration(request)
    prev = request["previous"]
    expected = sc.recovery_projection() if request["target"] == 250 else sc.project(
        prev["n"], **projection["measurements"])
    if request["target"]==250 and "combined_trial" in projection:
        if __package__:
            from . import combined_250
        else:
            import combined_250
        expected=combined_250.price(expected)
    require(expected == {k:v for k,v in projection.items() if k != "prior"}
            and stage == expected["geometry"] and host["run"] != prev["run"]
            and all(projection["prior"][k] == v for k,v in prev.items()), "unbound projection")
    fit = assess(projection,host,host["stop_at"]-host["sampled_at"])
    reserve = fit["reserve"]
    storage = dict(os_floor=fit["floor"],staging_replay=reserve,working=fit["working"])
    if request["target"] >= 256:
        storage["unallocated"] = fit["unallocated"]
    return dict(asset="TEST",schema=SCHEMA,stage=stage,request=request,projection=projection,
                host=host,limits=dict(ladder.cap.LIMITS,peak_pss_kib=fit["pss"],
                    max_average_cpu_cores=host["effective_cores"],
                    minimum_workspace_free_bytes=fit["floor"]+reserve),
                source=source,tree=tree,wheel=ladder.WHEEL,inventory=ladder.INVENTORY,
                provider=ladder.PROVIDER,runtime=dict(ladder.cap.PLAN["runtime"],
                    public_proof_reservation_bytes=fit["proof"]),
                storage=storage,
                os_reserve_kib=fit["keep"],hold=fit["hold"],deficits=fit["deficits"],
                projected_seconds=fit["projected_seconds"])


def validate(plan,n,source,tree):
    expected = budget(plan["request"],plan["projection"],plan["host"],source,tree)
    require(not plan["hold"] and plan["host"]["attempt"] == 1 and plan["host"]["run"] > 0
            and plan["stage"]["operators"] == n and json.dumps(plan,sort_keys=True,allow_nan=False)
            == json.dumps(expected,sort_keys=True,allow_nan=False), "invalid exact TEST envelope")


def bind_genesis(genesis,stage):
    from cryptogenesis import native_committee_handoff as election
    policy = genesis["validator_roster_policy"]["policy"]
    require(policy["eligibility_rules"] == election.SINGLE_POOL_COVERAGE
            and policy["minimum_active"] == stage["founding"]
            and policy["maximum_active"] == stage["election_sizes"][0]
            and genesis["native_asset"]["symbol"] == "TEST"
            and "financial_authority" not in genesis, "wrong chain-bound coverage policy")
