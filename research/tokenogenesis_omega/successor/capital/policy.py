"""Prospective research only. Pure functions. No signing, booking, network or spending."""
from fractions import Fraction

BASE = "ad3d11c4138182a0e8a56f9d31ce876d1a53f449"
NET = Fraction(834288608380904928587121732536,2043879107121616840654949814637)
AFTER = Fraction(2357288667783546596442121680650,8403194488513327568456559280457)

def recognize(record, seen):
    """Incremental impact credit, never native payment or title. All inputs externally attested."""
    reasons=[]
    flags=('rights','accepted','final','unrelated','counterfactual','criteria_frozen','undisputed')
    roles=('buyer','worker','reviewer','reproducer')
    amounts=('gross','costs','exposure','customer_value','alternative_net')
    keys=('id',*flags,*roles,*amounts)
    if not isinstance(record,dict) or set(record)!=set(keys) or not isinstance(seen,(set,frozenset)):
        return dict(eligible=False,incremental=0,retained=0,reasons=['schema or credit journal unavailable'])
    reasons.extend(f for f in flags if record[f] is not True)
    for k in (*roles,'id'):
        s=record[k]
        if type(s)!=str or not s or not s.isascii() or s.strip()!=s or not s.isprintable():
            reasons.append(k)
    if not reasons:
        if record['id'] in seen:reasons.append('duplicate')
        if len(set(record[k] for k in roles))!=len(roles):reasons.append('control')
    if not all(type(record[k]) is int and record[k]>=0 for k in amounts):
        reasons.append('money')
    gain=retained=0
    if not reasons:
        gain=record['customer_value']-record['gross']-record['alternative_net']
        retained=record['gross']-record['costs']-record['exposure']
        if gain<=0:reasons.append('no customer improvement')
        if retained<=0:reasons.append('no free earnings')
    return dict(eligible=not reasons,incremental=gain if not reasons else 0,
                retained=retained if not reasons else 0,reasons=reasons)

def plan(*,cash,earned,protected,cost,materials,staff,sites,energy,compute,orders,slots,margin_floor,life,stop=False):
    """One 10-slot module under externally justified scenario floors. Never modifies a ledger."""
    values=(cash,earned,protected,cost,materials,staff,sites,energy,compute,orders,slots,margin_floor,life)
    if not all(type(x) is int and x>=0 for x in values) or stop is not False:
        return False
    if min(earned,cash-protected)<cost or min(cost,materials,staff,sites,life)<=0:
        return False
    useful=max(0,min(10,min(energy,compute,orders)-slots))
    return useful*margin_floor*life>cost

# Current operating conditions. Only countersigned facts enter the intended interface.
def decide(rule, facts, history):
    """Ex ante, immediately after the period's cash realization. No future truth input."""
    p=facts.copy()
    if rule=='payback':
        return plan(**p)
    if rule!='trailing':
        raise ValueError('rule')
    # Lower recent physical throughput, demand and audited contribution. Freeze after a miss.
    # This is a backward-looking signal, NOT a guaranteed future margin.
    for k in ('energy','compute','orders','margin_floor'):
        p[k]=min([p[k]]+[h[k] for h in history[-2:]])
    return plan(**p)

def distribution(losses):
    """Multiplicative expert update on full previous information. Exact arithmetic.
    losses[r][i] is prior normalized regret for policy i in [0,1].
    """
    weights=[Fraction(1) for i in range(27)]
    for row in losses:
        if len(row)!=27 or not all(0<=x<=1 for x in row):raise ValueError('loss')
        weights=[w*(1-Fraction(x)/2) for w,x in zip(weights,row)]
    total=sum(weights)
    return [w/total for w in weights]
