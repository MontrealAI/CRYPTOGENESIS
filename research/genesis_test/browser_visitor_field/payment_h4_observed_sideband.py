"""Fixed private sideband for the independently seen returning-wallet ID.

The frame stream cannot write this marker. Exact authority and independently
authenticated edge observation are prerequisites. This code builds a command;
it performs no external reads, execution or transfer.
"""
import re
import shlex

from cryptogenesis.codec import canonical, loads
from cryptogenesis.submission import transaction_id
import payment_h4_controller as controller
import payment_provider_gate as provider
from payment_provider_stdio import checked_scope


def candidate_marker(funded, scope, scope_pin, observed, wire, challenge, earliest, now):
    """Correlate trusted edge readback with the exact received browser envelope.

    The caller must independently authenticate edge observation provenance.
    Native validator admission still verifies the original signature.
    """
    controller.shape(observed, "scope run challenge observed_at payment_id envelope origin")
    scope=checked_scope(scope,scope_pin)
    controller.need(controller.pin(challenge) and observed["challenge"] == challenge
         and observed["scope"] == scope_pin and observed["run"] == scope["run"]
         and type(earliest) is type(now) is type(observed["observed_at"]) is int
         and earliest<=observed["observed_at"]<=now<scope["stop"]
         and controller.pin(observed["payment_id"]),
         "payment was not independently observed in this window")
    head=funded["head"]
    controller.need(head.height==3 and head.tip==scope["h3_tip"]==provider.H3
         and type(wire) is bytes and 0<len(wire)<=head.round_envelope_budget
         and controller.h(wire)==observed["envelope"], "not the original H3 browser input")
    envelope=loads(wire,max_bytes=head.round_envelope_budget)
    txid=transaction_id(envelope)
    body=envelope["body"]
    controller.need(txid==observed["payment_id"]
         and wire in (canonical(envelope,max_bytes=head.round_envelope_budget),
                      canonical(envelope,max_bytes=head.round_envelope_budget)+b"\n")
         and body["kind"]=="transfer" and body["actor"]==funded["grant_account"]
         and body["chain_id"]==head.chain_id and type(body["nonce"]) is int and body["nonce"]==0
         and canonical(body["payload"])==canonical({"to":"alice","amount":7,"fee":9}),
         "not the one authorized returning wallet payment")
    return canonical({"run":scope["run"],"scope":scope_pin,"payment_id":txid})+b"\n"


ROOT_PROGRAM=r'''
import hashlib,json,os,re,stat,sys,time
boot,run,scope,seat,decision,bar,marker,stop=sys.argv[1:]
def need(ok):
    if not ok: raise ValueError("protected observed payment marker refused")
def pin(value):
    return type(value) is str and bool(re.fullmatch("[a-f0-9]{64}",value))
def sha(data):return hashlib.sha256(data).hexdigest()
def canon(doc):return json.dumps(doc,ensure_ascii=True,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
def parse(raw):
    def pairs(items):
        d=dict(items)
        need(len(d)==len(items))
        return d
    d=json.loads(raw,object_pairs_hook=pairs)
    need(raw==canon(d))
    return d
def read_at(fd,name,limit):
    f=os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
    with os.fdopen(f,"rb") as r:
        q=os.fstat(r.fileno())
        need(stat.S_ISREG(q.st_mode) and q.st_uid==0 and stat.S_IMODE(q.st_mode)==0o600 and 0<q.st_size<=limit)
        data=r.read(limit+1)
        tail=os.fstat(r.fileno())
        need(len(data)==q.st_size and (q.st_ino,q.st_size,q.st_mtime_ns)==(tail.st_ino,tail.st_size,tail.st_mtime_ns))
        return data
def private(fd):
    q=os.fstat(fd)
    need(q.st_uid==0 and stat.S_ISDIR(q.st_mode) and stat.S_IMODE(q.st_mode)==0o700)
    return q
stop=int(stop)
need(os.geteuid()==0 and time.time()<stop and all(pin(x) for x in (boot,run,scope,decision,bar,marker))
     and seat in ("seat-a","seat-b","seat-c","seat-d"))
raw=sys.stdin.buffer.read(4097)
need(0<len(raw)<=4096 and sha(raw)==marker)
doc=parse(raw)
need(set(doc)=={"run","scope","payment_id"} and doc["run"]==run and doc["scope"]==scope and pin(doc["payment_id"]))
flags=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC
base=os.open("/run/sovereign-h4",flags)
try:
    born=private(base)
    cfg=read_at(base,"bootstrap.json",65536)
    need(sha(cfg)==boot)
    guest=parse(cfg)["guest_config"]
    need(guest["scope_pin"]==scope and guest["seat"]==seat and guest["scope"]["run"]==run
         and guest["scope"]["decision"]==decision and guest["not_before"]<=time.time()<guest["scope"]["stop"]==stop)
    operator=os.open("operator",flags,dir_fd=base)
    try:
        private(operator)
        need(sha(read_at(operator,"operator-barrier.json",4096))==bar)
        original=os.stat("/run/sovereign-h4",follow_symlinks=False)
        need((original.st_dev,original.st_ino)==(born.st_dev,born.st_ino) and time.time()<stop)
        n="observed-payment.json"
        mode=os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC
        fd=os.open(n,mode,0o600,dir_fd=operator)
        with os.fdopen(fd,"wb") as out:
            out.write(raw);out.flush();os.fsync(out.fileno())
        os.fsync(operator)
        need(time.time()<stop and read_at(operator,n,4096)==raw)
        print("H4 OBSERVATION STAGED "+marker,flush=True)
    finally:
        os.close(operator)
finally:
    os.close(base)
'''


def scoped_observed_argv(plan,decision,decision_sha,transport,known_hosts,who,
                         provider_readback,route,gateway,challenge,earliest,now,
                         seat,active_packet,funded,observed,wire,observed_challenge,observed_earliest):
    """Build the sideband argv and exact bytes; never send them."""
    from payment_boot_delivery import decode
    from payment_h4_active_delivery import active
    controller.validate_plan(plan,decision,decision_sha,transport,known_hosts,now)
    controller.shape(who,'Account Arn')
    controller.need(who['Account']==transport['account'] and type(who['Arn']) is str
         and re.fullmatch(r'arn:aws:(?:sts|iam)::'+transport['account']+r':[A-Za-z0-9+=,.@_/-]+',who['Arn'])
         and provider.digest({'operator':who['Arn']})==transport['operator'],
         "unexpected authenticated Mac principal")
    provider.verify(plan,decode(provider_readback),challenge,'gateway-ready',earliest,now)
    origin=controller.ready_route(plan,route,gateway,challenge,earliest,now)
    controller.need(seat in provider.SEATS and active_packet["seat"]==seat
         and active_packet["run"]==plan["run"] and active_packet["decision"]==decision_sha
         and observed["origin"]==origin, "active seat or observed edge origin differs")
    _,cfg=active(active_packet["wire"],active_packet["wire_pin"],active_packet["bootstrap_pin"],
                 plan["run"],seat,decision_sha,active_packet["scope"],active_packet["barrier_pin"])
    scope=cfg["guest_config"]["scope"]
    expect={"run":plan["run"],"decision":decision_sha,"stop":plan["stop"]["at"],
            "h3_tip":provider.H3,"devices":{n:r["volume"] for n,r in plan["seats"].items()}}
    controller.need(scope==expect and all(cfg["guest_config"][k]==transport["seats"][seat][k]
         for k in ("node","volume","root_volume")), "original seat mapping changed")
    marker=candidate_marker(funded,scope,active_packet["scope"],observed,wire,observed_challenge,observed_earliest,now)
    marker_pin=controller.h(marker)
    cmd=shlex.join(["sudo","-n","--","/usr/bin/python3","-ISB","-c",ROOT_PROGRAM,
        active_packet["bootstrap_pin"],plan["run"],active_packet["scope"],seat,decision_sha,
        active_packet["barrier_pin"],marker_pin,str(plan["stop"]["at"])])
    return controller._pinned_ssh(transport,plan,seat,cmd,now),marker,marker_pin


def claim_observed_argv(private_claims,**inputs):
    argv,marker,pin=scoped_observed_argv(**inputs)
    controller._claim(private_claims,inputs,"observed",pin)
    return argv,marker,pin
