"""Lookup only after station.inspect has replayed the entire committed head."""
import json
import sys
from pathlib import Path
from cryptogenesis.submission import transaction_id
from proof_mirror import local, prefix, cid, require

directory, root, query = sys.argv[1:]
folder = Path(directory)
manifest = json.loads(local(folder, root))
hits = []
for height, key in enumerate(manifest['seals'], 1):
    seal = json.loads(local(folder, key))
    receipt = manifest['receipts'][height-1]
    ids = [transaction_id(tx) for tx in seal['native_block']['body']['transactions']]
    if query == receipt or query in ids:
        block = cid(prefix(manifest, height))
        require(local(folder, block) == prefix(manifest, height), 'Prefix missing')
        local(folder, receipt)
        hits.append(dict(height=height, receipt=receipt, blockRoot=block,
                         transactions=ids if query == receipt else [query]))
require(len(hits) == 1, 'Missing or repeated receipt')
print(json.dumps(hits[0]))
