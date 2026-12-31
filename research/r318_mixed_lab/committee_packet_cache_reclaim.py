"""Derive transport cache retention from currently complete endpoint snapshots.

Scope is one authenticated native height/context. No vote, quorum, signature,
native inbox, journal, finality or codec mutation. An unreferenced raw object
is expendable transport data: if requested later it is fetched and verified
again. The function retains approved_pool's identity for existing receivers.
"""
from committee_framed_transport import hashof,need

def compact_authorized_pool(approved_pool,receivers,raw_pool=None,*,reclaim_unreferenced=True):
    """Remove unreferenced approved bytes, and intern exact current raw bytes.

    Run only after a complete endpoint polling sweep; cannot discard native
    votes or durable history. The approved pool contains only native-admitted
    objects. A transport object with a matching digest is never sufficient
    on its own to newly authorize an object.
    """
    live={}
    for receiver in receivers:
        for channel in receiver.channels.values():
            for h,b in channel.raw.items():
                live.setdefault(h,[]).append((channel,b))
    if reclaim_unreferenced:
        for h in tuple(approved_pool):
            if h not in live:del approved_pool[h]
    interning=0
    for h,entries in live.items():
        approved=approved_pool.get(h)
        if type(approved) is not bytes or hashof(approved)!=h:
            # Do not certify or repair an approved entry using unauthenticated
            # remote bytes. Ordinary receiver refetch/native admission owns it.
            continue
        for channel,b in entries:
            if b==approved and b is not approved:
                channel.raw[h]=approved;interning+=1
    if raw_pool is not None:
        # Existing integrated controller also holds one exact raw-byte pool.
        # Replace its references with the same objects now held by channels.
        raw_pool.clear()
        for h,entries in live.items():
            channel,_=entries[0];raw_pool.setdefault(h,channel.raw[h])
    return interning

def retained_bytes(pool,receivers,raw_pool=None):
    arrays=list(pool.values())+list((raw_pool or {}).values())
    for r in receivers:
        for c in r.channels.values():arrays.extend(c.raw.values())
    unique={}
    for b in arrays:unique[id(b)]=b
    return dict(approved_objects=len(pool),approved_bytes=sum(map(len,pool.values())),raw_references=len(arrays),unique_raw_objects=len(unique),unique_raw_bytes=sum(map(len,unique.values())))
