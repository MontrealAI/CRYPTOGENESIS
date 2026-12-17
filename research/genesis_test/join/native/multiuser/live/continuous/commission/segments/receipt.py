"""Find a historical TEST settlement using the replayed transaction index."""
from cryptogenesis import submission
from segments import canonical, require, engine


def receipt(store, tx):
    require(not store.failed and not store.db.in_transaction,'Uncommitted view')
    require(len(tx)==64 and all(c in '0123456789abcdef' for c in tx),'Transaction ID required')
    row = store.db.execute(
        'SELECT b.h,b.receipts,b.seals,b.checkpoints FROM seen s JOIN blocks b ON s.h=b.h WHERE s.id=?',
        (tx,)).fetchone()
    require(row is not None,'Unknown transaction')
    height, receipts, seal, checkpoint = row
    block = canonical(store.get(seal))['native_block']
    proofs = canonical(store.get(receipts))
    cp = canonical(store.get(checkpoint))
    require(cp['statement']['height']==height,'Wrong receipt height')
    for item,proof in zip(block['body']['transactions'],proofs,strict=True):
        if submission.transaction_id(item)==tx:
            return dict(scope='Historical TEST settlement only',height=height,transaction=tx,
                        chain=store.pins['chain'],block=cp['statement']['block_id'],
                        settlement=engine.digest(proof),receipt_cid=receipts,seal_cid=seal,
                        checkpoint_cid=checkpoint,certificate=sorted(block['certificate']))
    raise ValueError('Incorrect transaction index')
