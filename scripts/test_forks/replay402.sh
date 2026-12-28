#!/usr/bin/env bash
set -eu
prefix=${1:?environment}
p=$prefix/bin/python
"$p" -I - "${2:?unpacked evidence directory}" <<'PY'
from pathlib import Path
import json,sys
from qualification.native_history import NativeHistory,seal_reader
from qualification.checkpoint_sync import state_head
from cryptogenesis import ledger,sdk
from sovereign_compute import forks
assert Path(forks.__file__).is_relative_to(sys.prefix)
for where,proof in [('governance/chain','governance/independent-pin.json'),('developer/native','developer/pin.json'),('tokens/erc1155/native','tokens/erc1155/pin.json'),('tokens/assets/native','tokens/assets/pin.json')]:
 base=Path(sys.argv[1])
 root=base/where
 pin=json.loads((base/proof).read_bytes())
 seal=seal_reader(root/'seals')
 history=NativeHistory(json.loads((root/'genesis.json').read_bytes()),pin['chain_id'],seal)
 try:
  supply=sdk.native_supply(history.ledger)['total']
  for i in range(1,pin['height']+1):
   c,_=history.advance(i,ledger.block_id(seal(i)['native_block']['body']))
   assert sdk.native_supply(c)['total']==supply
  assert state_head(c)==pin and c.compute_config()['evm']==forks.OSAKA
  print(where,i,supply,c.tip,flush=True)
 finally:history.close()
PY
