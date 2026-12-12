"""Check timing arithmetic on independently replayed TEST outage events. No dispatch or score."""
import argparse
from fractions import Fraction
import json
from pathlib import Path


def require(ok, message):
    if not ok:
        raise ValueError(message)


def number(x):
    require(type(x) is int and x >= 0, 'bad integer')
    return x


def audit(record):
    # A pre-fault checkpoint becoming visible later is distinct from finalizing new work.
    mode = record['mode']
    require(mode in ('restart','degraded','below'), 'fault kind')
    begin, restore, ready, end = [number(record[k]) for k in
                                 ('begin_ns','restore_ns','ready_ns','end_ns')]
    require(begin < restore <= ready < end, 'fault clock')
    power = record['power']
    cursor = begin
    fractions = []
    for window in power:
        require(number(window['from_ns']) == cursor, 'power gap')
        cursor = number(window['to_ns'])
        require(window['from_ns'] < cursor <= restore, 'bad power interval')
        roster, offline = window['eligible'], window['offline']
        require(len(offline) == len(set(offline)) and set(offline) <= roster.keys()
                and roster and all(number(w) > 0 for w in roster.values()), 'voting set')
        total = sum(roster.values())
        absent = sum(roster[k] for k in offline)
        q = number(window['threshold'])
        require(0 < q <= total and absent > 0, 'threshold')
        if mode != 'restart':
            require((total-absent < q) == (mode == 'below'), 'incorrect quorum class')
        fractions.append(str(Fraction(absent,total)))
    require(cursor == restore and fractions, 'uncovered fault')
    live, after, old, ids = [], [], [], set()
    for item in record['verified_finalities']:
        offered, final = number(item['offered_ns']), number(item['final_ns'])
        require(offered < final <= end and item['id'] not in ids, 'clock or duplicate')
        ids.add(item['id'])
        if begin <= final < restore:
            (old if offered < begin else live).append(final)
        if offered >= restore:
            after.append(final)
    require(not (mode == 'below' and live), 'unsafe new finality while below quorum')
    require(after, 'no new finalized post-restore outcome')
    require(mode != 'degraded' or live, 'no degraded progress')
    return dict(missing_power=fractions, unavailable_ns=restore-begin, ready_ns=ready-restore,
                first_new_final_ns=min(after)-restore, prior_work_visible_during_fault=len(old),
                new_work_finalized_during_fault=len(live), score_eligible=False)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('record', type=Path)
    print(json.dumps(audit(json.loads(p.parse_args().record.read_bytes())), sort_keys=True))
