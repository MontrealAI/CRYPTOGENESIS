"""Make a non-spending offline copy from an independently replayed six or eleven block export."""
from pathlib import Path
import json,sys,hashlib,lzma
base,graph,ledger,out=map(Path,sys.argv[1:])
doc=base.read_bytes()
if hashlib.sha256(doc).hexdigest()!='3cca02a026256623e0f83dd753cf2e00d8e8dfe22fe4b803d096c83a082a5716': raise ValueError('Unexpected runtime')
packed=graph.read_bytes()
report=json.loads(ledger.read_bytes())
if hashlib.sha256(packed).hexdigest()!=report['sha256']: raise ValueError('Unexpected archive')
dec=lzma.LZMADecompressor(memlimit=64<<20)
data=dec.decompress(packed,max_length=12<<20)
if not dec.eof or dec.unused_data or not data.isascii() or b'<' in data: raise ValueError('Archive encoding')
obj=json.loads(data)
count=len(obj['rows'])
if count not in (6,11) or obj['target']['root']!=(report['root'] if count==6 else report['events'][-1]['chunk']): raise ValueError('Unexpected trial')
start=doc.index(b'const sample=')+len(b'const sample=')
end=doc.index(b'\n const $=id=>',start)
# No server mode for this artifact. It represents a closed test.
doc=doc[:start]+data+doc[end:]
doc=doc.replace(b'__ROOM_PIN__',b'closed-archive')
if count==6:
 for a,b in [('TEST　·　11','TEST　·　6'),('max="11"','max="6"'),('11 blocks verified','6 blocks verified'),('11 blocs vérifiés','6 blocs vérifiés'),("'finish_stream',11","'finish_stream',6"),('events.length!==11','events.length!==6'),('i===6)))','i===5)))')]:
  assert doc.count(a.encode())==1,a
  doc=doc.replace(a.encode(),b.encode())
with out.open('xb') as f:f.write(doc)
print(out.name,len(doc),hashlib.sha256(doc).hexdigest())
