"""Durable local TEST case and private cohort rehearsal. No network delivery or native decisions."""

from contextlib import closing, contextmanager
from hashlib import sha256
import re
import sqlite3
import time
from uuid import uuid4

from cryptogenesis import codec
from cryptogenesis.ledger import _integer, _object
from cryptogenesis.wallet_storage import private_directory
from . import civilization_origin
from .founding_bootstrap import proposal
from .founding_monetary_rehearsal import exact_allocations


ACTS = ("arrival", "initiation", "identity", "allocations", "dynasty", "constitution",
        "activation_review", "manifestation", "first_block", "opening_review")
DECISIONS = frozenset(ACTS[4:7])
CAMPAIGN = "agi-club-test-v1"
HOLD = "unavailable"
MEMBER = re.compile(r"test-[a-z0-9-]{1,40}")
ID = re.compile(r"[a-z0-9_-]{1,72}")


def digest(data):
    return sha256(codec.canonical(data)).hexdigest()


def require(test, reason):
    if not test:
        raise ValueError(reason)


def _member_key(subject):
    require(type(subject) is str and MEMBER.fullmatch(subject), "use a synthetic test- subject")
    return digest([CAMPAIGN, subject])


def profile():
    supply, allocation = exact_allocations(proposal())
    return {"denomination": "TEST", "production_authorized": False, "supply_atoms": str(supply),
            "allocations": {k: str(v) for k, v in allocation.items()}, "issuance_after_origin": "0",
            "decimals": 9, "campaign": CAMPAIGN, "schema": "sovereign.studio-test-profile.v1"}


def service_status(checkpoint, observed_at, *, now, max_age, witness=None):
    """A fail-closed display projection. No observation can confer authorization."""
    _integer(now)
    _integer(max_age, 1)
    current = False
    if checkpoint is not None:
        require(checkpoint.get("native_asset") == "TEST" and checkpoint.get("production_authorized") is False,
                "unsupported origin")
        current = (type(observed_at) is int and 0 <= observed_at <= now <= observed_at + max_age
                   and witness is not None and witness == digest(checkpoint))
    return {"network": "TEST", "checkpoint": checkpoint, "observed_at": observed_at,
            "current_local_replay": current, "witness": "independent confirmation required",
            "financial_activation": False, "commissioned": False, "public_opening": False,
            "optional_services_admitted": [], "production_authorized": False}


class Journal:
    """One writer per revision. Successful requests are replayable after a lost response."""
    def __init__(self, root, *, clock=time.time):
        self.root = private_directory(root, "private rehearsal directory required")
        self.db = self.root / "rehearsal.sqlite3"
        self.clock = clock
        require(not self.db.is_symlink(), "regular journal required")
        with self._transaction() as db:
            db.execute("CREATE TABLE IF NOT EXISTS current (id INTEGER PRIMARY KEY CHECK(id=1), data BLOB)")
            db.execute("CREATE TABLE IF NOT EXISTS commands (id TEXT PRIMARY KEY, fingerprint TEXT, "
                       "revision INTEGER UNIQUE, receipt BLOB)")
            db.execute("CREATE TABLE IF NOT EXISTS members (subject TEXT PRIMARY KEY, data BLOB)")
            if not db.execute("SELECT 1 FROM current").fetchone():
                require(not (self.root / "origin").exists(), "reconcile the retained case before starting another")
                case = uuid4().hex
                state = {"case": case, "profile": digest(profile()), "rev": 0, "step": 0,
                         "declined": None, "checkpoint": None, "observed_at": None, "local_pin": None,
                         "campaign_approved": False, "opening_rehearsed": False, "previous": "0" * 64}
                db.execute("INSERT INTO current VALUES(1,?)", (codec.canonical(state),))

    @contextmanager
    def _transaction(self):
        with closing(sqlite3.connect(self.db, timeout=30, isolation_level=None)) as db:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE")
            try:
                yield db
                db.commit()
            except BaseException:
                db.rollback()
                raise

    def _state(self, db):
        state = codec.loads(db.execute("SELECT data FROM current WHERE id=1").fetchone()[0])
        require(state["profile"] == digest(profile()), "review changed profile before resuming")
        latest = db.execute("SELECT revision,receipt FROM commands ORDER BY revision DESC LIMIT 1").fetchone()
        require((latest is None and state["rev"] == 0)
                or (latest is not None and latest[0] == state["rev"]
                    and digest(codec.loads(latest[1])) == state["previous"]
                    and codec.loads(latest[1])["state"] == digest({k: v for k, v in state.items() if k != "previous"})),
                "reconcile journal before resuming")
        return state

    def _status(self, state):
        return service_status(state["checkpoint"], state["observed_at"], now=int(self.clock()),
                              max_age=300, witness=state["local_pin"])

    def state(self):
        with self._transaction() as db:
            s = self._state(db)
            return {"case": s["case"], "revision": s["rev"], "profile": s["profile"], "terms": profile(),
                    "next": ACTS[s["step"]] if s["step"] < len(ACTS) else None,
                    "completed": list(ACTS[:s["step"]]), "declined": s["declined"],
                    "campaign_approved": s["campaign_approved"], "opening_rehearsed": s["opening_rehearsed"],
                    "services": self._status(s), "tip": s["previous"]}

    def member(self, subject):
        """Read one local projection. Only return a live invitation for the current campaign."""
        key = _member_key(subject)
        with self._transaction() as db:
            s = self._state(db)
            self._audit(db, s)
            row = db.execute("SELECT data FROM members WHERE subject=?", (key,)).fetchone()
            record = codec.loads(row[0]) if row else {"status": "unknown"}
            invitation = record.pop("invitation", None)
            now = int(self.clock())
            ready = s["campaign_approved"] and s["opening_rehearsed"] and self._status(s)["current_local_replay"]
            eligible = record["status"] in ("eligible", "invited", "accepted", "submitted") and now < record["until"]
            current = ready and eligible and record["status"] == "invited" and now < record["expires"]
            if current:
                record["invitation"] = invitation
            return {**record, "member": key, "campaign_ready": ready, "eligibility_current": eligible,
                    "invitation_current": current, "external_dispatch": False, "monetary_effects": 0,
                    "production_authorized": False}

    def command(self, request):
        _object(request, {"case", "profile", "revision", "id", "action", "args"})
        rid, action, args = request["id"], request["action"], _object(request["args"])
        require(type(rid) is str and ID.fullmatch(rid) and type(action) is str, "invalid request ID or action")
        _integer(request["revision"])
        fingerprint = digest(request)
        with self._transaction() as db:
            s = self._state(db)
            prior = db.execute("SELECT fingerprint,receipt FROM commands WHERE id=?", (rid,)).fetchone()
            if prior:
                require(prior[0] == fingerprint, "request ID already bound")
                return codec.loads(prior[1])
            require((request["case"], request["profile"], request["revision"]) ==
                    (s["case"], s["profile"], s["rev"]), "recheck current case and revision")
            if action in ACTS or action in ("observe", "campaign"):
                self._audit(db, s)
            result = self._apply(db, s, action, args)
            s["rev"] += 1
            receipt = {"revision": s["rev"], "case": s["case"], "action": action, "result": result,
                       "network": "TEST", "production_authorized": False, "request": fingerprint,
                       "previous": s["previous"], "time": int(self.clock()),
                       "state": digest({k: v for k, v in s.items() if k != "previous"})}
            s["previous"] = digest(receipt)
            db.execute("INSERT INTO commands VALUES(?,?,?,?)", (rid, fingerprint, s["rev"], codec.canonical(receipt)))
            db.execute("UPDATE current SET data=? WHERE id=1", (codec.canonical(s),))
            return receipt

    def _apply(self, db, s, action, args):
        if action == "observe":
            _object(args, set())
            require(s["checkpoint"] is not None, "there is no checkpoint to replay")
            return {"disposition": "replayed" if self._observe(s) else HOLD}
        if action in ACTS:
            require(s["step"] < len(ACTS) and ACTS[s["step"]] == action, "unexpected founding act")
            _object(args, {"decision"} if action in DECISIONS else set())
            if action in DECISIONS:
                require(args["decision"] in ("decline", "rehearse"), "explicit TEST decision required")
                if args["decision"] == "decline":
                    s["declined"] = action
                    return {"disposition": "declined"}
            s["declined"] = None
            if action == "manifestation":
                # Only disposable TEST keys. Atomic directory publication survives a lost DB response.
                proof = civilization_origin.establish(self.root, s["case"])
                s["checkpoint"] = proof
            if action == "first_block" and not self._observe(s):
                return {"disposition": HOLD}
            if action == "opening_review":
                require(self._status(s)["current_local_replay"], "refresh TEST replay first")
                if not self._observe(s):
                    return {"disposition": HOLD}
                s["opening_rehearsed"] = True
            s["step"] += 1
            return {"disposition": "rehearsed", "checkpoint": s["checkpoint"]}
        if action == "campaign":
            _object(args, {"enabled"})
            require(type(args["enabled"]) is bool, "invalid campaign switch")
            if args["enabled"]:
                require(s["opening_rehearsed"] and self._status(s)["current_local_replay"],
                        "complete and refresh the TEST rehearsal")
                self._audit(db, s)
                if not self._observe(s):
                    return {"disposition": HOLD}
            s["campaign_approved"] = args["enabled"]
            return {"disposition": "enabled" if args["enabled"] else "paused"}
        return self._cohort(db, s, action, args)

    def _observe(self, s):
        # Commit an explicit hold receipt. Raising here would roll back the hold and
        # incorrectly leave a previous successful observation usable for five minutes.
        try:
            pin = codec.canonical(s["checkpoint"])
            proof = civilization_origin.replay(self.root / "origin", codec.loads(pin))
            require(codec.canonical(proof) == pin, "TEST checkpoint disagreement")
        except Exception:
            s.update(local_pin=None, observed_at=None, campaign_approved=False)
            return False
        s.update(local_pin=digest(proof), observed_at=int(self.clock()))
        return True

    def _cohort(self, db, s, action, args):
        """Exercise local AGI Club lifecycle with synthetic subjects. There is no outbound dispatcher."""
        fields = {"enroll": {"subject", "eligible_until", "locale"}, "invite": {"subject"},
                  "accept": {"subject", "invitation", "terms"}, "decline": {"subject"},
                  "withdraw": {"subject"}, "contest": {"subject"}, "revoke": {"subject"},
                  "resolve": {"subject", "decision", "reviewer"},
                  "contribute": {"subject", "artifact_sha256", "licence", "credit"}}
        require(action in fields, "unknown TEST operation")
        _object(args, fields[action])
        now = int(self.clock())
        key = _member_key(args["subject"])
        self._audit(db, s)
        row = db.execute("SELECT data FROM members WHERE subject=?", (key,)).fetchone()
        m = codec.loads(row[0]) if row else None
        if action == "enroll":
            require(not m, "already enrolled")
            require(args["locale"] in ("en", "fr"), "unsupported locale")
            m = {"status": "eligible", "serial": 0, "locale": args["locale"],
                 "until": _integer(args["eligible_until"], now + 1), "credit": False}
        else:
            require(m is not None, "no such membership")
            if action in ("invite", "accept", "contribute"):
                require(s["campaign_approved"] and s["opening_rehearsed"] and self._status(s)["current_local_replay"],
                        "campaign on hold")
                if not self._observe(s):
                    return {"disposition": HOLD, "external_dispatch": False, "monetary_effects": 0}
                now = int(self.clock())
                require(now < m["until"], "expired eligibility")
            if action == "invite":
                require(m["status"] in ("eligible", "invited"), "subject suppressed")
                m.update(serial=m["serial"] + 1, status="invited",
                         invitation=digest([s["case"], key, m["serial"] + 1]),
                         expires=min(now + 86400, m["until"]))
            elif action == "accept":
                require(m["status"] == "invited" and now < m["expires"]
                        and args["invitation"] == m["invitation"] and args["terms"] == CAMPAIGN,
                        "current membership, invitation and consent required")
                m.update(status="accepted", terms=CAMPAIGN)
                m.pop("invitation")
            elif action == "resolve":
                require(m["status"] == "contested" and args["decision"] in ("restore", "deny"),
                        "a contested rehearsal and explicit decision are required")
                reviewer = _member_key(args["reviewer"])
                require(key != reviewer, "use a separate synthetic reviewer")
                restore = args["decision"] == "restore"
                require(not restore or now < m["until"], "expired eligibility")
                # A reinstated person must receive a fresh invitation and consent anew.
                m = {"status": "eligible" if restore else "revoked", "serial": m["serial"],
                     "until": m["until"], "credit": False, "reviewer": reviewer}
            elif action == "contribute":
                require(m["status"] == "accepted" and type(args["credit"]) is bool, "active consent required")
                require(args["licence"] in ("internal", "public") and type(args["artifact_sha256"]) is str
                        and re.fullmatch("[0-9a-f]{64}", args["artifact_sha256"]), "invalid contribution")
                m.update(artifact_sha256=args["artifact_sha256"], licence=args["licence"],
                         credit=args["credit"], status="submitted")
            else:
                require(m["status"] not in ("declined", "withdrawn", "revoked"), "subject suppressed")
                if action == "decline":
                    require(m["status"] in ("invited", "eligible"), "withdraw an accepted invitation")
                m.update(status={"decline": "declined", "withdraw": "withdrawn", "contest": "contested",
                                 "revoke": "revoked"}[action], credit=False)
                m.pop("locale", None)
                m.pop("invitation", None)
        db.execute("INSERT OR REPLACE INTO members VALUES(?,?)", (key, codec.canonical(m)))
        return {"member": key, **m, "external_dispatch": False, "monetary_effects": 0}

    def _audit(self, db, state):
        tip = "0" * 64
        count = 0
        members = {}
        observed = opened = approved = False
        for revision, fingerprint, blob in db.execute("SELECT revision,fingerprint,receipt FROM commands ORDER BY revision"):
            event = codec.loads(blob)
            count += 1
            require(revision == event["revision"] == count and event["case"] == state["case"]
                    and event["request"] == fingerprint and event["previous"] == tip, "journal history mismatch")
            tip = digest(event)
            result, action = event["result"], event["action"]
            disposition = result.get("disposition")
            if disposition == HOLD:
                observed = approved = False
            elif action in ("first_block", "observe"):
                observed = disposition == ("rehearsed" if action == "first_block" else "replayed")
            elif action == "opening_review":
                require(observed and disposition == "rehearsed", "missing replay history")
                opened = True
            elif action == "campaign":
                approved = disposition == "enabled"
                require(not approved or (opened and observed), "missing TEST opening history")
            elif "member" in result:
                if action in ("invite", "accept", "contribute"):
                    require(approved and opened and observed, "campaign history mismatch")
                projection = {k: v for k, v in result.items()
                              if k not in ("member", "external_dispatch", "monetary_effects")}
                members[result["member"]] = codec.canonical(projection)
        require(tip == state["previous"] and count == state["rev"], "journal tip mismatch")
        require(opened == state["opening_rehearsed"] and approved == state["campaign_approved"]
                and observed == (state["local_pin"] is not None), "replay history mismatch")
        require(members == dict(db.execute("SELECT subject,data FROM members")), "membership history mismatch")
        return {"case": state["case"], "events": count, "tip": tip, "members": len(members),
                "production_authorized": False}

    def audit(self):
        with self._transaction() as db:
            return self._audit(db, self._state(db))
