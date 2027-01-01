"""Reproduce only public #451 sensitivity rows with frozen #439 source."""
import csv
from dataclasses import replace
from pathlib import Path
import sys
import chronos_fast_transition as model

if not __debug__: raise RuntimeError('Assertions required')
source = csv.reader((Path(__file__).parent/'sensitivity.csv').read_text().splitlines())
out = csv.writer(sys.stdout, lineterminator='\n')
out.writerow(next(source))
phases=model.PHASES
keys=set()
for label,*_ in source:
    factors=set(label.split('+'))
    keys.add(label)
    def vary(p):
        if p.name=='pre-transition': return p
        return replace(p,price=p.price//(10 if label=='price-10pct' else 1+int('price' in factors)),
                       max_reach=p.max_reach//(10 if 'reach' in factors else 1),
                       accept_bps=p.accept_bps//(1+int('acceptance' in factors)),
                       physical_growth_bps=100 if 'commissioning' in factors else p.physical_growth_bps)
    model.PHASES=tuple(map(vary,phases))
    name={'baseline':model.CASES[0].name,'price-10pct':'price-10pct-price'}.get(label,label)
    trial=model.simulate(replace(model.CASES[0],name=name))
    steps=trial['rows']
    assert len(steps)==408
    def period(begin,end):
        return sum(r['delta']['recorded']*r['price_cents']-r['delta']['full_operating_cost_cents']
                   for r in steps[begin:end])
    out.writerow([label,trial['tip'],period(6,36),period(36,48),period(60,72)])
assert len(keys)==17
