"""Path funding sensitivity, prospective prices only. No signing or activation."""
import sys,json,itertools,hashlib
from collections import Counter
from pathlib import Path
from itertools import accumulate

def compare(raw):
    p=Path(raw).read_bytes()
    if hashlib.sha256(p).hexdigest()!='4111258268db5524ba527dc1706ed7fddb640b9de4da9fe9c1600e5c9dea239c':
        raise ValueError("unrecognized stream")
    d=[json.loads(r) for r in p.splitlines()]
    paths=[d[i:i+12] for i in range(0,len(d),12)]
    results=[]
    for rule,mode,R,H in itertools.product(('fixed','choice'),('self','advance','cosign'),(2,14,144),(0,13,39,144)):
        c=Counter()
        for path in paths:
            payer,helper,reviewer=800,H,R
            deficits=[]
            billed=net_fees=orders=0
            for i,r in enumerate(path):
                m=r['m']
                assert m['t']==i and m['power'] in (50,100)
                payer+=m['income']
                unit=100//m['power']
                cost=10*unit
                receipt=0
                gap=max(0,12-reviewer)
                extra=3 if gap and mode=='advance' else 0
                contrib=(gap+2)//3*3 if mode=='cosign' else gap
                if (not gap or mode!='self') and helper>=contrib+extra:
                    menu=[q for q in r['slates'] if (rule=='choice' or q['ids']==r['fixed']) and
                        m['value']*unit > q['total']+60+extra and q['total']+24<=payer]
                    if menu:
                        q=min(menu,key=lambda q:(q['total'],q['cost'],q['key']))
                        cost+=unit
                        receipt=60+extra
                        payer-=q['total']+24
                        reviewer-=12-contrib
                        helper-=contrib+extra
                        c['surplus']+=m['value']-q['cost']-1
                        orders+=1
                assert min(helper,payer,reviewer)>=0
                c['surplus']-=10
                deficits.append(cost-receipt)
                net_fees+=receipt
                billed+=cost
            minimum=max(accumulate(deficits,initial=0))
            assert 0<=minimum<=billed and net_fees==orders*60+H-helper-(orders*12+reviewer-R)
            covered=minimum<=120
            c.update(orders=orders,covered_paths=int(covered),covered_orders=orders*covered,
                min_opening_sum=minimum,zero_fee_opening_sum=billed,helper_debit=H-helper,
                receipts=net_fees,payer=800+sum(r['m']['income'] for r in path)-payer,
                fee_only_paths=int(minimum==0),zero_fee_paths=int(billed<=120),
                opening_shortfall=max(0,minimum-120))
            c['max_opening']=max(minimum,c['max_opening'])
        results.append(dict(rule=rule,mode=mode,R=R,H=H,**c))
    return results

if __name__=='__main__':
    if not __debug__:raise RuntimeError("assertions required")
    print(json.dumps(compare(sys.argv[1]),indent=2,sort_keys=True))
