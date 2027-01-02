"""Independent aggregate arithmetic audit of exported hypothetical rows."""
import csv, json
from decimal import Decimal
from pathlib import Path
from hashlib import sha256
D=Decimal(15)*10**15
root=Path(__file__).resolve().parent
with (root/'capture-trajectory-en-fr.csv').open(encoding='utf-8',newline='') as f:
    rows=list(csv.reader(f))[1:]
assert len(rows)==13000
prev={};sums={};checks=0
for r in rows:
    name,year=r[0],int(r[1]);counts=list(map(int,r[2:8]));annual,net,ar,cr=map(Decimal,r[8:12])
    assert counts[5]<=counts[4]<=counts[3]<=counts[2]<=counts[1]<=counts[0]
    assert int(r[15])==10**18
    assert abs(ar-max(Decimal(0),annual)*100/D)<Decimal('1e-23')
    assert abs(cr-max(Decimal(0),net)*100/D)<Decimal('1e-23')
    sums[name]=sums.get(name,Decimal(0))+annual
    assert sums[name]==net
    assert year==prev.get(name,2027)+1
    prev[name]=year;checks+=1
assert all(y==3027 for y in prev.values()) and len(prev)==13
print(json.dumps({"scope":"Independent arithmetic recheck of hypothetical model, not actual economic evidence or native settlement","row_checks":checks,"trajectories":len(prev),"each_year_supply_atoms":10**18,"CSV_sha256":sha256((root/'capture-trajectory-en-fr.csv').read_bytes()).hexdigest(),"terminal_net_USD":{n:str(v) for n,v in sums.items()}},indent=2))
