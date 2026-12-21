"""Inactive H2→H4 private run coordinator; explicit trusted local callbacks only.

Not an AWS client or listener. Never pass a local vault or signing function here.
The existing scheduler/STOP controller remains independent of this journal.
"""
from pathlib import Path
from hashlib import sha256
from time import time
from typing import TypedDict
import re

from cryptogenesis import submission, wallet
from cryptogenesis.codec import canonical, loads
from cryptogenesis.certified_time import preview_at_head
from cryptogenesis.wallet_storage import private_directory, private_lock
from operator_grant_courier import _agree, _read, _read_request, coordinator_offer, make_request


HEX=re.compile(r"[0-9a-f]{64}")
TIP=re.compile(r"[0-9a-f]{96}:[0-9a-f]{96}")


class Plan(TypedDict):
    chain: str
    floor_tip: str
    seats: list[str]
    gateway: str
    alice: str
    grant_scope_sha256: str
    deadline_utc: int


def pin(document):
    return sha256(canonical(document)).hexdigest()


class Run:
    def __init__(self, directory, plan: Plan, expected_pin: str, grant_scope,
                 read_environment, read_head, read_tip_at, read_exact_receipt, clock=time):
        if (type(plan) is not dict or set(plan)!=set(Plan.__annotations__)
                or type(expected_pin) is not str or not HEX.fullmatch(expected_pin)
                or pin(plan)!=expected_pin or not TIP.fullmatch(plan["chain"])
                or not TIP.fullmatch(plan["floor_tip"])
                or type(plan["seats"]) is not list or len(set(plan["seats"]))!=4
                or len(plan["seats"])!=4 or plan["gateway"] in plan["seats"]
                or plan["alice"]!="alice" or type(plan["deadline_utc"]) is not int
                or pin(grant_scope)!=plan["grant_scope_sha256"]
                or grant_scope["chain"]!=plan["chain"] or grant_scope["floor_height"]!=2
                or grant_scope["floor_tip"]!=plan["floor_tip"]
                or grant_scope["grants"]!=1 or grant_scope["amount"]!=100
                or grant_scope["registration_fee"]!=14):
            raise ValueError("exact one-grant H2 field plan did not match its independent pin")
        self.root=private_directory(directory,"private run journal directory required")
        self.plan,self.scope,self.expected_pin=loads(canonical(plan)),loads(canonical(grant_scope)),expected_pin
        self.environment,self.head,self.tip,self.receipt,self.clock=(
            read_environment,read_head,read_tip_at,read_exact_receipt,clock)
        with private_lock(self.root/"step.lock"):
            self._record("plan",{"pin":expected_pin})

    def _file(self, name):
        return self.root/(name+".json")

    def _get(self, name):
        f=self._file(name)
        if not f.exists() and not f.is_symlink():
            return None
        return wallet._read_regular(f,private=True)

    def _record(self, name, evidence):
        f=self._file(name)
        try:
            wallet.write_json(f,evidence)
        except FileExistsError:
            if self._get(name)!=evidence:
                raise ValueError("a different record already pins "+name)

    def _armed(self):
        p=self.plan
        if self._get("stop_started") or self._get("stopped"):
            raise ValueError("run is stopped or has begun shutdown")
        env=self.environment()
        if (not 0<p["deadline_utc"]-self.clock()<=7200 or env.get("plan_pin")!=self.expected_pin
                or env.get("deadline_utc")!=p["deadline_utc"] or not env.get("stop_cleanup_armed")
                or set(env.get("covered",[]))!=set(p["seats"]+[p["gateway"]])
                or env.get("cash_increment_zero") is not True or env.get("private_https_authenticated") is not True):
            raise ValueError("approved HTTPS/STOP/cost readback is absent or expired")

    def _anchor(self, row, height, tip):
        if (row.get("chain")!=self.plan["chain"] or row.get("height")!=height
                or row.get("tip")!=tip or row.get("witnesses",0)<2
                or row.get("valid_until",0)<=self.clock()):
            raise ValueError("witnessed exact chain checkpoint is unavailable")

    def accept_h2_renewal(self, check_authenticated_checkpoint):
        with private_lock(self.root/"step.lock"):
            self._armed()
            row=check_authenticated_checkpoint()
            self._anchor(row,2,self.plan["floor_tip"])
            evidence={k:row[k] for k in ("chain","height","tip","witnesses","valid_until")}
            self._record("h2_renewed",evidence)
            return evidence

    def accept_h2_restore(self, check_four_stores):
        with private_lock(self.root/"step.lock"):
            self._armed()
            self._anchor(self._get("h2_renewed") or {},2,self.plan["floor_tip"])
            row=check_four_stores()
            if (row.get("chain")!=self.plan["chain"] or row.get("height")!=2
                or row.get("tip")!=self.plan["floor_tip"] or row.get("pending")!=0
                or row.get("active_round") is not False
                or set(row.get("persisted",[]))!=set(self.plan["seats"])):
                raise ValueError("four-store restore did not prove a clean exact H2 floor")
            self._record("h2_restored",{"chain":row["chain"],"height":2,"tip":row["tip"],
                                      "persisted":sorted(row["persisted"])})
            return self._get("h2_restored")

    def status(self, txid):
        """Only the public exact ID and status; callers must serve proof bytes separately."""
        if type(txid) is not str or not HEX.fullmatch(txid):
            raise ValueError("invalid native transaction ID")
        try:
            row=self.receipt(txid)
        except (OSError,ValueError,LookupError):
            row=None
        return {"id":txid,"status":"Finalized" if type(row) is dict and row.get("id")==txid
                and row.get("chain")==self.plan["chain"] and row.get("native",0)>=3 and row.get("witnesses",0)>=2
                else "Unknown"}

    def stage_browser_grant(self, gateway_raw, operator_path):
        """Map the gateway reference to the private floor-bound courier request."""
        with private_lock(self.root/"step.lock"):
            self._armed()
            if not self._get("h2_restored"):
                raise ValueError("require verified clean H2 restore before browser grant")
            raw=gateway_raw[:-1] if gateway_raw.endswith(b"\n") else gateway_raw
            doc=loads(raw,max_bytes=submission.MAX_ENVELOPE)
            if (type(doc) is not dict or set(doc)!={"id","body","proof"} or canonical(doc)!=raw
                    or doc["id"]!=pin({"body":doc["body"],"proof":doc["proof"]})):
                raise ValueError("browser grant differs from its canonical gateway reference")
            request=make_request(self.scope,doc["body"],doc["proof"])
            if (doc["body"].get("chain_id")!=self.plan["chain"]
                    or doc["body"].get("kind")!="sponsor_account"):
                raise ValueError("invalid browser grant operation")
            self._record("browser_grant",{"browser_id":doc["id"],"request_id":request["request_id"]})
            path=Path(operator_path)
            private_directory(path.parent,"operator request directory must be private")
            try:
                wallet.write_json(path,request)
            except FileExistsError:
                if _read(path)!=request:
                    raise ValueError("a different inbound operator request already exists")
            return request["request_id"]

    def publish_browser_status(self, browser_id, status_dir):
        """Write only exact {id,status} records; proof bytes are served separately."""
        with private_lock(self.root/"step.lock"):
            if type(browser_id) is not str or not HEX.fullmatch(browser_id):
                raise ValueError("invalid browser status reference")
            grant,browser,payment=(self._get(k) for k in ("grant_offered","browser_grant","payment_offered"))
            if grant and browser and browser["browser_id"]==browser_id:
                txid=grant["id"]
            elif payment and payment["id"]==browser_id:
                txid=browser_id
            else:
                raise ValueError("browser reference is not a journaled native operation")
            result={"id":browser_id,"status":self.status(txid)["status"]}
            directory=private_directory(status_dir,"browser status staging directory must be private")
            wallet.write_json(directory/(browser_id+".json"),result,replace=True)
            return result

    def grant_once(self, request_path, request_id, signed_path, enqueue):
        with private_lock(self.root/"step.lock"):
            self._armed()
            if not self._get("h2_restored"):
                raise ValueError("require verified clean H2 restore before grant")
            browser=self._get("browser_grant")
            if not browser or browser["request_id"]!=request_id:
                raise ValueError("no exact browser grant staged for this run")
            r=_read_request(request_path,self.scope,request_id)
            response=_read(signed_path)
            item=_agree(r,response)
            txid=response["txid"]
            prior=self._get("grant_offered")
            if prior is not None:
                if prior["id"]!=txid or prior["request_id"]!=request_id:
                    raise ValueError("this window already pinned a different grant")
                return self.status(txid)
            self._anchor(self._get("h2_renewed") or {},2,self.plan["floor_tip"])
            if self.head().height!=2 or self.tip(2)!=self.plan["floor_tip"]:
                raise ValueError("grant must extend the exact H2 floor")
            preview_at_head(self.head(),[item])
            who=r["body"]["payload"]["account"]
            if (not re.fullmatch(r"wallet-[0-9a-f]{40}",who)
                or r["body"]["actor"]!=self.scope["sponsor"]
                or r["body"]["nonce"]!=self.scope["first_nonce"]
                or r["body"]["payload"]["amount"]!=100 or r["body"]["payload"]["fee"]!=14):
                raise ValueError("grant differs from its sole authorized amount or recipient policy")
            baseline={n:r["balance"] for n,r in self.head().state["accounts"].items()}
            sponsor=self.scope["sponsor"]
            if (sum(baseline.values())!=10000 or who in baseline or sponsor not in baseline
                    or self.plan["alice"] not in baseline):
                raise ValueError("exact H2 funding baseline is unavailable")
            collector=self.head().genesis["native_fees"]["collector"]
            if collector not in baseline or collector in (sponsor,self.plan["alice"]):
                raise ValueError("live fee collector does not match the private commissioning profile")
            h3_balances={**baseline,sponsor:baseline[sponsor]-114,
                         collector:baseline[collector]+14,who:100}
            h4_balances={**h3_balances,who:84,self.plan["alice"]:baseline[self.plan["alice"]]+7,
                         collector:h3_balances[collector]+9}
            self._record("grant_offered",{"id":txid,"request_id":request_id,"visitor":who,
                                          "h3_balances":h3_balances,"h4_balances":h4_balances})
            return coordinator_offer(self.scope,request_path,request_id,signed_path,self.root/"claims",
                                     self.head,self.tip,enqueue,self.status)

    def _accept(self, prior, receipt, height, previous_tip, balances):
        if (prior is None or type(receipt) is not dict or receipt.get("id")!=prior["id"]
                or receipt.get("parent_tip")!=previous_tip
                or not isinstance(receipt.get("tip"),str) or not TIP.fullmatch(receipt["tip"])
                or receipt.get("native",0)<3 or set(receipt.get("persisted",[]))!=set(self.plan["seats"])
                or type(balances) is not dict or receipt.get("balances")!=balances
                or receipt.get("supply")!=10000):
            raise ValueError("missing exact next block, balance, finality, or four-store commitment")
        self._anchor(receipt,height,receipt["tip"])
        return {"id":receipt["id"],"tip":receipt["tip"],"height":height,
                "valid_until":receipt["valid_until"],"balances":balances}

    def accept_h3(self, check_exact_native_witnessed_receipt):
        with private_lock(self.root/"step.lock"):
            self._armed()
            prior=self._get("grant_offered")
            row=self._accept(prior,check_exact_native_witnessed_receipt(),
                             3,self.plan["floor_tip"],(prior or {}).get("h3_balances"))
            self._record("h3",row)
            return row

    def payment_once(self, wire, enqueue):
        with private_lock(self.root/"step.lock"):
            self._armed()
            grant,h3=self._get("grant_offered"),self._get("h3")
            if not h3 or not grant:
                raise ValueError("payment requires witnessed and persisted H3 grant")
            item=loads(wire,max_bytes=submission.MAX_ENVELOPE)
            body=item.get("body",{})
            txid=submission.transaction_id(item)
            if (canonical(item)!=wire or body.get("kind")!="transfer"
                or body.get("chain_id")!=self.plan["chain"] or body.get("actor")!=grant["visitor"]
                or body.get("nonce")!=0 or body.get("payload")!={"to":"alice","amount":7,"fee":9}
                or item.get("proof")!={} or item.get("approvals")!={}):
                raise ValueError("payment is not the exact authorized fresh visitor transfer")
            prior=self._get("payment_offered")
            if prior is not None:
                if prior["id"]!=txid:
                    raise ValueError("different payment already reserved for this run")
                return self.status(txid)
            if self.clock()>=h3["valid_until"] or self.head().height!=3 or self.tip(3)!=h3["tip"]:
                raise ValueError("payment requires fresh exact witnessed H3")
            preview_at_head(self.head(),[item])
            self._record("payment_offered",{"id":txid})
            try:
                enqueue(wire)
            except (ConnectionError,TimeoutError):
                pass
            return self.status(txid)

    def accept_h4(self, check_exact_native_witnessed_receipt):
        with private_lock(self.root/"step.lock"):
            self._armed()
            h3=self._get("h3")
            if h3 is None:
                raise ValueError("verified H3 is unavailable")
            row=self._accept(self._get("payment_offered"),check_exact_native_witnessed_receipt(),
                             4,h3["tip"],self._get("grant_offered")["h4_balances"])
            self._record("h4",row)
            return row

    def accept_safari(self, confirm_physical_safari_verified):
        with private_lock(self.root/"step.lock"):
            self._armed()
            h4=self._get("h4")
            row=confirm_physical_safari_verified()
            if (not h4 or row.get("id")!=h4["id"] or row.get("tip")!=h4["tip"]
                or row.get("browser")!="physical-iphone-safari" or row.get("native_verified") is not True):
                raise ValueError("exact physical Safari verification is absent")
            self._record("safari",{"id":h4["id"],"tip":h4["tip"]})
            return self._get("safari")

    def stop(self, apply_existing_stop, verify_independent_stopped_cleanup):
        """Can be called from any phase. An ambiguous STOP is read back, not assumed."""
        with private_lock(self.root/"step.lock"):
            if self._get("stopped"):
                return self._get("stopped")
            if not self._get("stop_started"):
                self._record("stop_started",{"plan_pin":self.expected_pin})
                apply_existing_stop()
            row=verify_independent_stopped_cleanup()
            if (set(row.get("stopped",[]))!=set(self.plan["seats"]+[self.plan["gateway"]])
                    or row.get("temporary_access_removed") is not True
                    or row.get("temporary_controls_retired") is not True):
                raise ValueError("STOP or cleanup is not independently verified")
            self._record("stopped",{"stopped":sorted(row["stopped"]),
                         "temporary_access_removed":True,"temporary_controls_retired":True})
            return self._get("stopped")

