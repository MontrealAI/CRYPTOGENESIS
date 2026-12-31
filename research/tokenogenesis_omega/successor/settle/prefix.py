"""Derive a public readback target from the archived terminal block. No native acceptance implied."""
from pathlib import Path
import sys
from cryptogenesis import ledger,wallet
from verify import SOURCE,need
root=Path(sys.argv[1])
body=wallet.read_json(root/'seals'/'00000007.json')['native_block']['body']
need(body['height']==7 and not (root/'pin.json').exists() and not (root/'seals'/'00000008.json').exists())
wallet.write_json(root/'pin.json',dict(source=SOURCE,chain=body['chain_id'],height=7,tip=ledger.block_id(body),state=body['state_root']))
