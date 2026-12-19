"""Bounded transfer from a verified, frozen archive to an isolated staging index."""

def page(source, target, floor, *, max_blocks=4, max_bytes=8<<20):
    if (type(max_blocks) is not int or not 1<=max_blocks<=16 or
            type(max_bytes) is not int or not 1<=max_bytes<=16<<20):
        raise ValueError('Explicit page limits required')
    if (not floor or source.floor()!=floor or source.pins!=target.pins or
            source.path.samefile(target.path) or target.chain.height>source.chain.height):
        raise ValueError('Incorrect handoff')
    h=target.chain.height
    if h and source.db.execute('select chunk from proofs where h=?',(h,)).fetchone()!=(target.link,):
        raise ValueError('Non-extending source')
    used=0
    for i in range(h+1,min(floor['height'],h+max_blocks)+1):
        objects=source.objects(i)
        size=sum(map(len,objects.values()))
        if used+size>max_bytes:
            if not used:
                raise ValueError('One block exceeds page budget')
            break
        target.receive(next(iter(objects)),objects.__getitem__)
        used+=size
    complete=target.chain.height==floor['height']
    if source.floor()!=floor or (complete and target.floor()!=floor):
        raise ValueError('Changed recovery floor')
    return dict(blocks=target.chain.height-h,bytes=used,complete=complete)
