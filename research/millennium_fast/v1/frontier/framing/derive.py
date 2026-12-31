"""Rebuild the sensitivity engine from the pinned Living release. The original inputs stay immutable."""
from pathlib import Path
import hashlib,sys
here=Path(__file__).resolve().parent
source=here.parent/'living'
def once(a,s,r,n=1):
 assert a.count(s)==n,(s,a.count(s))
 return a.replace(s,r)
def model(s):
 s=once(s,"'v1','monthly','persistent'","'v1','monthly','persistent','framed','single'")
 s=once(s,"const blocked=frame==='monthly'?tooLarge:frame==='persistent'&&incompatible;","""const enabled=frame==='framed'||frame==='single';
  const framed=enabled&&n===115&&q===77, single=framed&&frame==='single';
  const blocked=enabled?(tooLarge&&!framed):frame==='monthly'?tooLarge:frame==='persistent'&&incompatible;""")
 s=once(s,"const certBytes=81724+max(0,q-3)*27239, B=c.batch*c.clear;","""// H5/H6 assume repeated acceptance of the #439 framed research format only at the measured roster.
  const sealChecks=framed?618:2*(q+2), group=single?1:64;
  const batch=single?1:c.batch, clearing=single?1:c.clear;
  const certBytes=framed?8454916:81724+max(0,q-3)*27239, B=batch*clearing;""")
 s=once(s,'2*ceil(T/64)*(q+2)','sealChecks*ceil(T/group)')
 s=once(s,'ceil(T/64)*certBytes','ceil(T/group)*certBytes')
 s=once(s,'txCap*c.batch*c.clear','txCap*B',2)
 s=once(s,'operations=ceil(instructions/c.clear),transactions=ceil(operations/c.batch),blocks=ceil(transactions/64)','operations=ceil(instructions/clearing),transactions=ceil(operations/batch),blocks=ceil(transactions/group)')
 s=once(s,'2*blocks*(q+2)','blocks*sealChecks')
 return once(s,'ceil(want/(c.batch*c.clear))','ceil(want/B)')
if __name__=='__main__':
 s=model((source/'long.js').read_text())
 Path(sys.argv[1]).write_text(s)
