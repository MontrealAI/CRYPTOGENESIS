"""Prospective non-posting specification. Existing owners and accrued fees are never inputs."""
def admit(funds,prior,rights,checker,provider,orders,price,audit_cap):
    if (type(funds)!=int or type(prior)!=int or min(prior,funds)<0 or rights is not True
        or any(type(n)!=int or n<=0 for n in (price,audit_cap))
        or not isinstance(orders,tuple) or len(orders)!=len(provider) or not orders
        or any(type(s)!=str or not s.strip() or s.strip()!=s for s in (*orders,checker,*provider))
        or len(set(orders))!=len(orders) or len(set(provider))!=len(provider) or checker in provider
        or funds-prior<len(orders)*(price+audit_cap)):
        return None
    return dict(checker=checker,prior=prior,cash=funds,price=price,cap=audit_cap,
                entries={k:(p,'pending',0,0) for k,p in zip(orders,provider)})
def decide(state,order,operator,checker,verdict,observed_cost):
    """Immutable projected effect. External independent attestation required. No slashing."""
    if (not state or checker!=state['checker'] or order not in state['entries'] or
        state['entries'][order]!=(operator,'pending',0,0) or
        verdict not in ('evidenced','deficient','contested') or
        type(observed_cost)!=int or not 0<=observed_cost<=state['cap']):return None
    amount=state['price'] if verdict=='evidenced' else 0
    row=(operator,verdict,amount,observed_cost)
    return dict(state,entries={**state['entries'],order:row},cash=state['cash']-amount-observed_cost)
def protect(state):
    return state['prior']+sum(state['price']+state['cap']-spent for _,status,_,spent in state['entries'].values()
                             if status in ('pending','contested'))
