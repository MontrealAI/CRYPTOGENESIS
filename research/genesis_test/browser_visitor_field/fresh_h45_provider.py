"""Fresh H4/H5 provider/window check, no provider mutation API or simulated authority.

The existing Mac Studio provider adapter must independently authenticate the
reported controls and compare them with actual AWS readback, not populate this
schema from the plan. This module prepares/checks evidence only.
"""
from hashlib import sha256
from cryptogenesis.codec import canonical, loads
from guarded_h2_round import RUNTIME, SEATS, ensure
from payment_provider_stdio import pin

STAGES=("stopped","validators-only","gateway-ready","closed")
GENESIS="91a46050af0da613c3f6f7e885c7f58dcec8f7ee0c9f3992f70704af4b724a70"
H3="0acc258fcc7daeba04d5abf8123a2985b11ce5d96953ca921133e31ec63da4985deb10f07072e9a3581e7ce24eef2871:35fb72f310860d449c954e5bf7e354dacd5ef105a59579ecc0e09c31aa313f963fd4487f5c34ce3282bfe28cab21a2fe"
ACTION={"test_only":True,"fresh_payments":1,"recipient":"alice","amount":7,"fee":9,
        "new_grant":True,"grant_count":1,"grant_nonce":1,"grant_amount":100,
        "grant_fee":14,"grant_height":4,"payment_height":5,"original_wallet_excluded":True,"new_genesis":False,"public_opening":False,
        "additional_instances":False,"incremental_cad_cents":0}


def digest(doc):return sha256(canonical(doc)).hexdigest()


def inspect(plan):
    ensure(set(plan)=={"schema","run","runtime","genesis","floor","bundle","bootstrap","gateway_build",
          "owner_source","seats","gateway","stop","cleanup","baseline","approved_from","expires","action","sponsor_scope","owner_channel","phone_route"}
           and plan["schema"]=="community-00001-private-fresh-h45-provider-plan/1"
           and plan["runtime"]==RUNTIME and plan["genesis"]==GENESIS and plan["floor"]==H3
           and canonical(plan["action"])==canonical(ACTION)
           and all(pin(plan[k]) for k in ("run","bundle","bootstrap","gateway_build","owner_source","baseline","sponsor_scope","owner_channel","phone_route"))
           and type(plan["approved_from"]) is type(plan["expires"]) is int
           and 0<plan["approved_from"]<plan["expires"],"invalid exact private H4/H5 plan")
    ensure(set(plan["seats"])==set(SEATS),"require four original validators")
    for row in plan["seats"].values():
        ensure(set(row)=={"host","volume","fingerprint","binding","approval"}
               and all(pin(v) for v in row.values()),"unbound original validator")
    for k in ("host","volume","fingerprint","binding","approval"):
        ensure(len({row[k] for row in plan["seats"].values()})==4,"shared original validator binding")
    gateway=plan["gateway"]
    ensure(set(gateway)=={"host","fingerprint"} and all(pin(v) for v in gateway.values()),"unbound gateway")
    hosts={row["host"] for row in plan["seats"].values()}|{gateway["host"]}
    ensure(len(hosts)==5,"gateway is not separate")
    stop,cleanup=plan["stop"],plan["cleanup"]
    ensure(set(stop)=={"control","targets","at"} and set(cleanup)=={"control","at"}
           and pin(stop["control"]) and pin(cleanup["control"])
           and stop["control"]!=cleanup["control"] and set(stop["targets"])==hosts
           and len(stop["targets"])==5
           and type(stop["at"]) is type(cleanup["at"]) is int
           and plan["approved_from"]<stop["at"]<=cleanup["at"]<=plan["expires"],
           "independent STOP and removal are not bound to the original five and the approved window")
    return {"plan_sha":digest(plan),"stage":"inactive","can_activate":False}


def verify(plan, observation, challenge, phase, earliest, now):
    """Validate an already authenticated provider observation; never manufacture it."""
    base=inspect(plan)
    ensure(phase in STAGES and type(earliest) is type(now) is int and pin(challenge)
           and set(observation)=={"challenge","plan_sha","observed_at","hosts","stop","cleanup","baseline",
                                 "temporary_rules","budget_cad_cents","free_plan","phase","gateway_private"}
           and observation["challenge"]==challenge and observation["plan_sha"]==base["plan_sha"]
           and observation["phase"]==phase and type(observation["observed_at"]) is int
           and earliest<=observation["observed_at"]<=now
           and observation["baseline"]==plan["baseline"] and observation["free_plan"] is True
           and type(observation["budget_cad_cents"]) is int and observation["budget_cad_cents"]==0,
           "unverified, stale or out-of-scope provider result")
    expected={}
    for row in plan["seats"].values():
        expected[row["host"]]=dict(volume=row["volume"],fingerprint=row["fingerprint"],
          status="stopped" if phase in ("stopped","closed") else "running")
    gateway=plan["gateway"]
    expected[gateway["host"]]=dict(volume=None,fingerprint=gateway["fingerprint"],
                                  status="running" if phase=="gateway-ready" else "stopped")
    ensure(observation["hosts"]==expected,"original host/volume/provider status differs")
    armed=phase!="closed"
    ensure(observation["stop"]==dict(plan["stop"],armed=armed)
           and observation["cleanup"]==dict(plan["cleanup"],armed=armed)
           and observation["temporary_rules"] is (phase=="gateway-ready")
           and observation["gateway_private"] is (phase=="gateway-ready"),
           "independent cutoff, access cleanup or gateway privacy was not verified")
    if armed:
        ensure(plan["approved_from"]<=now<plan["stop"]["at"],"approved private run is not current")
    else:
        ensure(earliest>=plan["approved_from"],"closure evidence predates run")
    return loads(canonical(observation))
