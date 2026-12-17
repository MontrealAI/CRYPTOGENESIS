# Linked TEST mode keeps the original Stream.feed consensus and settlement checks.
# Between blocks the browser indexes transaction IDs durably and the worker drops
# per-block events. A newly opened worker always re-executes the certified prefix.
linear_dispatch=dispatch


def dispatch(op,*args):
    global actor
    if op=='linked_begin':
        profile,pins,live,selected=args
        if actor is not None or type(live) is not bool:
            raise ValueError('Session already opened')
        actor=Stream(profile,pins,live,selected)
        actor.linked=True
        if live:
            actor.wallet_tips=None
        return True
    if not getattr(actor,'linked',False):
        return linear_dispatch(op,*args)
    if op=='linked_tip':
        cp,height=args
        actor.ready=False
        st=cp['statement']
        anchor,_=history.authenticate(actor.wp,actor.pin,cp,at_unix=st['issued_at'],
            minimum_height=height,previous=actor.anchor,backend=c)
        if anchor['height']!=height or height<=actor.current.height:
            raise ValueError('Wrong target')
        actor.expected=anchor
        return anchor['block_id']
    if op=='linked_step':
        raw,=args
        height=actor.feed(raw,None)
        if height>actor.expected['height']:
            raise ValueError('Advance past target')
        # A block with repeated IDs fails inside Stream.feed. The parent records
        # all cross-block identities before asking for the next height.
        events,actor.events=actor.events,[]
        actor.seen.clear()
        return dict(events=events,height=height,tip=actor.current.tip,address=actor.owner)
    if op=='linked_end':
        if actor.anchor!=actor.expected or actor.expected['block_id']!=actor.current.tip:
            raise ValueError('Incomplete history')
        actor.checked_height=actor.current.height
        actor.ready=False
        return dict(**actor.summary(),enabled=False,jobs={},
            sponsor_nonce=actor.current.state['accounts']['sponsor']['nonce'],
            accounts=sorted(actor.current.state['accounts']),
            fee=actor.current.genesis['native_fees']['transfer'],
            validators=sorted(actor.current.state['validators']))
    if op not in ('renew_room','send','grant','identify') or getattr(actor,'checked_height',0)!=actor.current.height:
        raise ValueError('Unverified head')
    return linear_dispatch(op,*args)
