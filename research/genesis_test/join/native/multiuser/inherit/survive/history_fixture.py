"""Generate isolated signed TEST history. Native producers, no captured keys."""
from pathlib import Path
import os, tempfile, sys, time, json, hashlib, base64
from port import (SEATS, Seat, LabWallet, policy, canonical, submission,
                  digest, transaction_id)


def put(folder, value):
    raw = canonical(value)
    cid = 'b'+base64.b32encode(bytes([1,85,18,32])+hashlib.sha256(raw).digest()).decode().lower().rstrip('=')
    (folder/cid).write_bytes(raw)
    return cid


def generate(out, length):
    out.mkdir(mode=0o700)
    data = out/'blocks'
    data.mkdir()
    seats = [Seat(n) for n in SEATS]
    council = LabWallet({s.identity: policy(s.keys) for s in seats})
    history = council.profile()
    for s in seats:
        s.bind(history)
    manifest = dict(schema='join-native-history-1',profile=put(data,{k:v for k,v in history.items()
                     if k not in ('seals','checkpoints')}),seals=[],checkpoints=[],receipts=[])
    index = []
    for height in range(1,length+1):
        incoming = None
        if height in (43,79):
            i = 3 if height==43 else 2
            incoming = Seat('seat-e' if height==43 else 'seat-f')
            tx = council.motion(incoming.identity,seats[i].identity,policy(incoming.keys))
            item = council.approve(tx,incoming.prove(tx))
        else:
            item = council.pay('sponsor','alice' if height%2 else 'bob',1+height%5)
        for seat in seats:
            seat.start(item)
        frames = []
        time.sleep(.82)
        for _ in range(140):
            responses = [seat.step([f for k,f in enumerate(frames) if k!=j]) for j,seat in enumerate(seats)]
            frames = [v['frame'] for v in responses]
            seal = next((v['seal'] for v in responses if v['seal']),None)
            if seal:
                break
            time.sleep(.12)
        else:
            raise ValueError('no consensus')
        cp = council.advance(seal)
        for s in seats:
            if s.finish(seal)!=council.current.tip:
                raise ValueError('tip mismatch')
        history['seals'].append(seal)
        history['checkpoints'].append(cp)
        if incoming:
            incoming.bind(history)
            seats[i]=incoming
        block=seal['native_block']
        txid=transaction_id(item)
        receipt=dict(packet=submission.browser_settlement(council.current,cp,lambda h:block['body'],txid,height,
            at_unix=cp['statement']['issued_at']),certificate=block['certificate'])
        for k,v in [('seals',seal),('checkpoints',cp),('receipts',[receipt])]:
            manifest[k].append(put(data,v))
        row = dict(height=height,cid=put(data,manifest),tip=council.current.tip,head=digest(cp),
                   chain=history['chain'],pin=history['pin'],id=txid,settlement=digest(receipt),
                   balance=council.current.state['accounts']['sponsor']['balance'],
                   nonce=council.current.state['accounts']['sponsor']['nonce'])
        index.append(row)
        (out/'next').write_text(json.dumps(index))
        (out/'next').replace(out/'index.json')
        if height%5==0 or height in (1,43,79,length):
            print('certified',height,flush=True)


if __name__=='__main__':
    dest=Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory() as tmp:
        os.chdir(tmp)
        generate(dest, int(sys.argv[2]))
