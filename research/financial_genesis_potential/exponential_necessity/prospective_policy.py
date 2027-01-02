"""Optional-only, prospective TEST research policy. No live rules or adoption."""
from math import gcd

def atom_floor(r0,p,h):
    """Exact floor(r0*2**(-p/h)); p,h integer benchmark units, h>0.
    No floating point. Reduce exponent; reject out-of-scope research magnitudes.
    """
    if any(type(x) is not int for x in (r0,p,h)) or min(r0,p)<0 or h<=0:
        raise ValueError("invalid policy inputs")
    if r0>10**18: raise ValueError("lifetime ceiling")
    g=gcd(p,h); p//=g; h//=g
    if p>=60*h: return 0  # r0<=10**18<2**60
    if h>1024: raise ValueError("outside bounded exact research computation")
    numerator=pow(r0,h)
    lo,hi=0,r0+1
    while hi-lo>1:
        m=(hi+lo)//2
        if pow(m,h)<<p <= numerator: lo=m
        else: hi=m
    return lo

def verified_progress(report, original):
    """Recompute the fixture's benchmark; callable only AFTER native review certification.
    No claim about economic or civilizational progress."""
    if report is None: return 0
    src=original["source"]
    n=len(src)
    if original["prefix"]!=[sum(src[:i]) for i in range(1,n+1)]:
        raise ValueError("output mismatch")
    cumulative=[]; total=0
    for value in src:
        total+=value;cumulative.append(total)
    if cumulative!=original["prefix"] or original["differences"]!=src:
        raise ValueError("benchmark disagreement")
    old=n*(n+1)//2; new=n
    p=0
    while (new<<(p+1))<=old:p+=1
    if report["ref"]!="AB" or (report["base"],report["new"],report["doublings"])!=(old,new,p):
        raise ValueError("benchmark disagreement")
    return p

def screen(*,amount,purpose,classification,progress,base,half_life,
           issued,reserved,purpose_cap,lifetime_used,lifetime_cap,
           baseline_valid,secured,existing=False):
    """A stand-down on voluntarily optional NEW work, never a positive authorization.
    Existing claims do not pass through new-work procurement; their old rights survive.
    'baseline_valid' and 'secured' are authenticated prerequisite verdicts, not public input.
    """
    if existing: return "preserve-existing",None
    xs=(amount,issued,reserved,purpose_cap,lifetime_used,lifetime_cap)
    if any(type(x) is not int or x<0 for x in xs):raise ValueError("invalid atoms")
    if not baseline_valid or not secured:return "baseline-hold",None
    if issued+reserved+amount>purpose_cap or lifetime_used+amount>lifetime_cap:
        return "immutable-cap-hold",None
    if classification not in ("voluntary-optional","mandatory-or-unclassified"):
        raise ValueError("classification unresolved")
    if classification!="voluntary-optional" or purpose not in ("FRONTIER","ECOSYSTEM"):
        return "baseline-governed",None
    cap=atom_floor(base,progress,half_life)
    return ("baseline-governed" if amount<=cap else "optional-stand-down"),cap
