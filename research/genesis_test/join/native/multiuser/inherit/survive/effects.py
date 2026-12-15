# Executed in both offline and browser laboratories, never in the payment kit.
from cryptogenesis import state_pages

def differential(doc,queries):
    chain,_,rows = replay(doc,False,recover=True)
    results=[]
    for action,terms in queries:
        try:
            tx, report = preview(chain,'sponsor',action,terms)
            scratch = chain.state
            receipt = native.apply(chain,scratch,ledger.envelope(tx),chain.height+1,charge=False)
            state_pages.index(scratch)
            if receipt != report['execution']:
                raise RuntimeError('Divergent simulation')
            results.append(dict(execution=receipt,projected=digest(scratch),intent=digest(tx)))
        except (ValueError,KeyError) as err:
            results.append(dict(error=type(err).__name__,message=str(err)))
    return dict(rows=digest(rows),state=chain.state_commitment(),tip=chain.tip,
                receipts=digest(chain.state['compute']['receipts']),results=results)


base_dispatch=dispatch
def dispatch(op,*args):
    if op=='differential':
        return json.dumps(differential(*json.loads(args[0])))
    return base_dispatch(op,*args)
