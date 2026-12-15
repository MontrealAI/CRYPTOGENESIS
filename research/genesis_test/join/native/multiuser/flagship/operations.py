# Private TEST operations, appended after candidate/extension.py.
prior_call = dispatch
def dispatch(op,*args):
    if op == 'permit_guest' and isinstance(actor,Party) and actor.name == 'sponsor':
        req, = args
        public = req['public']
        tx = actor.current.transaction('sponsor_account','sponsor',
             dict(account=visitor_id(public),policy=public,amount=100),valid_for=req['body']['valid_until']-actor.current.height)
        ensure(req['body'] == tx,"stale grant")
        actor.current._authorize(public, req['proof'],ledger.proof_message(tx),
                                 actor.current.state['retired_families'],all_keys=True)
        return ledger.envelope(tx,wallet.sign_message(c,actor.keys,ledger.tx_message(tx)),proof=req['proof'])
    if op == 'publish' and isinstance(actor,Council):
        seal,cp = args
        ch = actor.current
        ensure(cp['statement']['block_id']==ch.tip, "checkpoint mismatch")
        body = seal['native_block']['body']
        ids = [transaction_id(item) for item in body['transactions']]
        packets = [dict(packet=submission.browser_settlement(ch,cp,lambda h:body,i,ch.height,
            at_unix=cp['statement']['issued_at']),certificate=seal['native_block']['certificate']) for i in ids]
        return dict(ids=ids,head=digest(cp),tip=ch.tip,receipts=packets)
    if op == 'preview' and isinstance(actor,(Party,Reader)):
        name = actor.name if isinstance(actor,Party) else actor.owner
        return preview(actor.current,name,*args)
    if op == 'contract' and isinstance(actor,Party) and actor.name=='sponsor':
        tx, report = preview(actor.current,actor.name,*args)
        ensure(report['execution']['status']=='committed',"unexpected execution failure")
        return ledger.envelope(tx,wallet.sign_message(c,actor.keys,ledger.tx_message(tx)))
    if op == 'compare':
        return comparison(*args)
    return prior_call(op,*args)

def preview(chain,owner,action,terms):
    proposal = native_sdk.proposal(chain,owner,action,terms)
    payload = native_sdk.read_proposal(chain,owner,proposal)
    tx = chain.transaction('compute',owner,payload,valid_for=1)
    return tx,native_sdk.simulate(chain,tx)

def comparison(doc,queries):
    chain,_,rows = replay(doc,True,recover=True)
    results=[]
    for action,terms in queries:
        try:
            results.append(preview(chain,'sponsor',action,terms)[1])
        except (ValueError,KeyError) as err:
            results.append(dict(error=type(err).__name__,message=str(err)))
    return dict(rows=rows,tip=chain.tip,execution=chain.state['compute']['receipts'],results=results)

# Ordinary Jobs only. Signed, user-approved actions share the wallet's pending slot.
ORDINARY = {"job_commission","job_submit","job_review","job_dispute",
            "job_accept","job_settle","job_cancel","job_refund"}
participant_dispatch = dispatch

def job_row(body, row, pos, h):
    payload = body["payload"]
    return dict(kind="job", action=payload["action"], job=payload["input"]["job"],
                sender=body["actor"], fee=payload["fee"], id=row["ids"][pos],
                settlement=row["settlements"][pos], signed=len(row["certificate"]), height=h)

def dispatch(op,*args):
    if op == "sync_wallet" and isinstance(actor,Reader):
        actor.rows = []
        view = participant_dispatch(op,*args)
        view["jobs"] = actor.current.state.get("compute",{}).get("jobs",{})
        view["enabled"] = bool(actor.current.compute_config())
        data = decode_parts(args[0])
        for h,(seal,row) in enumerate(zip(data["seals"],actor.rows,strict=True),1):
            for pos,item in enumerate(seal["native_block"]["body"]["transactions"]):
                body = item["body"]
                if body["kind"]=="compute" and body["payload"]["action"] in ORDINARY:
                    event = job_row(body,row,pos,h)
                    job = view["jobs"].get(event["job"],{})
                    if body["actor"]==actor.owner or actor.owner in [job.get(k) for k in ("sponsor","worker","reviewer","arbiter")]:
                        view["activity"].append(event)
        view["activity"].sort(key=lambda x:x["height"])
        return view
    if op == "check_receipt":
        parts,pins,txid=args
        data=decode_parts(parts)
        if any(t["body"]["kind"]=="compute" and transaction_id(t)==txid
               for seal in data["seals"] for t in seal["native_block"]["body"]["transactions"]):
            ensure(data.get("receipts") and data["chain"]==pins["chain"] and data["pin"]==pins["pin"]
                   and pins["height"]==1 and digest(data["checkpoints"][0])==pins["head"],"bootstrap")
            rows=replay(data,False)["rows"]
            ensure(rows[0]["receipt"]["block_hash"]==pins["tip"],"parent")
            for h,row in enumerate(rows,1):
                if txid in row["ids"]:
                    pos=row["ids"].index(txid)
                    body=data["seals"][h-1]["native_block"]["body"]["transactions"][pos]["body"]
                    ensure(body["payload"]["action"] in ORDINARY,"unsupported receipt")
                    return job_row(body,row,pos,h)
            raise ValueError("unconfirmed")
    if op in ("quote_job","sign_job") and isinstance(actor,Reader):
        actor._fresh()
        action,terms,confirmation=args
        ensure(action in ORDINARY,"ordinary Job required")
        try:
            tx,report=preview(actor.current,actor.owner,action,terms)
        except (ValueError,KeyError,TypeError):
            return None
        ensure(report["execution"]["status"]=="committed","preview refused")
        quote=dict(body=tx,tip=actor.current.tip)
        if op=="quote_job":
            return quote
        ensure(confirmation==quote,"stale review")
        item=ledger.envelope(tx,wallet.sign_message(c,actor.keys,ledger.tx_message(tx)))
        certified_time.preview_at_head(actor.current,[item])
        return dict(id=transaction_id(item),item=item)
    if op=="reconcile_work" and isinstance(actor,Reader):
        return assess(*args)
    if op=="review_followup" and isinstance(actor,Party) and actor.name=="bob":
        terms=args[0]
        ensure(actor.assignment and all(terms[k]==actor.assignment[k] for k in ("spec","evidence","verdict"))
               and terms["approve"] is True,"assessment")
        tx,_=preview(actor.current,actor.name,"job_review",terms)
        return ledger.envelope(tx,wallet.sign_message(c,actor.keys,ledger.tx_message(tx)))
    return participant_dispatch(op,*args)
