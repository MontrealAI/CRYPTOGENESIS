"""Use #197's reviewed read-only functions and the prepared f1451c5 adapter modules."""
import hashlib
import json
from pathlib import Path
from subprocess import run
from sys import argv
from zipfile import ZipFile

here=Path(__file__).resolve().parent
app,modules=map(lambda p:Path(p).resolve(),argv[1:])
def pinned(p,digest):
    if hashlib.sha256(p.read_bytes()).hexdigest()!=digest:
        raise ValueError(p)

pinned(app,'1a775b4ab2a9c57388bc8889821f04fded51c4cce8cb4a3783eab745b7bbf28c')
pinned(modules/'package-lock.json','c0d57d7cd7a1c2cea5a2c2db0e8672e27c76e5f1875b4812a598c50464cbf3c8')
pinned(modules/'keys.mjs','62466275863ebc98f4bc079cb2628d7e6d83ebbf3d3a45d65386ec6709475637')
pinned(modules/'opening.mjs','14b8dc995262c3ae6de5ba265808d47b0e61e2ff50d1e3b8cf73023887f741ce')
pinned(modules/'authority.mjs','2ec6783eefdddf5cc5f156b23e2c75844fc25a8c5de661a7ec905db9b15a2d6a')
pinned(modules/'checkpoint.mjs','f89e67ba5cc80a0e76645784a767c8e219b4412e54f812dd269243b2a4dc732a')
pinned(modules/'settlement.mjs','5c2c612658078e17cb2fe6e20de450644b1461661622feceb5d4dd762cc00904')
pinned(modules/'wire.mjs','30f7630b92dc4f4c9f350d3a2c4a7b6c4a4c573453aa7b216bd703a2a9390a7d')
src=app.read_text()
start=src.index('function membership(network)')
membership=src[start:src.index('// Read certified pages',start)]
bundle=here.parent/'SOVEREIGN-WALLET-NODE-r2-h7-TEST.zip'
pinned(bundle,'78ed3156dccd6386db92c3797131355d38e241d548aa7cbc1fb49fa9bbc5f151')
with ZipFile(bundle) as z:
    pins=json.loads(z.read('pins.json'))
    # Read only fixed local records from the exact pinned ZIP. No generic extraction.
    table={}
    for k in ['profile.json','history.jsonl','before.json','change.json','after.json',
              'head.json',*[f'{i}.json' for i in range(1,8)]]:
        f=z.getinfo(k)
        if f.compress_type!=8 or f.extra or f.flag_bits:
            raise ValueError(k)
        table[k]=[f.header_offset+30+len(k),f.compress_size,f.file_size]
code=(here/'verify.mjs').read_text().replace('/* MEMBERSHIP */',membership)
code=code.replace('/* PINS */',json.dumps(pins)).replace('/* TABLE */',json.dumps(table))
run([modules/'node_modules/.bin/esbuild','--bundle','--minify','--platform=browser',
     '--outfile='+str(here.parent/'check-h7.js')],input=code.encode(),cwd=modules,check=True)
pinned(here.parent/'check-h7.js','650dfa07876702f4161fa080f3803b0da25880b0a4a888826759e6d737621788')
