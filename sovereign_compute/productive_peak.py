"""Operate the retained meter, then compute exact rolling hourly energy and all maximum windows."""
from . import productive_meter


def peaks(content,date):
    daily = productive_meter.measure(content,date)
    quarters = daily['quarters_watt_minutes']
    current = sum(quarters[:4])
    totals = [current]
    for outgoing,incoming in zip(quarters,quarters[4:]):
        current += incoming-outgoing
        totals.append(current)
    highest = max(totals)
    return {'date':date,'minutes_per_window':60,'windows_watt_minutes':totals,'maximum_watt_minutes':highest,
            'start_minutes_after_midnight':[15*i for i,total in enumerate(totals) if total==highest]}
