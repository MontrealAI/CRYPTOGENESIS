"""Private, non-overwriting H45 evidence. No transaction or retry interface."""
from hashlib import sha256
from cryptogenesis import wallet
from cryptogenesis.codec import canonical
from fresh_h45_provider import SEATS
from fresh_h45_receipts import need


def retain(root,stage,seat,result,limit):
    need(stage in ('grant','payment') and seat in SEATS)
    need(result['height']==(4 if stage=='grant' else 5)
         and len(result['receipts'])==len(result['ids'])==1)
    data=dict(seat=seat,height=result['height'],tip=result['tip'],id=result['ids'][0],
              checkpoint=result['checkpoint'],receipt=result['receipts'][0])
    path=root/(stage+'-'+seat+'-accepted.json')
    wallet.write_json(path,data,max_bytes=limit)
    recovered=wallet._read_regular(path,private=True,max_bytes=limit)
    need(recovered==data)
    return sha256(canonical(recovered,max_bytes=limit)).hexdigest()
