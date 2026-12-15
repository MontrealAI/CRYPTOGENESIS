# Participant-only adapter. Verify the entire certified prefix before reflecting
# an account, clearing a pending intent or signing against a newer sponsor nonce.
def sync_wallet(self,parts,pins,prior):
    data=decode_parts(parts)
    h=self.current.height
    if (not data.get("receipts") or data["chain"]!=pins["chain"] or data["pin"]!=pins["pin"]
            or len(data["seals"])<h or digest(data["checkpoints"][h-1])!=digest(self.last)
            or digest(data["checkpoints"][0])!=pins["head"]):
        raise ValueError("Wrong wallet history")
    current,anchor,rows=replay(data,False,recover=True)
    if rows[h-1]["receipt"]["block_hash"]!=self.current.tip or rows[0]["receipt"]["block_hash"]!=pins["tip"]:
        raise ValueError("Inconsistent tip")
    if prior and (len(rows)<prior["height"] or rows[prior["height"]-1]["receipt"]["block_hash"]!=prior["tip"]):
        raise ValueError("Stored history conflict")
    self.current,self.anchor,self.last=current,anchor,data["checkpoints"][-1]
    self._fresh()
    accounts=current.state["accounts"]
    public=policy(self.keys)
    owner=self.owner=visitor_id(public)
    account=accounts.get(owner)
    if account and account["policy"]!=public:
        raise ValueError("Wrong holder")
    activity=[]
    for i,row in enumerate(rows):
        for j,item in enumerate(data["seals"][i]["native_block"]["body"]["transactions"]):
            tx=item["body"]
            p=tx["payload"]
            dest=p.get("to",p.get("account"))
            if tx["actor"]!=owner and dest!=owner:continue
            if tx["kind"] not in ("transfer","sponsor_account"):continue
            activity.append(dict(id=row["ids"][j],height=i+1,signed=len(row["certificate"]),
                kind=tx["kind"],amount=p["amount"],to=dest,sender=tx["actor"],fee=p["fee"],
                settlement=row["settlements"][j]))
    if hasattr(self,"payment") and any(a["id"]==transaction_id(self.payment) for a in activity):
        del self.payment
    return dict(address=owner,balance=account["balance"] if account else 0,known=bool(account),
        nonce=account["nonce"] if account else 0,activity=activity,accounts=sorted(accounts),
        fee=current.genesis["native_fees"]["transfer"],height=current.height,tip=current.tip)

previous_dispatch=dispatch
def dispatch(op,*args):
    global actor
    if op=="open_wallet" and actor is None:
        actor=Reader(decode_parts(args[0]),args[1])
        actor.keys=fresh()
        return True
    if op=="sync_wallet" and isinstance(actor,Reader):
        return sync_wallet(actor,*args)
    if op=="check_receipt":
        return payment_receipt(*args)
    return previous_dispatch(op,*args)
