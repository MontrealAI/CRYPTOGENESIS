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
