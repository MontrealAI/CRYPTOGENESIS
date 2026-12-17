# Appended to field.py by build.py. No consensus changes or signer commands.
payment_dispatch = dispatch


def dispatch(op, *args):
    global actor
    if op == 'wallet_history':
        if actor is not None:
            raise ValueError('Already opened')
        profile, pins = args
        actor = Stream(profile, pins, True, None)
        actor.wallet_tips = []
        return True
    if op == 'begin_stream' and args[2] is not False:
        raise ValueError('Observer cannot sign')
    if not hasattr(actor, 'wallet_tips'):
        if op == 'renew_room' and 'evolution_registry' not in actor.current.genesis:
            raise ValueError('Archive only')
        return payment_dispatch(op, *args)
    if op == 'feed':
        height = actor.feed(*args)
        actor.wallet_tips.append(actor.current.tip)
        return height
    if op == 'wallet_view':
        height, prior = args
        if not height or height != actor.current.height or len(actor.wallet_tips) != height:
            raise ValueError('Incomplete history')
        if prior and not (1 <= prior['height'] <= height and
                          actor.wallet_tips[prior['height']-1] == prior['tip']):
            raise ValueError('Wallet history regressed')
        actor.ready = False
        return dict(**actor.summary(), enabled=False, jobs={},
                    sponsor_nonce=actor.current.state['accounts']['sponsor']['nonce'],
                    accounts=sorted(actor.current.state['accounts']),
                    fee=actor.current.genesis['native_fees']['transfer'], events=actor.events)
    if op == 'renew_room':
        actor.ready = False
        if 'evolution_registry' not in actor.current.genesis:
            raise ValueError('Archive only')
        expiry = authorize_current(actor, args[0], int(time.time()))
        actor.ready = True
        return expiry
    if op in ('send', 'grant', 'identify') and actor.ready:
        return payment_dispatch(op, *args)
    raise ValueError('Payments require a fresh authorized tip')
