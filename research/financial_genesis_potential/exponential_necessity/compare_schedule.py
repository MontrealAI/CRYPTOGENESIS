import random,itertools,json
from collections import Counter
from descending_offer import Bid,direct,invitation
def run():
    rng=random.Random(0x888C1)
    totals={}
    cases=384
    # Preregistered-in-code held-out synthetic seeds, no fit to observed outcome.
    for H in [1,2,4,8]:
        stats={k:Counter() for k in ('direct','hard','reapproval','advisory')}
        rng=random.Random(0x888C1)
        for i in range(cases):
            base=6000
            initial=rng.randrange(0,8)
            advance=rng.choice([0,1,2,4])
            delaycost=rng.choice([0,1,4,9,15])
            funds=rng.choice([0,30,60,100])
            operating=rng.choice([5,12,25])
            room=rng.choice([0,1000,3000,6000,12000])
            review=rng.randrange(10)!=0
            complete=rng.randrange(10)!=0
            progress_verified=rng.randrange(10)!=0
            approved=rng.randrange(10)<6
            optional=rng.randrange(10)<8
            # Identical quotes and cost shocks across mechanisms and H.
            bids=[Bid('decline',0,0,0,0,True,True)]
            for j in range(8):
                a=rng.choice([0,250,500,1000,2000,3000,5000,6000,9000])
                lower=rng.randrange(-20,121)
                bids.append(Bid(str(j),a,lower,lower+rng.randrange(0,30),rng.randrange(0,90),
                      rng.randrange(10)<7,rng.randrange(10)<9))
            def at(t):
                # protect committed earned claims and operational funds ahead of available quote
                cash=max(0,funds-(t+1)*operating)
                # delay decays independent gross surplus, not token price
                b=[Bid(x.id,x.atoms,x.lower-(t*delaycost if x.id!='decline' else 0),
                     x.upper-(t*delaycost if x.id!='decline' else 0),x.cash_need,x.opt_in,x.consent) for x in bids]
                return b,cash
            def outcome(mode):
                for t in range(4):
                    book,cash=at(t)
                    if mode in ('direct','advisory'):
                        b=direct(book,cash,room,review,complete);reason=mode
                    else:
                        reason,b,_=invitation(book,r0=base,p=initial+t*advance,h=H,progress_verified=progress_verified,
                            optional=optional,secured_cash=cash,room=room,review=review,complete=complete,
                            override=(mode=='reapproval' and approved and t>=1))
                    if b is not None:return b,t,reason
                    if mode in ('direct','advisory'):break
                return None,3,'hold-or-decline'
            ref=outcome('direct')
            for mode,s in stats.items():
                b,t,reason=outcome(mode)
                s['cases']+=1;s['time']+=t;s[reason]+=1
                s['positive_value']+=int(b is not None and b.lower>0)
                s['positive_issue']+=int(b is not None and b.atoms>0)
                s['atoms']+=0 if b is None else b.atoms
                val=0 if b is None else b.lower
                basevalue=0 if ref[0] is None else ref[0].lower
                s['surplus']+=val;s['below_direct']+=int(val<basevalue);s['above_direct']+=int(val>basevalue)
                s['loss']+=max(0,basevalue-val)
                if mode=='advisory':assert (b,t)==ref[:2]
                if b:
                    assert b.consent and b.cash_need<=at(t)[1] and b.atoms<=room
                if b and b.atoms:
                    assert b.consent and b.cash_need<=at(t)[1] and b.atoms<=room and review and complete
                    assert b==direct(at(t)[0],at(t)[1],room,review,complete)
                if reason=='ordinary-reapproved':assert approved and t>=1
                if reason=='voluntary-invitation':assert b.opt_in and progress_verified and optional
        totals[str(H)]={k:dict(v) for k,v in stats.items()}
    print(json.dumps(dict(seed=0x888C1,casesPerH=cases,modes=totals,scope='synthetic closed quotes, exogenous consent and equal resources, no empirical market inference'),sort_keys=True,indent=2))
if __name__=='__main__':run()
