# Appended to the verified #200 stream, which checks native execution and settlement.
room_dispatch = dispatch

def dispatch(op, *args):
    if op == 'events' and isinstance(actor, Stream):
        return actor.events
    if op == 'admission' and isinstance(actor, Party):
        # Never send unchecked input to a signer or a validator admission queue.
        try:
            key, item = args
            if key == 'request':
                item = room_dispatch("permit_guest",item)
            else:
                body = item['body']
                ensure(key == 'intent' and body['actor'].startswith('guest-') and
                       (body['kind']=='transfer' or
                        (body['kind']=='compute' and body['payload']['action'] in ORDINARY)), 'scope')
            certified_time.preview_at_head(actor.current,[item])
            return item
        except Exception:
            return None
    if op == 'demo_grant' and isinstance(actor, Party):
        keys = fresh()
        public = policy(keys)
        tx = actor.current.transaction('sponsor_account','sponsor',
            dict(account=visitor_id(public),policy=public,amount=100))
        return dict(public=public,body=tx,proof=wallet.sign_message(c,keys,ledger.proof_message(tx)))
    if op == 'ping_seat' and isinstance(actor, Seat):
        return actor.ledger.tip
    return room_dispatch(op,*args)
