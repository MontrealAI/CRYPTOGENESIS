"""Per-outcome observation clocks. Never subtract aggregate percentiles."""
from collections import defaultdict


def summarize(points):
    # Each point is (class, due, sent, last included, verified final).
    parts = defaultdict(lambda: defaultdict(list))
    for kind,due,sent,inc,final in points:
        if not (all(type(x) is int for x in (due,sent,inc,final)) and
                0<=due<=sent<=inc<=final and sent<final):
            raise ValueError('misordered or invalid observation clock')
        for name,x in (('due_to_submit',sent-due),('submit_to_last_inclusion',inc-sent),
                       ('due_to_last_inclusion',inc-due),('last_inclusion_to_final',final-inc),
                       ('due_to_final',final-due)):
            parts[kind][name].append(x)
    if not parts:
        raise ValueError('no clock samples')
    out={}
    for kind,series in parts.items():
        total=sum(series['due_to_final'])
        tail=sum(series['last_inclusion_to_final'])
        if sum(series['due_to_last_inclusion'])+tail!=total:
            raise ValueError('stage accounting')
        n=len(series['due_to_final'])
        out[kind]=dict(n=n, post_inclusion_fraction_of_total_latency=tail/total,
                       percentiles_ns={name:{str(p):sorted(v)[(n*p+99)//100-1]
                                             for p in (50,95,99)} for name,v in series.items()})
    return out


def last_seal(timings, seals):
    """Check all signed block heights against the reconstructed sequence."""
    if not timings:
        raise ValueError('empty obligation')
    for (h,sent,done,_),(height,stamp) in zip(timings,seals,strict=True):
        if not (type(height) is int and h==height and type(stamp) is int and sent<=stamp<=done):
            raise ValueError('unbound seal time')
    return seals[-1][1]
