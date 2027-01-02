import json,sys,itertools
from fractions import Fraction
from prospective_policy import atom_floor,screen,verified_progress

def main():
    count=0
    for r,p,h in itertools.product([0,1,3,7,100,6000,10**18],range(41),range(1,17)):
        f=atom_floor(r,p,h)
        assert f**h*2**p<=r**h<(f+1)**h*2**p
        assert atom_floor(r,p+1,h)<=f
        assert f==atom_floor(r,p*2,h*2)
        count+=1
    rows=[];cases=0
    for H in (1,2,4,8,16):
        for p in (0,1,5,10,20):
            for purpose in ('FRONTIER','ECOSYSTEM','SECURITY','TREASURY'):
                for classification in ('voluntary-optional','mandatory-or-unclassified'):
                    for earned in (True,False):
                        for valid,secured in ((True,True),(False,True),(True,False)):
                            v,c=screen(amount=3000,purpose=purpose,classification=classification,progress=p,
                              base=6000,half_life=H,issued=100,reserved=20,purpose_cap=100000,
                              lifetime_used=100000,lifetime_cap=10**18,baseline_valid=valid,secured=secured,existing=earned)
                            if earned:assert v=="preserve-existing"
                            elif not (valid and secured):assert v=="baseline-hold"
                            elif purpose not in ('FRONTIER','ECOSYSTEM') or classification!='voluntary-optional':assert v=="baseline-governed" and c is None
                            else:assert (v=="baseline-governed")== (3000<=c)
                            cases+=1
            rows.append(dict(H=H,p=p,cap=atom_floor(6000,p,H)))
    for purpose in ("FRONTIER","ECOSYSTEM","SECURITY","TREASURY"):
        args=dict(amount=3000,purpose=purpose,classification="voluntary-optional",progress=5,base=6000,half_life=8,
                  issued=100,reserved=20,purpose_cap=3120,lifetime_used=10**18-3000,lifetime_cap=10**18,
                  baseline_valid=True,secured=True)
        assert screen(**args)[0]=="baseline-governed"
        assert screen(**dict(args,reserved=21))[0]=="immutable-cap-hold"
        assert screen(**dict(args,lifetime_used=10**18-2999))[0]=="immutable-cap-hold"
    print(json.dumps(dict(arithmetic= count,policyCases=cases,oneAtomBoundaries=12,rows=rows),indent=2,sort_keys=True))
if __name__=="__main__":main()
