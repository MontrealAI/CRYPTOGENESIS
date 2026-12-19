"""Browser operator roles. No command here drives any other operator's worker."""
WITNESSES = ["witness-1","witness-2","witness-3"]

def commission(roster):
    # Public enrollment only. No private keys are input to genesis construction.
    if set(roster)!=set([*SEATS,*WITNESSES,"sponsor"]):
        raise ValueError("Incomplete roster")
    g=ledger.make_genesis(
        {n:dict(balance=b,policy=roster["sponsor"][n]) for n,b in FUNDS.items()},
        {n:roster[n]["vote"] for n in SEATS},
        name="JOIN native private TEST",pq_only=True,validator_replacement=True,
        native_rounds=True,sustained_rounds=True,
        governors={n:roster[SEATS[i]]["govern"] for i,n in enumerate(GOV)},
        native_asset=dict(symbol="TEST",decimals=0),
        native_fees=dict(collector="fees",transfer=9,registration=14))
    chain=StandardNativeLedger(g,c)
    wp=dict(schema=history.POLICY,chain_id=chain.chain_id,version=1,
        witness_threshold=2,minimum_height=1,maximum_age_seconds=3600,
        witnesses={n:roster[n] for n in WITNESSES})
    pin=history.policy_digest(wp)
    history.require_dual_family_witnesses(wp)
    keys=history.validate_policy(wp,pin,c)
    history._observes_history(keys)(chain,None)
    return dict(genesis=g,chain=chain.chain_id,policy=wp,pin=pin)

class Operator:
    def __init__(self,name):
        self.name=name
        self.profile=None
        self.last=None
        self.pending={}
        self.node=None
        if name in SEATS:
            self.node=Seat(name)
            self.govern=fresh()
            self.public=dict(vote=policy(self.node.keys),govern=policy(self.govern))
        elif name in WITNESSES:
            self.keys=fresh()
            self.public=dict(threshold=2,keys=policy(self.keys)["keys"])
        elif name=="sponsor":
            self.keys={n:fresh() for n in FUNDS}
            self.public={n:policy(keys) for n,keys in self.keys.items()}
        else:
            raise ValueError("Unknown role")

    def bind_roster(self,roster,expected):
        cfg=commission(roster)
        if self.profile or digest(cfg)!=expected or roster[self.name]!=self.public:
            raise ValueError("Enrollment mismatch")
        self.profile=cfg
        self.chain=StandardNativeLedger(cfg["genesis"],c)
        self.wkeys=history.validate_policy(cfg["policy"],cfg["pin"],c)
        if self.node:
            self.node.bind(cfg)
        return cfg

    def permit(self,request=None):
        if self.name!="sponsor":
            raise ValueError("Wrong role")
        if request is None:
            if self.chain.height:
                raise ValueError("Bootstrap already complete")
            tx=self.chain.transaction("transfer","sponsor",dict(to="recipient",amount=1))
            proof={}
        else:
            if not self.chain.height:
                raise ValueError("Bootstrap needed")
            public=request["public"]
            tx=self.chain.transaction("sponsor_account","sponsor",
                 dict(account=visitor_id(public),policy=public,amount=100))
            proof=request["proof"]
        if self.pending:
            if self.pending["body"]!=tx:
                raise ValueError("Sponsor busy")
            return self.pending
        if request:
            # Verify possession before issuing a grant. The ledger checks it again.
            self.chain._authorize(public,proof,ledger.proof_message(tx),
                self.chain.state["retired_families"],all_keys=True)
        item=ledger.envelope(tx,wallet.sign_message(c,self.keys["sponsor"],ledger.tx_message(tx)),proof=proof)
        certified_time.preview_at_head(self.chain,[item])
        self.pending=item
        return item

    def admit(self,item):
        node=self.node
        if node.db is None:
            return node.start(item)
        return node.retry(item)

    def poll(self,frames):
        if not self.node or self.node.db is None:
            return None
        return self.node.step(frames)

    def attest(self,seal,other=None):
        if self.name not in WITNESSES:
            raise ValueError("Witness required")
        advanced=verify_certified(self.chain,seal,witness_keys=self.wkeys)
        if self.pending:
            if advanced.tip!=self.pending["statement"]["block_id"]:
                raise ValueError("Conflicting certification")
            return self.pending
        wp=self.profile["policy"]
        now=int(time.time())
        issued=other["statement"]["issued_at"] if other else now
        s=dict(schema=history.STATEMENT,chain_id=advanced.chain_id,policy_digest=self.profile["pin"],
            policy_version=1,height=advanced.height,block_id=advanced.tip,state_root=advanced.state_commitment(),
            issued_at=issued,valid_until=issued+wp["maximum_age_seconds"])
        history.validate_statement(s,wp,self.profile["pin"],at_unix=now,minimum_height=self.chain.height+1)
        if other:
            if other["statement"]!=s or other["witness"]==self.name or now-issued>120:
                raise ValueError("Witness statement mismatch")
            w=wp["witnesses"][other["witness"]]
            if set(other["signatures"])!=set(w["keys"]) or not all(c.verify(alg,pk,
                   other["signatures"][alg],history.checkpoint_message(s)) for alg,pk in w["keys"].items()):
                raise ValueError("Invalid witness fragment")
        self.pending=history._sign(self.name,self.keys,s,wp,c)
        return self.pending

    def accept(self,seal,fragments):
        cp=history.assemble(fragments)
        anchor,keys=history.authenticate(self.profile["policy"],self.profile["pin"],cp,at_unix=int(time.time()),
            minimum_height=self.chain.height+1,previous=self.last,backend=c)
        advanced=verify_certified(self.chain,seal,witness_keys=keys)
        history._observes_history(keys,anchor)(advanced,seal["native_block"])
        if advanced.height!=anchor["height"]:
            raise ValueError("Wrong height")
        if self.node:
            if self.node.db is None:
                self.node.catchup(seal)
            else:
                self.node.finish(seal)
        self.chain=advanced
        self.last=anchor
        self.pending={}
        block=seal["native_block"]
        ids=[transaction_id(x) for x in block["body"]["transactions"]]
        receipts=[dict(certificate=block["certificate"],packet=submission.browser_settlement(
            advanced,cp,lambda h:block["body"],txid,advanced.height)) for txid in ids]
        return dict(checkpoint=cp,head=digest(cp),height=advanced.height,tip=advanced.tip,
                    ids=ids,receipts=receipts)

    def snapshot(self):
        if self.node:
            return self.node.snapshot()
        return canonical(dict(role=self.name,public=self.public,last=self.last,pending=self.pending))

def visitor_id(public):
    return "guest-"+digest(public)[:20]

def refresh(self,parts):
    # A discovery hint may locate an extension, never replace the trusted prefix.
    if self.keys is not None:
        raise ValueError("Refresh before enrollment only")
    data=decode_parts(parts)
    h=self.current.height
    if (data["chain"]!=self.current.chain_id or data["pin"]!=self.pin
            or len(data["seals"])<=h or digest(data["checkpoints"][h-1])!=digest(self.last)):
        raise ValueError("Wrong anchor")
    current,anchor,rows=replay(data,False,recover=True)
    if rows[h-1]["receipt"]["block_hash"]!=self.current.tip:
        raise ValueError("Different history")
    self.current,self.anchor,self.last=current,anchor,data["checkpoints"][-1]
    self._fresh()
    return current.height

def grant(self):
    self._fresh()
    if self.keys is None:
        self.keys=fresh()
    public=policy(self.keys)
    self.owner=visitor_id(public)
    tx=self.current.transaction("sponsor_account","sponsor",dict(account=self.owner,policy=public,amount=100))
    return dict(public=public,proof=wallet.sign_message(c,self.keys,ledger.proof_message(tx)),body=tx)

def check_grant(self,parts,pins,body):
    data=decode_parts(parts)
    if data["chain"]!=self.current.chain_id or data["pin"]!=self.pin or digest(data["checkpoints"][pins["height"]-1])!=pins["head"]:
        raise ValueError("Changed history")
    current,anchor,rows=replay(data,False,recover=True)
    if not any(x["body"]==body for seal in data["seals"] for x in seal["native_block"]["body"]["transactions"]):
        raise ValueError("Grant missing")
    if current.state["accounts"][self.owner]["policy"]!=policy(self.keys):
        raise ValueError("Wrong holder")
    self.current,self.anchor,self.last=current,anchor,data["checkpoints"][-1]
    self._fresh()
    return current.state["accounts"][self.owner]["balance"]

def dispatch(op,*args):
    global actor
    if op=="enroll_role" and actor is None:
        actor=Operator(*args)
        return actor.public
    if op=="commission" and actor is None:
        cfg=commission(*args)
        return dict(profile=cfg,digest=digest(cfg))
    if op=="refresh":
        return refresh(actor,*args)
    if op=="restore_owner":
        actor._fresh()
        if actor.keys is not None:
            raise ValueError("Already unlocked")
        keys=fresh()
        public=policy(keys)
        owner=visitor_id(public)
        account=actor.current.state["accounts"].get(owner)
        if not account or account["policy"]!=public:
            raise ValueError("Unrecognized owner")
        actor.keys,actor.owner=keys,owner
        return dict(owner=owner,balance=account["balance"],nonce=account["nonce"])
    if op=="grant":
        return grant(actor)
    if op=="check_grant":
        return check_grant(actor,*args)
    if op in ("bind_roster","permit","admit","poll","attest","accept") and isinstance(actor,Operator):
        try:
            return getattr(actor,op)(*args)
        except (ValueError,KeyError,TypeError):
            if op not in ("admit","permit","attest"):
                raise
            return dict(rejected=True)
    return command(op,*args)
