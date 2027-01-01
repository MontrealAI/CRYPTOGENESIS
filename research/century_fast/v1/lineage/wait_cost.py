"""Fresh batch-size challenge and analytical, no-feedback break-even test.
Model each month's successful chain instructions as evenly spaced arrivals,
flushing each group at its last arrival. Excludes network processing latency.
"""
from pathlib import Path
import csv, json, subprocess, io
from fractions import Fraction
from decimal import Decimal,localcontext

here=Path(__file__).resolve().parent
def f(x):
    with localcontext() as c:
        c.prec=12
        return str(Decimal(x.numerator)/x.denominator)
js="""
const {run}=require('./model.js')
const result=[64,128,256,512,1024,2048,4096].map(batch=>{
  let a=run({batch,reinvest:100})
  return {batch,net:a.at(-1).cum,instructions:a.map(r=>r.instructions),tx:a.reduce((s,r)=>s+r.transactions,0)}
})
process.stdout.write(JSON.stringify(result))
"""
trials=json.loads(subprocess.check_output(['node','-e',js],cwd=here.parent))
ref=list(csv.DictReader((here.parent/'data/fast.csv').read_text().splitlines()))
old=[int(r['instructions']) for r in ref]
count=sum(old)
def wait(a,b):
    # Total hours waiting across complete and partial groups for a 30-day month.
    if not a: return Fraction()
    full,last=divmod(a,b)
    return Fraction(360*(full*b*(b-1)+last*(last-1)),a)
def total_hours(v,b):
    return sum(wait(a,b) for a in v)
hours0=total_hours(old,64)
buf=io.StringIO()
w=csv.writer(buf,lineterminator='\n')
w.writerow('batch reinvest_pct net_USD tx_count identical_monthly_instructions mean_wait_seconds first_month_mean_hours delta_net_USD delay_break_even_USD_per_hour marginal_delay_break_even_USD_per_hour'.split())
last_h,last_n=hours0,int(ref[-1]['cum'])
for t in trials:
    size=t['batch']
    vector=t['instructions']
    hours=total_hours(vector,size)
    delta=t['net']-int(ref[-1]['cum'])
    w.writerow([size,100,t['net'],t['tx'],int(vector==old),f(hours*3600/sum(vector)),f(wait(vector[0],size)/vector[0]),delta,
                f(delta/(hours-hours0)) if hours>hours0 else '',f((t['net']-last_n)/(hours-last_h)) if hours>last_h else ''])
    last_h,last_n=hours,t['net']
print(buf.getvalue(),end='')
