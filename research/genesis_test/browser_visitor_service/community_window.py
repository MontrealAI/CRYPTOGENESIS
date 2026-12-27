"""Local-only owner for a single protected Community 00001 window.
The measured Ubuntu process provides the unlock and protection callbacks.
There is no raw message signing API, shell, key transport or network listener.
"""
import os
import signal
import sys
import time
from copy import deepcopy
from threading import Lock

from cryptogenesis import history, ledger, wallet
from cryptogenesis.certified_time import preview_at_head
from cryptogenesis.codec import canonical, loads
from cryptogenesis.submission import transaction_id
from qualification.unified_network import verify_certified
from community_h5_policy import check, pin, scope_for, validate_head, WITNESS, SPONSOR
from public_visitor_admission import CommunityH5Admission, digest

SCOPE = "815d895bbc14e2651fa2a6bb8c549d2fbdb3a094c911742e2d3d697a61e27d81"
NAMES = ("witness-1","witness-2")


def durable_claims(directory):
    """Use a single persistent local directory across windows and restarts."""
    import re
    from pathlib import Path
    root = Path(directory)
    check(root.is_dir() and root.resolve(strict=True)==root and
          root.stat().st_uid==os.getuid() and not root.stat().st_mode & 0o077)
    def claim(kind,slot,ref):
        check(kind in ("window","renew","sponsor","block") and
              re.fullmatch("[0-9a-f]{1,64}",slot) and re.fullmatch("[0-9a-f]{64}",ref))
        path = root/(kind+"-"+slot+".claim")
        fd = os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,"wb") as f:
            f.write(canonical(dict(scope=SCOPE,kind=kind,slot=slot,ref=ref)))
            f.flush()
            os.fsync(f.fileno())
        wallet.sync_directory(root)
        return True
    return claim


class Window:
    def __init__(self, run, stop, protection, *, clock=time.time, steady=time.monotonic):
        check(type(run) is str and len(run)==64 and all(c in "0123456789abcdef" for c in run))
        self.clock,self.steady,self.protection = clock,steady,protection
        self.run,self.stop = run,stop
        self.last = clock()
        check(type(stop) is int and 0 < stop-self.last <= 3600)
        self.end = steady()+(stop-self.last)
        self.closed = False
        self.entered = False
        self.guard()

    def guard(self):
        self.closed,closed = True,self.closed
        check(not closed and self.last <= self.clock() < self.stop and self.steady() < self.end)
        check(self.protection(self.run,self.stop) is True)
        now = self.clock()
        check(self.last <= now < self.stop and self.steady() < self.end)
        self.last = now
        self.closed = False
        return int(now)

    def once(self, unlock):
        self.guard()
        check(not self.entered)
        self.entered = True
        try:
            value = unlock()
            self.guard()
            return value
        except BaseException:
            self.closed = True
            raise


def private_process(window, serve):
    """Call only in the dedicated foreground custody process. Never reuse it."""
    import resource
    from pathlib import Path
    check(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and
          sys.stdin.isatty() and sys.stdout.isatty() and os.geteuid()!=0)
    group = Path("/proc/self/cgroup").read_text().strip().split("::")
    check(len(group)==2 and group[0]=="0" and group[1].startswith("/"))
    check((Path("/sys/fs/cgroup"+group[1])/"memory.swap.max").read_text().strip()=="0")
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    os.umask(0o077)
    window.guard()
    signal.signal(signal.SIGALRM,signal.SIG_DFL)
    signal.setitimer(signal.ITIMER_REAL,max(0.001,min(window.end-window.steady(),window.stop-window.clock())))
    try:
        serve()
    except BaseException:
        os._exit(1)
    os._exit(0)


class LocalOwner:
    """Trusted local callbacks only. No peer-controlled paths, state or deadlines."""
    def __init__(self, window, head, profile, checkpoint, backend, scope, directory,
                 *, unlock, bind_sponsor, evidence, committed, abuse_check):
        window.guard()
        check(digest(scope)==SCOPE and scope==scope_for(head.chain_id,scope["floor_tip"],profile["pin"]))
        validate_head(head)
        claim = durable_claims(directory)
        self.window,self.backend,self.claim,self.committed = window,backend,claim,committed
        self.head,self.profile = head,deepcopy(profile)
        self.policy = self.profile["policy"]
        self.abuse = abuse_check
        self.lock = Lock()
        self.pending = self.proposed = None
        self.anchor,self.history_keys = history.authenticate(self.policy,profile["pin"],checkpoint,
            at_unix=checkpoint["statement"]["issued_at"],minimum_height=head.height,backend=backend)
        check(self.anchor["height"]==head.height and self.anchor["block_id"]==head.tip
              and self.anchor["state_root"]==head.state_commitment() and pin(profile["pin"])==WITNESS)
        history.require_dual_family_witnesses(self.policy)
        check(self.policy["witness_threshold"]==2 and len(self.policy["witnesses"])==3)
        self.admission = CommunityH5Admission(directory/"public.sqlite",scope=scope,
            expected_scope_sha256=SCOPE,verified_view=lambda:self.head,
            tip_at=lambda height:evidence()["checkpoints"][height-1]["statement"]["block_id"],
            read_history=evidence,sign_sponsor=self._sponsor,enqueue_once=self._stage)
        seen, policy, latest, _, _ = self.admission._historical_floor()
        check(latest==checkpoint and policy==self.policy)
        check(committed(head.height,head.tip,head.state_commitment()) is True)
        with self.admission.journal._connect() as db:
            entries = db.execute("SELECT nonce,txid FROM grant_nonce WHERE chain=? AND sponsor=? ORDER BY nonce",
                                 (head.chain_id,"sponsor")).fetchall()
        expected = list(range(2,head.state["accounts"]["sponsor"]["nonce"]))
        check([n for n,_ in entries]==expected)
        check({p.name for p in directory.glob("sponsor-*.claim")}==
              {"sponsor-"+str(n)+".claim" for n in expected})
        check(all(t in seen for _,t in entries))
        from community_grant_gate import GrantGate
        if head.height==5 and not os.path.lexists(directory/"public-00001.sqlite"):
            check(not any(directory.glob("window-*.claim")))
            GrantGate(directory,initialize=True)
        self.gate = GrantGate(directory)
        self.gate.reconcile(head,entries)
        check(claim("window",window.run,SCOPE) is True)
        data = window.once(unlock)
        check(data["schema"]=="community-00001-ubuntu-wallets/1")
        local = data["wallets"]
        self._bound = bind_sponsor({"wallets":{"sponsor":local["accounts"]["sponsor"]}},backend,SPONSOR)
        self._keys = {}
        for name in NAMES:
            keys = wallet.validate_wallet(local["witnesses"][name],backend)
            p = ledger.make_policy(keys.values())
            check({k:p[k] for k in ("keys","threshold")}==self.policy["witnesses"][name])
            self._keys[name] = keys
        self.ready = False
        self.intent = None
        window.guard()

    def _proof(self, head, wire):
        request = loads(wire)
        body = request["body"]
        check(head is self.head and canonical(body)==canonical(self.intent))
        head._authorize(body["payload"]["policy"],request["proof"],ledger.proof_message(body),
                        head.state["retired_families"],all_keys=True)
        self.window.guard()
        return True

    def _sponsor(self, message):
        self.window.guard()
        body = self.intent
        check(body is not None and message==ledger.tx_message(body))
        check(validate_head(self.head)>0 and body["nonce"]==self.head.state["accounts"]["sponsor"]["nonce"])
        check(body["kind"]=="sponsor_account" and body["actor"]=="sponsor"
              and body["payload"]["amount"]==25 and body["payload"]["fee"]==14)
        self.gate.reserve(self.head,self.request,self._proof)
        check(self.claim("sponsor",str(body["nonce"]),digest(body)) is True)
        self.window.guard()
        result = self._bound(message)
        self.window.guard()
        return result

    def _stage(self, wire):
        self.window.guard()
        item = loads(wire)
        check(self.pending is None and item["body"]==self.intent and canonical(item)==wire)
        preview_at_head(self.head,[item])
        self.pending = (transaction_id(item),wire)

    def admit(self, raw):
        with self.lock:
            self.window.guard()
            check(self.ready and self.pending is None and self.proposed is None)
            check(type(raw) is bytes and 0<len(raw)<=131072)
            item = loads(raw)
            check(canonical(item)==raw and self.abuse(raw) is True)
            body = item["body"]
            check(body["kind"] in ("sponsor_account","transfer"))
            if body["kind"]=="transfer":
                check(body["actor"].startswith("wallet-") and body["payload"]["fee"]==9)
            self.request = raw
            self.intent = body
            try:
                handler = self.admission.grant if body["kind"]=="sponsor_account" else self.admission.payment
                txid = handler(raw)
                self.window.guard()
                # A cached operation is status-only. Never emit its wire again.
                if self.pending is None:
                    return txid,None
                check(txid==self.pending[0])
                return self.pending
            finally:
                self.intent = self.request = None

    def _checkpoint(self, head, seal):
        now = self.window.guard()
        # The wall clock is in whole seconds. A verified direct child may
        # share its parent's second. Same-tip renewal must still be newer.
        if seal is None:
            check(head.height == self.anchor["height"] and now > self.anchor["issued_at"])
        else:
            check(head.height == self.anchor["height"] + 1 and now >= self.anchor["issued_at"])
        check(now + self.policy["maximum_age_seconds"] > self.window.stop)
        stmt = dict(schema=history.STATEMENT,chain_id=head.chain_id,policy_digest=self.profile["pin"],
            policy_version=self.policy["version"],height=head.height,block_id=head.tip,
            state_root=head.state_commitment(),issued_at=now,valid_until=now+self.policy["maximum_age_seconds"])
        kind = "renew" if seal is None else "block"
        slot = self.window.run if seal is None else str(head.height)
        check(self.claim(kind,slot,digest(stmt)) is True)
        fragments = []
        for name in NAMES:
            self.window.guard()
            fragments.append(history._sign(name,self._keys[name],stmt,self.policy,self.backend))
        cp = history.assemble(fragments)
        anchor,keys = history.authenticate(self.policy,self.profile["pin"],cp,backend=self.backend,
            minimum_height=head.height,previous=self.anchor,at_unix=self.window.guard())
        check(cp["statement"]==stmt and anchor==history.retained_anchor(stmt) and set(cp["approvals"])==set(NAMES))
        if seal is not None:
            history._observes_history(keys,anchor)(head,seal["native_block"])
        self.proposed = head,anchor,keys,deepcopy(cp)
        self.window.guard()
        return cp,fragments

    def renew(self):
        with self.lock:
            check(not self.ready and self.proposed is None and self.pending is None)
            return self._checkpoint(self.head,None)

    def witness(self, seal):
        with self.lock:
            self.window.guard()
            check(self.ready and self.pending is not None and self.proposed is None)
            block = seal["native_block"]
            item, = block["body"]["transactions"]
            check((transaction_id(item),canonical(item))==self.pending and len(block["certificate"])==3)
            child = verify_certified(self.head,seal,witness_keys=self.history_keys)
            check(child.height==self.head.height+1 and block["body"]["parent_hash"]==self.head.tip)
            validate_head(child)
            return self._checkpoint(child,seal)

    def _proposed_history(self, head):
        old = self.head
        try:
            self.head = head
            return self.admission._historical_floor()
        finally:
            self.head = old

    def confirm(self, checkpoint):
        with self.lock:
            self.window.guard()
            head,anchor,keys,cp = self.proposed
            check(cp==checkpoint and self.committed(head.height,head.tip,head.state_commitment()) is True)
            self.window.guard()
            _,policy,latest,_,_ = self._proposed_history(head)
            check(latest==cp and policy==self.policy)
            self.head,self.anchor,self.history_keys = head,anchor,keys
            self.pending = self.proposed = None
            self.window.guard()
            self.ready = True
