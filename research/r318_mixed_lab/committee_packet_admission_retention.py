"""Research-only post-dispatch retention that keeps exact native-admitted bytes.

Called only after a complete endpoint snapshot has been reconstructed and every
returned object dispatched to the same authenticated native context. Does not
alter the native inbox, approved pool, manifest, journal, signature, authority,
vote or quorum. A later changed snapshot must refetch omitted data; no claim
of lower traffic under malicious churn.
"""
from committee_framed_transport import hashof

def retain_exact_admitted(approved_pool, receivers, raw_pool):
    """Remove only transport arrays not equal to an exact approved byte string.

    The approved pool's lifecycle remains the existing authenticated-height
    lifecycle. No arbitrary size/age bound or deletion of admitted evidence.
    Receiver.last_complete is deliberately unchanged: the original complete
    snapshot has already been dispatched to the same native inbox.
    """
    before=dict(approved_pool)
    removed=0; removed_bytes=0; interned=0;live={}
    for receiver in receivers:
        for channel in receiver.channels.values():
            for digest,raw in tuple(channel.raw.items()):
                approved=approved_pool.get(digest)
                if type(approved) is not bytes or approved!=raw or hashof(approved)!=digest:
                    del channel.raw[digest];removed+=1;removed_bytes+=len(raw)
                else:
                    if raw is not approved:channel.raw[digest]=approved;interned+=1
                    live[digest]=approved
    raw_pool.clear();raw_pool.update(live)
    assert approved_pool==before
    return dict(removed_references=removed,removed_reference_bytes=removed_bytes,interned_references=interned)

def nonadmitted_retained_bytes(approved_pool,receivers,raw_pool):
    """Count distinct retained raw byte arrays absent from exact native pool."""
    arrays=[]
    for h,b in raw_pool.items():
        if approved_pool.get(h)!=b:arrays.append(b)
    for receiver in receivers:
        for channel in receiver.channels.values():
            for h,b in channel.raw.items():
                if approved_pool.get(h)!=b:arrays.append(b)
    return sum(map(len,{id(b):b for b in arrays}.values()))
