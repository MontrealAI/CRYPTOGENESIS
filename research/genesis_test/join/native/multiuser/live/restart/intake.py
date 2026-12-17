"""One local TEST mailbox. This module never accepts a seed, a URL or a signing command."""
import json
from exercise import raw, sha


def request_id(kind, item):
    if kind not in ('intent','request') or not isinstance(item,dict) or not isinstance(item.get('body'),dict):
        raise ValueError('Request envelope')
    return sha(raw(item['body'] if kind=='request' else item))


def match(doc, key):
    for h,seal in enumerate(doc['seals'],1):
        for item in seal['native_block']['body']['transactions']:
            txid=sha(raw(item))
            if key==txid or (item['body']['kind']=='sponsor_account' and key==sha(raw(item['body']))):
                return dict(status='verified',tx=txid,height=h)
    return None


async def consume(page, saved, folder, feed, blocks, rebuild, write, *, append=None):
    path=folder/'inbox'
    if not path.exists():
        return False
    def answer(response):
        write(folder/'response',raw(response))
        path.unlink()
    try:
        with path.open('rb') as f:
            data=f.read(128001)
        if len(data)>128000:
            raise ValueError('Oversize')
        rec=json.loads(data)
        if not isinstance(rec,dict) or set(rec)!={'id','key','item'}:
            raise ValueError('Shape')
        key=request_id(rec['key'],rec['item'])
        if data!=raw(rec) or rec['id']!=key:
            raise ValueError('Identity')
    except (ValueError,TypeError,UnicodeError,RecursionError):
        answer(dict(status='invalid'))
        return False
    found=match(saved['doc'],key)
    if found:
        answer(dict(found,id=key))
        return False
    item=await page.evaluate("x=>wallets[0]('admission',x.key,x.item)",rec)
    if not item:
        answer(dict(status='refused',id=key))
        return False
    txid=sha(raw(item))
    feed['pending']=txid
    write(folder/'response',raw(dict(id=key,status='pending',tx=txid)))
    result=await page.evaluate('execute',item)
    if result['ids']!=[txid] or result['height']!=len(saved['doc']['seals'])+1:
        raise ValueError('Wrong application result')
    updated=json.loads(await page.evaluate('JSON.stringify({doc,pins,root,manifest,work,states,checks})'))
    if append is None:
        _,checkpoint,proofs=rebuild(updated)
    else:
        _,checkpoint,proofs=rebuild(updated,prior=saved)
    confirmed=match(updated['doc'],key)
    if (updated['pins']!=saved['pins'] or updated['doc']['seals'][:-1]!=saved['doc']['seals']
            or checkpoint['cid']!=result['cid'] or confirmed is None or confirmed['tx']!=txid):
        raise ValueError('Wrong certified prefix or receipt')
    # Only the verified, keyless projection survives a failed signer shutdown.
    if append is None:
        write(folder/'reader.json',raw(dict(pins=updated['pins'],root=result['cid'],blocks=proofs)))
    else:
        # Commit the independently replayed, closed public prefix before any verified reply.
        append(updated,proofs)
    blocks.update(proofs)
    feed.update(root=result['cid'],pending=None)
    saved.update(updated)
    answer(dict(confirmed,id=key))
    return True
