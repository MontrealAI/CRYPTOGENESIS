# Unmodified quote function from the pinned #449 cover/cover.py. See provenance.json.
def quote(*,cash,held,liquid,power_floor,recovery,horizon,duty,variable,controls,assent):
    """Return maximum affordable new term, never an authorization. Integer cash."""
    positive=(power_floor,horizon,duty)
    if (any(type(v)!=int or v<=0 for v in positive) or
        any(type(v)!=int or v<0 for v in (cash,held,recovery,liquid,variable)) or
        not 0< power_floor <=100 or liquid>100 or controls is not True or assent is not True):
        return None
    if held>cash:return None
    free=(cash-held)*liquid//100
    readiness=(duty*100+power_floor-1)//power_floor
    call=(variable*100+power_floor-1)//power_floor
    buffer=recovery*readiness
    n=min(horizon,max(0,free-buffer)//(readiness+call))
    return dict(periods=n,usable=free,per_period=readiness+call,contingency=buffer,
                required=horizon*(readiness+call)+buffer,
                missing=max(0,horizon*(readiness+call)+buffer-free),authorized=0)
