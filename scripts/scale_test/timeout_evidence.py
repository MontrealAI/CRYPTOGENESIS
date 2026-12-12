"""Installed TEST collector diagnostics. Only after failure, while peers still exist."""
from contextlib import closing, contextmanager
from hashlib import sha256
import os
from pathlib import Path
import signal
import sqlite3
import sys
from threading import main_thread, current_thread
from time import monotonic_ns
from unittest.mock import patch

from cryptogenesis import codec, ledger, wallet
from cryptogenesis.wallet_storage import sync_directory
from qualification import proof_components as components
from qualification.round_transcript import DOMAIN, PHASES
from qualification.unified_network import verify_certified
from qualification.unified_rules import Routes, StandardNativeLedger


class Expired(BaseException):
    pass


@contextmanager
def limit(seconds):
    """Linux installed collector only. Never replace another owner's timer."""
    def stop(*_):
        raise Expired()

    if current_thread() is not main_thread() or signal.getitimer(signal.ITIMER_REAL) != (0., 0.):
        raise RuntimeError("unavailable diagnostic clock")
    prior = signal.signal(signal.SIGALRM,stop)
    try:
        signal.setitimer(signal.ITIMER_REAL,seconds)
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        signal.signal(signal.SIGALRM,prior)


def read_db(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("no live local database")
    return closing(sqlite3.connect(path.absolute().as_uri()+"?mode=ro",uri=True,timeout=0))


def snapshot(peers, role, height, start):
    state = peers.state/role
    row = dict(pid=peers.peers[role].pid, observed_us=(monotonic_ns()-start)//1000)
    try:
        status = peers.status(role)  # existing reader discards stale PIDs
        row.update({k:status.get(k) for k in ("height","tip","active","store_height","initial_height")})
    except Exception as error:
        row["report_error"] = type(error).__name__
    manifest = state/"seals"/f"{height:08}"/"manifest.json"
    row["manifest_present"] = manifest.is_file()
    try:
        with read_db(state/"native"/"ledger.sqlite3") as db:
            db.execute("BEGIN")
            head = db.execute("SELECT height,id FROM blocks ORDER BY height DESC LIMIT 1").fetchone()
            row["durable_head"] = list(head) if head else None
            hit = db.execute("SELECT id FROM blocks WHERE height=?", (height,)).fetchone()
            row["durable_target"] = hit[0] if hit else None
    except Exception as error:
        row["store_error"] = type(error).__name__
    return row


def phase(row, height, target, needs_store):
    reported = row.get("height")
    if reported is not None and reported >= height:
        if reported == height and row.get("tip") != target:
            return "different-reported-tip"
        return "reported" if reported == height else "reported-ahead"
    if row.get("durable_target") is not None:
        return "durable-before-report" if row["durable_target"] == target else "different-durable-tip"
    if row["manifest_present"]:
        if needs_store and "store_error" not in row:
            return "manifest-before-durable-commit"
        return "manifest-before-report"
    return "no-target-manifest-observed"


def check_vote(parent, routes, body, role, packet):
    if role not in parent._state["validators"] or packet["validator"] != role:
        raise ValueError("foreign signer")
    proposal = ledger.block_id(body)
    if packet["proposal"] != proposal:
        raise ValueError("different proposal")
    if packet["kind"] == "application":
        parent.validate_vote(body,dict(validator=role,block_id=proposal,signatures=packet["signatures"]))
    else:
        if packet["kind"] not in PHASES:
            raise ValueError("unknown vote phase")
        msg = routes.body(packet["round"],packet["kind"],proposal)
        routes.authorize_packet(packet,DOMAIN+codec.canonical(msg))


def packets(path, routes, role):
    with read_db(path) as db:
        db.execute("BEGIN")
        if db.execute("SELECT data FROM anchor WHERE id=1").fetchone() != (
                codec.canonical(dict(fixture=routes.anchor,validator=role)),):
            raise ValueError("wrong signer journal anchor")
        records = db.execute("SELECT number,phase,proposal,signatures FROM votes ORDER BY number,phase")
        for number,index,proposal,raw in records:
            if index not in (0,1):
                raise ValueError("wrong journal phase")
            yield dict(routes.vote_packet(role,number,PHASES[index],proposal),signatures=codec.loads(raw))
        app = db.execute("SELECT record FROM peer_outbox WHERE name='application/None'").fetchone()
        if app:
            p = codec.loads(app[0])
            if p["kind"] != "application":
                raise ValueError("wrong outbox kind")
            yield {k:p[k] for k in ("validator","kind","proposal","signatures")}


def votes(peers, parent, body, folder, out):
    routes = Routes(parent,[body],prepared_timeouts=True)
    height = parent.height+1
    for role in out["outgoing"]:
        row = out["journals"][role] = dict(verified=[])
        path = peers.state/role/f"round-{height}.sqlite3"
        try:
            for i,packet in enumerate(packets(path,routes,role)):
                check_vote(parent,routes,body,role,packet)
                name = f"{role}-{i}.json"
                wallet.write_json(folder/"votes"/name,packet)
                row["verified"].append(dict(file=name,phase=packet["kind"],round=packet.get("round")))
        except Exception as error:
            row["error"] = type(error).__name__


def checked(parent, seal, body, plan=None):
    advanced = verify_certified(parent,seal)
    if seal["native_block"]["body"] != body or advanced.tip != ledger.block_id(body):
        raise ValueError("wrong intent or parent")
    if plan is not None:
        plan.check(advanced)
    return advanced


def inclusion(seal, tip):
    return dict(tip=tip,application=sorted(seal["native_block"]["certificate"]),
                prevote=sorted(seal["prevotes"]["signatures"]),
                precommit=sorted(seal["precommits"]["signatures"]))


def probe(peers, scope, body, out, folder, role, network):
    attempt = dict(role=role,via="observer" if network else "retained",result="interrupted")
    out["probes"].append(attempt)
    try:
        if network:
            record = peers.observer.packet(peers.transport.endpoints[role],scope,"seal")
        else:
            record = components.load(peers.state/role/"seals"/f"{scope['height']:08}","seal",scope)
        if not record:
            attempt["result"] = "unavailable"
            return
        seal = record["seal"]
        checked(peers.chain,seal,body,peers.plan)
        prepared = components.prepare(dict(source="peer-sync",seal=seal),"seal",scope)
        components.publish(folder/"observed",prepared)
        restored = components.load(folder/"observed","seal",scope)["seal"]
        result = checked(peers.chain,restored,body,peers.plan)
        out["certificate"] = inclusion(restored,result.tip)
        attempt["result"] = "verified"
    except Exception as error:
        attempt["result"] = type(error).__name__


def save_rows(folder, out):
    # Stream the complete roster without applying the wire message item limit
    # to an arbitrarily large concatenation of independent status records.
    digest = sha256()
    with (folder/"roles.jsonl").open("xb") as file:
        for role,row in out.pop("samples").items():
            raw = codec.canonical(dict(role=role,sample=row))+b"\n"
            file.write(raw)
            digest.update(raw)
        file.flush()
        os.fsync(file.fileno())
    sync_directory(folder)
    out["roles_sha256"] = digest.hexdigest()
    wallet.write_json(folder/"readback.json",out)


def load_rows(folder, data):
    digest = sha256()
    samples = {}
    with (folder/"roles.jsonl").open("rb") as file:
        for raw in file:
            digest.update(raw)
            packet = codec.loads(raw)
            role,row = packet["role"],packet["sample"]
            if role in samples or role not in data["expected_roles"]:
                raise ValueError("duplicate or unexpected role")
            expected = phase(row,data["scope"]["height"],data["proposal"],
                             role in data["outgoing"] or role in data["motion_members"])
            if row["phase"] != expected:
                raise ValueError("role phase differs")
            samples[role] = row
    if (data["roles_sha256"] != digest.hexdigest() or
            ("snapshot" not in data["incomplete"] and sorted(samples) != data["expected_roles"])):
        raise ValueError("missing or changed role stream")
    return samples


def diagnose(peers, item, failed_phase):
    start = monotonic_ns()
    parent = peers.chain
    scope = components.anchor(parent)
    height = scope["height"]
    folder = peers.archive/"adverse"/f"{height:08}"
    outgoing = sorted(parent._state["validators"])
    roles = sorted(peers.peers)
    order = sorted(roles,key=lambda r:r not in outgoing)
    out = dict(scope=scope,status="HOLD",phase=failed_phase,outgoing=outgoing,quorum=parent.quorum,
               expected_roles=roles,samples={},journals={},probes=[],certificate=None,incomplete=[])
    with limit(2):
        body = parent.fork().prepare_block([item])
        target = out["proposal"] = ledger.block_id(body)
        if peers.plan and target != peers.plan.tips[height]:
            raise ValueError("intent differs from forecast")
        wallet.write_json(folder/"proposal.json",body)
        incoming = out["motion_members"] = sorted(item["body"]["payload"].get("change",{}).get("members",{}))
    try:
        with limit(3):
            for role in order:
                row = snapshot(peers,role,height,start)
                row["phase"] = phase(row,height,target,role in outgoing or role in incoming)
                out["samples"][role] = row
    except (Expired,Exception) as error:
        out["incomplete"].append("snapshot")
    try:
        with limit(2):
            role = next((r for r in order if r in outgoing),None)
            if role:
                probe(peers,scope,body,out,folder,role,True)
    except Expired:
        out["incomplete"].append("observer")
    try:
        with limit(3):
            for role in order:
                if out["certificate"]:
                    break
                if out["samples"].get(role,{}).get("manifest_present",True):
                    probe(peers,scope,body,out,folder,role,False)
    except Expired:
        out["incomplete"].append("retained")
    try:
        with limit(3):
            votes(peers,parent,body,folder,out)
    except (Expired,Exception) as error:
        out["incomplete"].append("votes/"+type(error).__name__)
    out["elapsed_us"] = (monotonic_ns()-start)//1000
    with limit(1):
        save_rows(folder,out)


@contextmanager
def capture(campaign):
    """Leave deadlines and convergence predicates alone. Always re-raise."""
    collect = campaign.Peers.collect
    wait = campaign.Peers.wait
    active = {}

    def waiting(peers, predicate, reason):
        if peers in active:
            active[peers] += 1
        return wait(peers,predicate,reason)

    def collecting(peers, item, label, **kwargs):
        active[peers] = 0
        try:
            return collect(peers,item,label,**kwargs)
        except Exception:
            if active[peers]:
                try:
                    diagnose(peers,item,"all-role-report" if active[peers] == 1 else "observer-or-retention")
                except (Expired,Exception) as error:
                    print("Adverse diagnostic incomplete",type(error).__name__,file=sys.stderr)
            raise
        finally:
            del active[peers]

    with patch.object(campaign.Peers,"wait",waiting),patch.object(campaign.Peers,"collect",collecting):
        yield


def replay(root, height):
    """Keyless recheck. Never extend the successful prefix or issue a receipt."""
    folder = root/"adverse"/f"{height:08}"
    parent = StandardNativeLedger(wallet.read_json(root/"genesis.json"))
    for h in range(1,height):
        record = components.load(root/"seals"/f"{h:08}","seal",components.anchor(parent))
        parent = verify_certified(parent,record["seal"])
    scope = components.anchor(parent)
    data = wallet.read_json(folder/"readback.json")
    data["samples"] = load_rows(folder,data)
    body = wallet.read_json(folder/"proposal.json")
    if (data["scope"] != scope or data["status"] != "HOLD" or ledger.block_id(body) != data["proposal"]
            or sorted(parent._state["validators"]) != data["outgoing"] or data["quorum"] != parent.quorum):
        raise ValueError("wrong adverse anchor")
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from exact_duty import read
    forecast = read(root/"rotation-preflight.json")
    for motion in forecast["rotations"]:
        if motion["height"] == height and (data["proposal"] != motion["tip"] or
                data["motion_members"] != motion["incoming"] or data["outgoing"] != motion["outgoing"]):
            raise ValueError("wrong forecast motion")
    routes = Routes(parent,[body],prepared_timeouts=True)
    for role,row in data["journals"].items():
        for i,vote in enumerate(row["verified"]):
            name = f"{role}-{i}.json"
            if role not in data["outgoing"] or name != vote["file"]:
                raise ValueError("unexpected vote")
            packet = wallet.read_json(folder/"votes"/name)
            check_vote(parent,routes,body,role,packet)
            if (packet["kind"],packet.get("round")) != (vote["phase"],vote["round"]):
                raise ValueError("wrong signed phase")
    if bool(data["certificate"]) != (folder/"observed"/"manifest.json").is_file():
        raise ValueError("inconsistent adverse seal")
    if data["certificate"]:
        seal = components.load(folder/"observed","seal",scope)["seal"]
        advanced = checked(parent,seal,body)
        if data["certificate"] != inclusion(seal,advanced.tip):
            raise ValueError("wrong adverse certificate")
    return data


if __name__ == "__main__":
    r = replay(Path(sys.argv[1]),int(sys.argv[2]))
    print("HOLD","verified seal" if r["certificate"] else "certification unknown",
          "signed votes",sum(len(v["verified"]) for v in r["journals"].values()))
