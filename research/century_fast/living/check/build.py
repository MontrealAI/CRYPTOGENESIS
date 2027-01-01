"""Complete paired runs in isolated processes to bound peak memory. Pass an empty output directory."""
from pathlib import Path as P
import sys, subprocess as sp,json,hashlib,gzip
out=P(sys.argv[1]).absolute()
out.mkdir(exist_ok=True)
here=P(__file__).resolve().parent
keys=json.loads(sp.check_output(['node','-p','JSON.stringify(Object.keys(require("../long").cases))'],cwd=here))
pairs=[('fast',q) for q in ('measured','v1','screen','slight','overlap','power','failure','lab')]+[(k,'measured') for k in keys if k!='fast']
annual='key,profile,year,accepted,collections,capex,opex,alphaNet,net,onchain,instructions,blocks,securityUSD,evidenceUSD,verified,addressable,cum,cash,owners,n,escrow,buyers,knowledge,riskBound\n'
reports=[]
for key,profile in pairs:
 sp.run(['node','--max-old-space-size=250',str(here/'build.cjs'),str(out),key,profile],check=True)
 stem=out/(key+'-'+profile)
 annual+=stem.with_suffix('.annual').read_text()
 reports.append(json.loads(stem.with_suffix('.json').read_bytes()))
assert len(reports)==36
(out/'annual.csv.gz').write_bytes(gzip.compress(annual.encode(),compresslevel=9,mtime=0))
(out/'pairs.json').write_text(json.dumps(reports,indent=2)+'\n')
