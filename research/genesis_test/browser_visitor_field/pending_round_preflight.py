"""Signer-free, frozen H2 pending journal preflight. No service/restore commands."""
from contextlib import closing
from hashlib import sha256
import os,sqlite3,stat
from pathlib import Path

from cryptogenesis.codec import canonical,loads
from cryptogenesis.submission import transaction_id
from qualification.distributed_peer import ROUND_LIMIT,check_packet,verify_timeout
from qualification.live_admission import LiveRoutes
from qualification.round_transcript import DOMAIN,PHASES
from exact_id_evidence import observe_copy,read

# Expected tables from the exact stock sustained implementation, not created here.
SCHEMA={
 "anchor":[("id","INTEGER",0,1),("data","BLOB",1,0)],
 "votes":[("number","INTEGER",0,1),("phase","INTEGER",0,2),("proposal","TEXT",1,0),("signatures","BLOB",1,0)],
 "candidates":[("round","INTEGER",0,1),("record","BLOB",1,0)],
 "peer_state":[("name","TEXT",0,1),("record","BLOB",1,0)],
 "peer_outbox":[("name","TEXT",0,1),("record","BLOB",1,0)],
 "peer_timeouts":[("number","INTEGER",0,1),("proof","BLOB",1,0)],
 "prevote_certificates":[("number","INTEGER",0,1),("record","BLOB",1,0)],
}
class PendingGateHold(ValueError):
    def __init__(self, category):
        self.category=category
        super().__init__("HOLD: "+category)

TABLE_DECLARATIONS={
 "anchor":"id INTEGER PRIMARY KEY, data BLOB NOT NULL",
 "votes":"number INTEGER, phase INTEGER, proposal TEXT NOT NULL, signatures BLOB NOT NULL, PRIMARY KEY (number, phase)",
 "candidates":"round INTEGER PRIMARY KEY, record BLOB NOT NULL",
 "peer_state":"name TEXT PRIMARY KEY, record BLOB NOT NULL",
 "peer_outbox":"name TEXT PRIMARY KEY, record BLOB NOT NULL",
 "peer_timeouts":"number INTEGER PRIMARY KEY, proof BLOB NOT NULL",
 "prevote_certificates":"number INTEGER PRIMARY KEY, record BLOB NOT NULL",
}
def ddl(s):
    # SQLite may strip IF NOT EXISTS in its persisted schema entry.
    return "".join(s.lower().split()).replace("createtableifnotexists","createtable",1)

def need(v,category="invalid-stock-journal-evidence"):
    if not v: raise PendingGateHold(category)

def preflight_copy(root,seat,reference,authenticated_h2,snapshot,owned):
    """Frozen copy internals. Use only with independently authenticated source."""
    try: observed=observe_copy(root,seat,reference,snapshot,owned)
    except (OSError,ValueError,sqlite3.Error,KeyError,TypeError,AttributeError):
        raise PendingGateHold("retained-store-not-qualified") from None
    need(authenticated_h2.height==2 and authenticated_h2.tip==reference["rows"][1][1]
         and authenticated_h2.chain_id==reference["chain"] and len(observed["rows"])==2
         and observed["rows"]==[list(x) for x in reference["rows"][:2]]
         and reference["known"][observed["floor"]]==2,"assumed-H2-floor-not-qualified")
    need(observed["queue"]=="exact-id","exact-queue-not-qualified")
    need(observed["round"]=="unobserved","active-round-not-observed")
    marker=root/"active.json"
    need(os.path.lexists(marker),"missing-active-marker")
    need(owned(marker,stat.S_ISREG).st_dev==root.stat().st_dev and loads(read(marker,128))==3,
         "wrong-active-marker")
    journal=root/seat/"round-3.db"
    need(os.path.lexists(journal),"missing-round-journal")
    js=owned(journal,stat.S_ISREG)
    need(js.st_dev==root.stat().st_dev and js.st_size>0,"round-journal-not-qualified")
    rules=LiveRoutes(authenticated_h2,governed=True)
    cap=authenticated_h2.round_envelope_budget
    limit=getattr(rules,"round_limit",ROUND_LIMIT)
    commitment=sha256()
    def decode(blob):
        value=loads(blob,max_bytes=cap)
        need(canonical(value,max_bytes=cap)==blob)
        return value
    def collect(table,db,query,rows_limit):
        # Every query is fixed and local-only; an unexpected cardinality is HOLD.
        # The sustained stock round number can approach SQLite's signed max.
        # Stream using native SQLite's unbounded sentinel and enforce the stock
        # structural cardinality in Python; never invent a smaller round cap.
        for i,row in enumerate(db.execute(query,(-1,))):
            need(i<rows_limit)
            evidence=[table,*[sha256(v).hexdigest() if type(v) is bytes else v for v in row]]
            commitment.update(canonical(evidence)+b"\n")
            yield row
    def announcement(record,number):
        rules.announcement(record)
        txs=record["body"]["transactions"]
        need(record["packet"]["round"]==number and type(txs) is list and len(txs)==1
             and transaction_id(txs[0])==reference["id"])
        candidates[record["packet"]["proposal"]]=record["body"]
    candidates={}
    with closing(snapshot(journal)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        objects=db.execute("SELECT type,name FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%' LIMIT 8").fetchall()
        need(set(objects)=={("table",n) for n in SCHEMA} and len(objects)==len(SCHEMA),"incompatible-existing-schema")
        for n,cols in SCHEMA.items():
            sql=db.execute("SELECT sql FROM sqlite_schema WHERE type='table' AND name=?",(n,)).fetchone()
            need(sql is not None and ddl(sql[0])==ddl(f"CREATE TABLE {n} ({TABLE_DECLARATIONS[n]})"),
                 "incompatible-existing-schema")
            got=db.execute("SELECT name,type,\"notnull\",pk FROM pragma_table_info(?) ORDER BY cid",(n,)).fetchall()
            need(got==cols,"incompatible-existing-schema")
        a=list(collect("anchor",db,"SELECT id,data FROM anchor ORDER BY id LIMIT ?",1))
        need(a==[(1,canonical({"fixture":rules.anchor,"validator":seat}))],"wrong-round-anchor")
        states=list(collect("state",db,"SELECT name,record FROM peer_state ORDER BY name LIMIT ?",3))
        # This gate is intentionally pre-decision only. Already-retained
        # decision/finality needs its own certified-evidence recovery branch.
        need(all(n=="round" and type(v) is int and 0<=v<=limit for n,v in states),"existing-decision-or-unknown-peer-state")
        number=states[0][1] if states else 0
        for i,raw in collect("candidate",db,"SELECT round,record FROM candidates ORDER BY round LIMIT ?",limit+1):
            need(type(i) is int and 0<=i<=number)
            announcement(decode(raw),i)
        for i,raw in collect("prevote",db,"SELECT number,record FROM prevote_certificates ORDER BY number LIMIT ?",limit+1):
            need(type(i) is int and 0<=i<=number)
            v=decode(raw);need(set(v)=={"announcement","proof"}); announcement(v["announcement"],i)
            proof=v["proof"];p=v["announcement"]["packet"]
            need(proof["phase"]=="prevote" and proof["round"]==i and proof["proposal"]==p["proposal"])
            rules.verify(proof)
        timeout=list(collect("timeout",db,"SELECT number,proof FROM peer_timeouts ORDER BY number LIMIT ?",1))
        need((not timeout and number==0) or (len(timeout)==1 and timeout[0][0]==number-1 and number>0))
        for i,raw in timeout: verify_timeout(rules,i,decode(raw))
        for key,raw in collect("outbox",db,"SELECT name,record FROM peer_outbox ORDER BY name LIMIT ?",(limit+1)*5):
            v=decode(raw)
            need(v["validator"]==seat and v["kind"]!="application" and type(v.get("round")) is int
                 and 0<=v["round"]<=number and key==f"{v['kind']}/{v.get('round')}")
            check_packet(rules,v,candidates)
        for i,phase,proposal,raw in collect("vote",db,"SELECT number,phase,proposal,signatures FROM votes ORDER BY number,phase LIMIT ?",(limit+1)*2):
            need(type(i) is type(phase) is int and 0<=i<=number and phase in (0,1) and proposal in candidates)
            body=rules.body(i,PHASES[phase],proposal)
            v=rules.vote_packet(seat,i,PHASES[phase],proposal)
            rules.authorize_packet({**v,"signatures":decode(raw)},DOMAIN+canonical(body))
    return {"schema":"community-00001-pending-round-preflight/1","seat":seat,"id":reference["id"],
            "parent":authenticated_h2.tip,"binding":observed["binding"],"queue":"one-exact-id",
            "journal":"existing-bound-predecision", "commitment":commitment.hexdigest(),
            "resubmit_authorized":False}

def preflight_mount(mount,seat,reference,authenticated_h2,snapshot,owned):
    need(mount==mount.resolve(strict=True) and mount.is_mount()
         and os.statvfs(mount).f_flag & os.ST_RDONLY)
    return preflight_copy(mount/"community-00001-live",seat,reference,authenticated_h2,snapshot,owned)
